import json
import os
import subprocess
import unittest
from unittest.mock import patch
from runtime_image import inspect_runtime, expected_labels, resolve_runtime, RUNTIME_TAG


class RuntimeIdentityTests(unittest.TestCase):
    def record(self):
        return {"Id": "sha256:" + "a" * 64, "Os": "linux",
                "Config": {"User": "70:70", "Labels": expected_labels()}}

    def test_identity(self):
        self.assertEqual(inspect_runtime([self.record()]), self.record()["Id"])
        for changes in ({"Id": "mutable:tag"}, {"Os": "windows"},
                        {"Config": {"User": "root", "Labels": expected_labels()}},
                        {"Config": {"User": "70:70", "Labels": {}}}):
            with self.subTest(changes=changes), self.assertRaises(RuntimeError):
                inspect_runtime([self.record() | changes])
        with self.assertRaises(RuntimeError):
            inspect_runtime([])

    def test_resolve_to_immutable_id(self):
        result = subprocess.CompletedProcess([], 0, json.dumps([self.record()]), "")
        with patch.dict(os.environ, {}, clear=True), patch("runtime_image.subprocess.run", return_value=result) as run:
            self.assertEqual(resolve_runtime(), self.record()["Id"])
            self.assertEqual(run.call_args.args[0][-1], RUNTIME_TAG)
        with patch.dict(os.environ, {"SR_RUNTIME_IMAGE_ID": "sha256:" + "b" * 64}, clear=True):
            with patch("runtime_image.subprocess.run", return_value=result):
                with self.assertRaises(RuntimeError):
                    resolve_runtime()
        with patch.dict(os.environ, {"SR_RUNTIME_IMAGE_ID": "postgres:latest"}, clear=True):
            with patch("runtime_image.subprocess.run") as run:
                with self.assertRaises(RuntimeError):
                    resolve_runtime()
                run.assert_not_called()

    def test_reviewed_offline_updates_cover_both_platforms(self):
        from runtime_image import RECIPE
        import re
        recipe = RECIPE.read_text(encoding="utf-8")
        rows = [line for line in recipe.splitlines() if line.startswith("ADD ")]
        expected = {(arch, package) for arch in ("x86_64", "aarch64")
                    for package in ("busybox-1.38.0-r13", "busybox-binsh-1.38.0-r13",
                                    "ssl_client-1.38.0-r13", "krb5-libs-1.22.5-r0")}
        self.assertEqual(len(rows), len(expected))
        for row in rows:
            match = re.fullmatch(r"ADD --checksum=sha256:[a-f0-9]{64} https://dl-cdn\.alpinelinux\.org/"
                                 r"alpine/v3\.25/main/(x86_64|aarch64)/([^/ ]+)\.apk /\1/", row)
            self.assertIsNotNone(match)
            expected.remove(match.groups())
        self.assertFalse(expected)
        self.assertIn("apk --no-network", recipe)
        self.assertNotIn("--allow-untrusted", recipe)
        self.assertIn("from=security-updates,target=/updates,ro", recipe)
