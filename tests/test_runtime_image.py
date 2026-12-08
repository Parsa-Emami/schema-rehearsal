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
