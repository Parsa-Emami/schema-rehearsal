import runpy
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = runpy.run_path(str(ROOT / "scripts/check_docs.py"))


class DocumentationTests(unittest.TestCase):
    def test_links(self):
        count, errors = DOCS["check_links"]()
        self.assertGreater(count, 20)
        self.assertEqual(errors, [])

    def test_link_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            page = root / "index.html"
            page.write_text("test")
            self.assertEqual(DOCS["local_target"](root, page, "#main"), page.resolve())
            self.assertIsNone(DOCS["local_target"](root, page, "https://example.com/"))
            for value in ("missing.html", "../outside", "javascript:alert(1)"):
                with self.assertRaises(ValueError):
                    DOCS["local_target"](root, page, value)

    def test_html_duplicate_ids(self):
        parser = DOCS["Document"]()
        parser.feed('<main id="main"></main><aside id="main"></aside>')
        self.assertEqual(parser.duplicates, {"main"})
