import gzip
import json
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path
from rehearse import IMAGE

ROOT = Path(__file__).resolve().parents[1]
RELEASE = runpy.run_path(str(ROOT / "scripts/release.py"))
ACCEPT = runpy.run_path(str(ROOT / "scripts/acceptance.py"))
SCAN = runpy.run_path(str(ROOT / "scripts/check_image_scan.py"))
VERIFY = runpy.run_path(str(ROOT / "scripts/verify_release.py"))


class ReleasePolicyTests(unittest.TestCase):
    def test_source_check_precedes_consumer_execution(self):
        tag = "v0.1.0-beta.1"
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            env = dict(os.environ)
            env.pop("GITHUB_OUTPUT", None)
            command = [sys.executable, "-B", str(ROOT / "scripts/release.py"), tag,
                       "--output-dir", str(base)]
            subprocess.run(command, cwd=ROOT, env=env, check=True)
            commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
            archive, _ = ACCEPT["verify_artifacts"](base, tag)
            VERIFY["verify_source"](archive, tag, commit)
            # A rebuilt inventory can agree with repacked bytes but still differ from Git.
            original = gzip.decompress(archive.read_bytes())
            for changed in (original[:-1], original + b"extra", b"!" + original[1:]):
                archive.write_bytes(gzip.compress(changed, mtime=0))
                sbom = base / "sbom.cdx.json"
                bom = json.loads(sbom.read_text(encoding="utf-8"))
                bom["serialNumber"] = RELEASE["sbom_serial"](bom, ACCEPT["sha"](archive))
                sbom.write_text(json.dumps(bom), encoding="utf-8")
                (base / "SHA256SUMS").write_text("".join(
                    ACCEPT["sha"](p) + "  " + p.name + "\n" for p in (archive, sbom)), encoding="ascii")
                ACCEPT["verify_artifacts"](base, tag)
                with self.assertRaisesRegex(ValueError, "archive"):
                    VERIFY["verify"](base, tag, commit)
            rejected = subprocess.run(
                [sys.executable, "-B", str(ROOT / "scripts/verify_release.py"), str(base),
                 "--tag", tag, "--commit", commit], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(rejected.returncode, 2)
            self.assertEqual(json.loads(rejected.stdout)["error"], "verification_failed")

    def test_serial_tracks_archive_and_inventory_independent_of_key_order(self):
        serial = RELEASE["sbom_serial"]
        inventory = {"specVersion": "1.6", "bomFormat": "CycloneDX"}
        value = serial(inventory, "1" * 64)
        self.assertEqual(uuid.UUID(value).version, 5)
        self.assertEqual(uuid.UUID(value).urn, value)
        self.assertEqual(serial(dict(reversed(list(inventory.items()))), "1" * 64), value)
        self.assertEqual(serial(inventory | {"serialNumber": value}, "1" * 64), value)
        self.assertNotEqual(serial(inventory, "2" * 64), value)
        self.assertNotEqual(serial(inventory | {"version": 2}, "1" * 64), value)

    def test_beta_cli_builds_attestable_inventory_and_rejects_stale_serials(self):
        tag = "v0.1.0-beta.1"
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            env = dict(os.environ)
            env.pop("GITHUB_OUTPUT", None)
            subprocess.run(["git", "init", "-q"], cwd=base, check=True)
            subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
                            "-c", "commit.gpgsign=false", "commit", "-q", "--allow-empty", "-m", "Fixture"],
                           cwd=base, check=True)
            one, two = base / "one", base / "two"
            for target in (one, two):
                subprocess.run([sys.executable, "-B", str(ROOT / "scripts/release.py"), tag,
                                "--output-dir", str(target)], cwd=base, env=env, check=True)
            archive, hashes = ACCEPT["verify_artifacts"](one, tag)
            self.assertEqual(hashes, ACCEPT["verify_artifacts"](two, tag)[1])
            sbom = one / "sbom.cdx.json"
            bom = json.loads(sbom.read_text(encoding="utf-8"))
            self.assertEqual((bom["bomFormat"], bom["specVersion"]), ("CycloneDX", "1.6"))
            self.assertRegex(bom["serialNumber"], r"^urn:uuid:[0-9a-f-]{36}$")
            missing = {k: v for k, v in bom.items() if k != "serialNumber"}
            for changed in (missing, bom | {"serialNumber": ""}, bom | {"version": 2},
                            bom | {"serialNumber": "urn:uuid:00000000-0000-4000-8000-000000000000"}):
                sbom.write_text(json.dumps(changed), encoding="utf-8")
                (one / "SHA256SUMS").write_text("".join(
                    ACCEPT["sha"](p) + "  " + p.name + "\n" for p in (archive, sbom)), encoding="ascii")
                with self.assertRaisesRegex(RuntimeError, "SBOM serial number"):
                    ACCEPT["verify_artifacts"](one, tag)

    def test_release_tags(self):
        for tag in ("v0.0.0", "v0.1.0-beta.1", "v1.0.0-rc.2", "v1.2.3"):
            self.assertTrue(RELEASE["valid_tag"](tag))
        for tag in ("v01.0.0", "v0.1.0-beta.0", "v0.1.0-beta.01", "latest",
                    "v0.1.0-beta.1/../x", "v0.1.0-rc", "v0.1.0+build"):
            self.assertFalse(RELEASE["valid_tag"](tag))

    def report(self, severity):
        return {"ArtifactType": "container_image", "ArtifactName": IMAGE,
                "Results": [{"Class": "os-pkgs", "Type": "debian",
                             "Packages": [{"Name": "synthetic", "Version": "1"}],
                             "Vulnerabilities": [{"VulnerabilityID": "SYNTHETIC-TEST",
                                                  "PkgName": "synthetic", "InstalledVersion": "1",
                                                  "Severity": severity}]}]}

    def test_scan_policy(self):
        for severity in ("HIGH", "CRITICAL"):
            self.assertEqual(SCAN["assess"](self.report(severity))["status"], "blocked")
        for severity in ("UNKNOWN", "LOW", "MEDIUM"):
            self.assertEqual(SCAN["assess"](self.report(severity))["status"],
                             "no_high_or_critical_reported")

    def test_scan_missing_coverage(self):
        for change in ({"ArtifactName": "postgres:latest"}, {"Results": []},
                       {"Results": [{"Class": "lang-pkgs", "Type": "python-pkg"}]},
                       {"Results": [{"Class": "os-pkgs", "Type": "alpine", "Packages": []}]}):
            with self.assertRaises(ValueError):
                SCAN["assess"](self.report("LOW") | change)
        with self.assertRaises(ValueError):
            SCAN["assess"](self.report("not-a-severity"))

    def test_malformed_scan_never_becomes_clean(self):
        for invalid in (False, {}, "", 0, [None], [{"Severity": "HIGH", "VulnerabilityID": "", "PkgName": "p", "InstalledVersion": "1"}]):
            report = self.report("LOW")
            report["Results"][0]["Vulnerabilities"] = invalid
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                SCAN["assess"](report)
        report = self.report("LOW")
        report["Results"].append(None)
        with self.assertRaises(ValueError):
            SCAN["assess"](report)

    def test_candidate_identity_bound_scan(self):
        image_id = "sha256:" + "a" * 64
        report = self.report("LOW") | {"ArtifactName": "schema-rehearsal-postgres-candidate:ci",
                                        "Metadata": {"ImageID": image_id}}
        self.assertEqual(SCAN["assess"](report, report["ArtifactName"], image_id)["local_image_id"], image_id)
        with self.assertRaises(ValueError):
            SCAN["assess"](report, report["ArtifactName"], "sha256:" + "b" * 64)
        with self.assertRaises(ValueError):
            SCAN["assess"](report)

    def test_image_reference_consistency(self):
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        guide = (ROOT / "docs/r07-rehearsal.md").read_text(encoding="utf-8")
        self.assertIn("scripts/prepare_runtime.py", ci)
        self.assertIn("--runtime-image-id", ci)
        self.assertIn("scripts/prepare_runtime.py", guide)
        recipe = (ROOT / "containers/postgres-candidate/Dockerfile").read_text(encoding="utf-8")
        self.assertIn("FROM " + IMAGE, recipe)
        self.assertIn("USER 70:70", recipe)

    def test_release_workflow_draft_only(self):
        source = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
        self.assertIn("--draft --prerelease", source)
        self.assertIn("needs: preflight", source)
        self.assertIn("gh attestation verify", source)
        self.assertIn("--event push --status success", source)
        self.assertIn("workflow_dispatch:", source)
        self.assertIn("expected_commit:", source)
        self.assertIn('test "$sha" = "$EXPECTED_COMMIT"', source)
        self.assertIn("--source-digest", source)
        self.assertIn("--signer-workflow", source)
        self.assertIn("--deny-self-hosted-runners", source)
        self.assertIn("--predicate-type https://cyclonedx.org/bom --format json", source)
        self.assertLess(source.index(".verificationResult.statement.predicate == $expected[0]"),
                        source.index("git/refs"))
        self.assertLess(source.index("Verify signed attestations"), source.index("git/refs"))
        self.assertIn("--verify-tag --draft --prerelease", source)
        self.assertNotIn("gh release edit", source)
