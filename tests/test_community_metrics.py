import unittest
from community_metrics import REPOSITORY, summarize


class CommunityMetricsTests(unittest.TestCase):
    def test_counts_and_privacy(self):
        repo = {"full_name": REPOSITORY, "stargazers_count": 2, "forks_count": 0,
                "subscribers_count": 0, "open_issues_count": 2}
        issue = {"state": "open", "number": 1,
                 "repository_url": "https://api.github.com/repos/" + REPOSITORY,
                 "user": {"login": "synthetic-person"}, "body": "private-text"}
        issues = [issue, issue | {"number": 2, "pull_request": {}}]
        result = summarize(repo, issues)
        self.assertEqual(result["open_non_pr_issues"], 1)
        self.assertEqual(result["open_prs"], 1)
        self.assertIsNone(result["external_contributor_count"])
        self.assertNotIn("synthetic-person", repr(result))
        self.assertNotIn("private-text", repr(result))
        for changed in (issues[:1], [issue, issue], [issue, issue | {"number": 2, "state": "closed"}]):
            with self.assertRaises(ValueError):
                summarize(repo, changed)
        with self.assertRaises(ValueError):
            summarize(repo | {"stargazers_count": True}, issues)
