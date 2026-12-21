import argparse
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import uuid
from pathlib import Path


def valid_tag(tag):
    return bool(re.fullmatch(r"v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-(?:beta|rc)\.[1-9][0-9]*)?", tag))


def sbom_serial(bom, archive_sha256):
    """Name this inventory and its exact archive without adding build-time randomness."""
    inventory = {k: v for k, v in bom.items() if k != "serialNumber"}
    canonical = json.dumps(inventory, sort_keys=True, separators=(",", ":"), allow_nan=False)
    identity = "https://github.com/Parsa-Emami/schema-rehearsal/sbom/" + archive_sha256 + "/" + canonical
    return uuid.uuid5(uuid.NAMESPACE_URL, identity).urn


def main():
    parser = argparse.ArgumentParser(description="Build a source archive and SBOM without publishing")
    parser.add_argument("tag")
    parser.add_argument("--output-dir", type=Path, default=Path("dist"))
    args = parser.parse_args()
    tag = args.tag
    if not valid_tag(tag):
        raise SystemExit("expected vMAJOR.MINOR.PATCH or vMAJOR.MINOR.PATCH-beta.N / -rc.N")
    name = "schema-rehearsal"
    target = args.output_dir
    target.mkdir(exist_ok=True)
    archive = target / f"{name}-{tag}.tar.gz"
    if any((target / filename).exists() for filename in (archive.name, "sbom.cdx.json", "SHA256SUMS")):
        raise SystemExit("release destination already contains artifacts")
    # Git fixes tar metadata to the commit; gzip omits wall-clock time and filename.
    with archive.open("xb") as output:
        with gzip.GzipFile(filename="", fileobj=output, mode="wb", mtime=0, compresslevel=9) as compressed:
            with subprocess.Popen(["git", "archive", "--format=tar", f"--prefix={name}-{tag}/", "HEAD"],
                                  stdout=subprocess.PIPE) as process:
                shutil.copyfileobj(process.stdout, compressed)
                if process.wait():
                    raise RuntimeError("git archive failed")
    component = {
        "type": "application",
        "bom-ref": name,
        "name": name,
        "version": tag[1:],
        "licenses": [{"license": {"id": "Apache-2.0"}}],
    }
    # Track the optional live runtime image; its internal packages need a separate image SBOM.
    # Resolve the root module when invoked as scripts/release.py.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from runtime_image import BASE_IMAGE as IMAGE, recipe_sha256
    digest = IMAGE.split("sha256:", 1)[1]
    image = {"type": "container", "bom-ref": IMAGE, "name": "postgres",
             "version": "sha256:" + digest, "scope": "optional",
             "properties": [{"name": "schema-rehearsal:role", "value": "local-runtime-build-base"},
                            {"name": "schema-rehearsal:recipe-sha256", "value": recipe_sha256()}],
             "hashes": [{"alg": "SHA-256", "content": digest}]}
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    component["properties"] = [{"name": "schema-rehearsal:source-commit", "value": commit}]
    bom = {"bomFormat": "CycloneDX", "specVersion": "1.6", "version": 1,
           "metadata": {"component": component}, "components": [image],
           "dependencies": [{"ref": name, "dependsOn": [IMAGE]}]}
    # The external image is not a bundled dependency and its inventory is incomplete.
    bom["compositions"] = [{"aggregate": "incomplete", "assemblies": [IMAGE]}]
    with archive.open("rb") as stream:
        archive_digest = hashlib.file_digest(stream, "sha256").hexdigest()
    # actions/attest requires this field even when schema validation accepts its absence.
    bom["serialNumber"] = sbom_serial(bom, archive_digest)
    sbom = target / "sbom.cdx.json"
    sbom.write_text(json.dumps(bom, indent=2) + "\n", encoding="utf-8")
    with (target / "SHA256SUMS").open("w", encoding="ascii") as checksums:
        checksums.write(f"{archive_digest}  {archive.name}\n")
        checksums.write(f"{hashlib.sha256(sbom.read_bytes()).hexdigest()}  {sbom.name}\n")
    if output_path := os.environ.get("GITHUB_OUTPUT"):
        with Path(output_path).open("a", encoding="utf-8") as output:
            print(f"archive={archive.as_posix()}", file=output)


if __name__ == "__main__":
    main()
