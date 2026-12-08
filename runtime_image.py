"""Local runtime build identity; Docker daemon and checkout are trusted."""
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

BASE_IMAGE = "postgres@sha256:5f667e716d3899b935aa34bea216fafc64aab6aa26636dae2db76881b526e614"
RUNTIME_TAG = "schema-rehearsal-postgres:local"
RECIPE = Path(__file__).resolve().parent / "containers/postgres-candidate/Dockerfile"
RUNTIME_OPTIONS = ("--user", "70:70", "--cap-drop", "ALL",
                   "--tmpfs", "/var/lib/postgresql/data:rw,nosuid,nodev,uid=70,gid=70,mode=0700,size=256m")


def recipe_sha256():
    # Normalize checkout line endings for source/archive compatibility.
    return hashlib.sha256(RECIPE.read_text(encoding="utf-8").encode("utf-8")).hexdigest()


def expected_labels():
    return {"org.schema-rehearsal.base": BASE_IMAGE,
            "org.schema-rehearsal.recipe-sha256": recipe_sha256()}


def inspect_runtime(document):
    if not isinstance(document, list) or len(document) != 1:
        raise RuntimeError("runtime inspection failed")
    image = document[0]
    if not isinstance(image, dict) or not isinstance(image.get("Config"), dict):
        raise RuntimeError("runtime inspection failed")
    config = image["Config"]
    labels = config.get("Labels") or {}
    if not isinstance(labels, dict):
        raise RuntimeError("runtime inspection failed")
    identity = image.get("Id")
    if (not isinstance(identity, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", identity)
            or config.get("User") != "70:70"
            or image.get("Os") != "linux"
            or any(labels.get(key) != value for key, value in expected_labels().items())):
        raise RuntimeError("runtime identity mismatch; prepare the documented local image")
    return identity


def resolve_runtime(*, use_expected=True):
    expected = os.environ.get("SR_RUNTIME_IMAGE_ID") if use_expected else None
    if expected is not None and not re.fullmatch(r"sha256:[0-9a-f]{64}", expected):
        raise RuntimeError("invalid expected runtime image ID")
    try:
        result = subprocess.run(["docker", "image", "inspect", expected or RUNTIME_TAG],
                                capture_output=True, text=True, timeout=10, check=True)
        identity = inspect_runtime(json.loads(result.stdout))
        if expected is not None and identity != expected:
            raise RuntimeError("runtime image ID mismatch")
        return identity
    except (OSError, ValueError, subprocess.SubprocessError):
        raise RuntimeError("local runtime unavailable; run scripts/prepare_runtime.py") from None


def prepare():
    subprocess.run(["docker", "pull", BASE_IMAGE], check=True, timeout=180)
    labels = [item for key, value in expected_labels().items() for item in ("--label", key + "=" + value)]
    subprocess.run(["docker", "build", "--network", "none", "--pull=false", "--tag", RUNTIME_TAG,
                    *labels, str(RECIPE.parent)], check=True, timeout=180)
    identity = resolve_runtime(use_expected=False)
    subprocess.run(["docker", "run", "--rm", "--network", "none", "--cap-drop", "ALL",
                    "--security-opt", "no-new-privileges", "--entrypoint", "sh", identity, "-ec",
                    'test "$(id -u)" = 70; test ! -e /usr/local/bin/gosu; test ! -L /usr/local/bin/su-exec'],
                   check=True, timeout=30)
    return identity
