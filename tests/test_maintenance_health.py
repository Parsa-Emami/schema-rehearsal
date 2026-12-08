import json
import unittest
from pathlib import Path
from community_metrics import REPOSITORY
from maintenance_health import assess, release_inventory

SHA = "a" * 40
CHECKS = {"tests": "success", "archive-platforms": "success", "supply-chain": "success"}
REPO = {"full_name": REPOSITORY, "stargazers_count": 2, "forks_count": 0,
        "subscribers_count": 0, "open_issues_count": 0}


class MaintenanceTests(unittest.TestCase):
    def test_green_checks_do_not_authorize_release(self):
        result = assess(CHECKS, SHA, SHA, REPO, [], [])
        self.assertEqual(result["status"], "checks_passed")
        self.assertEqual(result["releases"]["published_total"], 0)
        self.assertFalse(result["publication_authorized"])
        self.assertFalse(result["release_artifacts_verified"])

    def test_failed_cancelled_skipped_or_stale_requires_attention(self):
        for state in ("failure", "cancelled", "skipped"):
            result = assess(CHECKS | {"tests": state}, SHA, SHA, REPO, [], [])
            self.assertEqual(result["status"], "attention_required")
        self.assertEqual(assess(CHECKS, SHA, "b" * 40, REPO, [], [])["status"], "attention_required")

    def test_release_inventory_separates_drafts_and_prereleases(self):
        releases = [{"id": 1, "tag_name": "v0.1.0-beta.1", "draft": True, "prerelease": True},
                    {"id": 2, "tag_name": "v0.1.0-beta.2", "draft": False, "prerelease": True},
                    {"id": 3, "tag_name": "v1.0.0", "draft": False, "prerelease": False,
                     "body": "do not echo private text"},
                    {"id": 4, "tag_name": "unknown", "draft": False, "prerelease": False}]
        inventory = release_inventory(releases)
        self.assertEqual(inventory, {"drafts": 1, "published_prereleases": 1,
                         "published_stable_named": 1, "published_other": 1, "published_total": 3})
        self.assertNotIn("private text", repr(inventory))
        with self.assertRaises(ValueError):
            release_inventory([releases[0], releases[0]])
        with self.assertRaises(ValueError):
            release_inventory([releases[0] | {"draft": 0}])

    def test_incomplete_evidence_is_rejected(self):
        for checks in ({"tests": "success"}, CHECKS | {"tests": None}, CHECKS | {"tests": "running"}):
            with self.assertRaises(ValueError):
                assess(checks, SHA, SHA, REPO, [], [])
        with self.assertRaises(ValueError):
            assess(CHECKS, SHA, SHA, REPO | {"open_issues_count": 1}, [], [])
        with self.assertRaises(ValueError):
            assess(CHECKS, "main", SHA, REPO, [], [])

    def test_scheduled_reporting_is_read_only_and_separate_from_publication(self):
        root = Path(__file__).resolve().parents[1]
        workflow = (root / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertIn("cron: '23 4 * * 1'", workflow)
        report_job = workflow.split("  maintenance-report:", 1)[1]
        self.assertIn("needs: [tests, archive-platforms, supply-chain]", report_job)
        self.assertIn("contents: read", report_job)
        self.assertIn("github.ref == 'refs/heads/main'", report_job)
        self.assertNotIn("contents: write", report_job)
        self.assertNotIn("gh release create", report_job)
        self.assertIn("if-no-files-found: error", report_job)

    def test_debt_registry_records_unresolved_acceptance(self):
        root = Path(__file__).resolve().parents[1]
        registry = json.loads((root / "docs/evidence/r18-technical-debt.json").read_text(encoding="utf-8"))
        self.assertEqual(registry["registry_version"], 1)
        items = registry["items"]
        self.assertEqual(len(items), len({item["id"] for item in items}))
        for item in items:
            self.assertIn(item["priority"], ("P0", "P1", "P2"))
            self.assertTrue(item["requirement"].strip())
            self.assertIn(item["status"], ("open", "closed"))
            if item["status"] == "closed":
                self.assertTrue(item["closure_evidence"])
        by_id = {item["id"]: item for item in items}
        self.assertIn("D01", by_id)
        self.assertIn("D02", by_id)
