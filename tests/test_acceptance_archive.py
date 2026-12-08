import io
import json
import runpy
import tarfile
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ACCEPT = runpy.run_path(str(ROOT / "scripts/acceptance.py"))
PREFIX = ACCEPT["PREFIX"]


class ArchiveBoundaryTests(unittest.TestCase):
    def test_reject_path_traversal_and_links(self):
        for name, kind in ((PREFIX + "/../escape", tarfile.REGTYPE),
                           ("/absolute", tarfile.REGTYPE),
                           (PREFIX + "/link", tarfile.SYMTYPE)):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp)
                archive = base / "test.tar.gz"
                member = tarfile.TarInfo(name)
                member.type = kind
                with tarfile.open(archive, "w:gz") as tar:
                    tar.addfile(member, io.BytesIO(b""))
                with self.assertRaises(RuntimeError):
                    ACCEPT["extract_archive"](archive, base / "out")
                self.assertFalse((base / "escape").exists())

    def test_checksum_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            archive = base / (PREFIX + ".tar.gz")
            archive.write_bytes(b"archive")
            sbom = base / "sbom.cdx.json"
            sbom.write_text("{}")
            (base / "SHA256SUMS").write_text(
                "0" * 64 + "  " + archive.name + "\n" +
                ACCEPT["sha"](sbom) + "  " + sbom.name + "\n")
            with self.assertRaisesRegex(RuntimeError, "checksum mismatch"):
                ACCEPT["verify_artifacts"](base)

    def test_registry_distinguishes_hosted_and_independent_evidence(self):
        registry = json.loads((ROOT / "docs/evidence/r13-registry.json").read_text())
        self.assertEqual([p["phase"] for p in registry["phases"]],
                         [f"R{i:02d}" for i in range(1, 14)])
        self.assertEqual(registry["phases"][-1]["status"], "hosted_checks_passed")
        self.assertIn("independent human acceptance", registry["phases"][-1]["remaining"])
        self.assertTrue(all(g["status"] == "open" for g in registry["gates"]))
