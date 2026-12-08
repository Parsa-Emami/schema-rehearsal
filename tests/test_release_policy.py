import runpy
import unittest
from pathlib import Path
from rehearse import IMAGE

ROOT = Path(__file__).resolve().parents[1]
RELEASE = runpy.run_path(str(ROOT / "scripts/release.py"))
SCAN = runpy.run_path(str(ROOT / "scripts/check_image_scan.py"))


class ReleasePolicyTests(unittest.TestCase):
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
        self.assertLess(source.index("Verify signed attestations"), source.index("git/refs"))
        self.assertIn("--verify-tag --draft --prerelease", source)
        self.assertNotIn("gh release edit", source)
