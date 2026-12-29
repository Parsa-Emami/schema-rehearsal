"""Check a candidate's bytes, inventory and packaged consumer behavior."""
import argparse
import gzip
import hashlib
import json
import re
import runpy
import subprocess
import sys
import tarfile
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ACCEPT = runpy.run_path(str(ROOT / "scripts/acceptance.py"))
RELEASE = runpy.run_path(str(ROOT / "scripts/release.py"))


def verify_source(archive, tag, commit):
    """Compare the exact tar stream with the independently selected Git revision."""
    with tempfile.TemporaryFile() as reference:
        subprocess.run(["git", "--no-replace-objects", "archive", "--format=tar",
                        f"--prefix=schema-rehearsal-{tag}/", commit],
                       cwd=ROOT, stdout=reference, stderr=subprocess.PIPE, check=True)
        reference.seek(0)
        with gzip.open(archive, "rb") as candidate:
            while chunk := reference.read(65536):
                if candidate.read(len(chunk)) != chunk:
                    raise ValueError("archive differs from source revision")
            if candidate.read(1):
                raise ValueError("unexpected trailing archive contents")


def verify(directory, tag, commit, live=False):
    if not RELEASE["valid_tag"](tag) or not re.fullmatch("[0-9a-f]{40}", commit):
        raise ValueError("invalid tag or source revision")
    archive, hashes = ACCEPT["verify_artifacts"](directory, tag)
    # Do not run packaged code on the strength of a self-reported SBOM commit.
    verify_source(archive, tag, commit)
    bom = json.loads((directory / "sbom.cdx.json").read_text(encoding="utf-8"))
    component = bom["metadata"]["component"]
    image = bom["components"][0]
    image_ref = image["bom-ref"]
    if (component["name"] != "schema-rehearsal" or component["type"] != "application"
            or component["properties"] != [{"name": "schema-rehearsal:source-commit", "value": commit}]
            or component["licenses"] != [{"license": {"id": "Apache-2.0"}}]
            or len(bom["components"]) != 1 or image["type"] != "container"
            or image["name"] != "postgres" or image["scope"] != "optional"
            or not re.fullmatch(r"postgres@sha256:[0-9a-f]{64}", image_ref)
            or image["version"] != image_ref.split("@")[1]
            or image["hashes"] != [{"alg": "SHA-256", "content": image_ref.split(":")[1]}]
            or bom["dependencies"] != [{"ref": component["bom-ref"], "dependsOn": [image_ref]}]
            or bom["compositions"] != [{"aggregate": "incomplete", "assemblies": [image_ref]}]):
        raise ValueError("SBOM project inventory mismatch")
    with tempfile.TemporaryDirectory(prefix="sr-verify-") as tmp:
        base = Path(tmp)
        root = ACCEPT["extract_archive"](archive, base / "extract", "schema-rehearsal-" + tag)
        # Compare the image reference with the actual packaged source without importing it.
        source = (root / "runtime_image.py").read_text(encoding="utf-8")
        recipe = (root / "containers/postgres-candidate/Dockerfile").read_text(encoding="utf-8")
        if ('BASE_IMAGE = "' + image_ref + '"' not in source.splitlines()
                or "FROM " + image_ref not in recipe.splitlines()
                or image["properties"] != [{"name": "schema-rehearsal:role", "value": "local-runtime-build-base"},
                                          {"name": "schema-rehearsal:recipe-sha256", "value": hashlib.sha256(recipe.encode("utf-8")).hexdigest()}]):
            raise ValueError("packaged image mismatch")
        work = base / "consumer"
        work.mkdir()
        checks = ACCEPT["accept"](root, work, live)
    return {"verification_version": 1, "status": "ok", "tag": tag, "source_commit": commit,
            "hashes": hashes, "checks": checks, "live": live, "source_archive_verified": True,
            "signed_attestations_verified": False, "full_image_sbom_verified": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.directory, args.tag, args.commit, args.live), sort_keys=True))
        return 0
    except (ValueError, RuntimeError, OSError, KeyError, IndexError, TypeError,
            EOFError, zlib.error, tarfile.TarError, subprocess.SubprocessError):
        print(json.dumps({"verification_version": 1, "status": "error", "error": "verification_failed"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
