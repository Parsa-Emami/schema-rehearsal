from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1]
render = runpy.run_path(str(ROOT / "scripts/prerelease_notes.py"))["render"]


class NotesTests(unittest.TestCase):
    def test_pinned_links_and_version(self):
        for tag in ("v0.1.0-beta.2", "v1.2.0-rc.1"):
            commit = "a" * 40
            body = render(tag, commit)
            self.assertIn("# SchemaRehearsal " + tag, body)
            self.assertNotIn("v0.1.0-beta.1", body)
            self.assertIn("/commit/" + commit, body)
            self.assertIn(f"/blob/{commit}/CONTRIBUTING.md", body)
            self.assertIn(f"/blob/{commit}/docs/release.md", body)
            self.assertNotIn("](../", body)

    def test_rejects_stable_or_unbound_identity(self):
        for tag, sha in (("v1.0.0", "a" * 40), ("v1.0.0-rc.1", "main"), ("beta", "a" * 40)):
            with self.assertRaises(ValueError):
                render(tag, sha)

    def test_render_before_tag_and_check_target_before_draft(self):
        workflow = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
        self.assertLess(workflow.index("scripts/prerelease_notes.py"), workflow.index("git/refs"))
        self.assertLess(workflow.index("commits/$RELEASE_TAG"), workflow.index("gh release create"))
        self.assertIn('--notes-file "$RUNNER_TEMP/prerelease.md"', workflow)
