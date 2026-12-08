import unittest
from community_triage import classify


class TriageTests(unittest.TestCase):
    def issue(self, **change):
        return {"number": 12, "title": "Synthetic report", "body": "Example",
                "labels": [{"name": "bug"}]} | change

    def test_bug_and_scope(self):
        self.assertEqual(classify(self.issue())["route"], "bug_reproduction")
        self.assertEqual(classify(self.issue(labels=[{"name": "enhancement"}]))["route"], "scope_review")
        self.assertEqual(classify(self.issue(labels=[{"name": "documentation"}]))["route"], "documentation_review")
        self.assertEqual(classify(self.issue(labels=[]))["route"], "manual_triage")

    def test_security_priority_and_no_echo(self):
        result = classify(self.issue(body="api key: SYNTHETIC_PRIVATE_TEXT"))
        self.assertEqual(result["route"], "private_security_review")
        self.assertEqual(result["recommended_labels"], [])
        self.assertNotIn("SYNTHETIC_PRIVATE_TEXT", repr(result))
        self.assertFalse(result["automatic_mutation"])

    def test_unknown_label_not_echoed(self):
        result = classify(self.issue(labels=[{"name": "arbitrary-untrusted-label"}]))
        self.assertEqual(result["existing_known_labels"], [])

    def test_invalid_inputs(self):
        for change in ({"number": True}, {"body": 42}, {"labels": [None]}, {"title": "x" * 1025}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                classify(self.issue(**change))
