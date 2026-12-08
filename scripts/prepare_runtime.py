"""Prepare the reviewed local PostgreSQL runtime; no registry publication."""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runtime_image import BASE_IMAGE, prepare, recipe_sha256


def main():
    try:
        image = prepare()
        print(json.dumps({"status": "ok", "image_id": image, "base_image": BASE_IMAGE,
                          "recipe_sha256": recipe_sha256()}))
        return 0
    except (OSError, RuntimeError, subprocess.SubprocessError):
        print(json.dumps({"status": "error", "error": "runtime_preparation_failed"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
