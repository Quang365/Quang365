import unittest
from xml.etree import ElementTree as ET

from development_activity import collect, render


def repo(name, *, private=False, fork=False):
    return {"full_name": f"Quang365/{name}", "private": private, "fork": fork,
            "owner": {"login": "Quang365"}, "default_branch": "main"}


def commit(sha, day, login="Quang365"):
    return {"sha": sha, "author": {"login": login},
            "commit": {"author": {"date": day}}}


def pr(number, merged, login="Quang365"):
    return {"number": number, "merged_at": merged, "user": {"login": login}}


class FakeAPI:
    def items(self, path, **params):
        if path.startswith("/users/"):
            return [repo("first"), repo("second"), repo("empty"),
                    repo("fork", fork=True), repo("secret", private=True)]
        if "fork/" in path or "secret/" in path:
            raise AssertionError("Excluded repository accessed")
        if path.endswith("/commits"):
            assert params == {"sha": "main", "author": "Quang365"}
            common = commit("duplicate", "2023-01-01T22:00:00Z")
            if "/first/" in path:
                return [common, commit("next", "2026-02-02T12:00:00Z"),
                        commit("bot", "2026-02-03T00:00:00Z", "github-actions[bot]")]
            if "/second/" in path:
                return [common, commit("third", "2026-02-02T15:00:00Z")]
            return []
        if path.endswith("/pulls"):
            assert params == {"state": "closed"}
            return ([pr(1, "2023-02-01"), pr(2, None), pr(3, "2024-01-01", "someone")]
                    if "/first/" in path else [])
        raise AssertionError(path)


class ActivityTest(unittest.TestCase):
    def test_all_time_scope_and_deduplication(self):
        self.assertEqual(collect(FakeAPI(), "Quang365"),
                         {"commits": 3, "repositories": 2, "days": 2, "merged_prs": 1})

    def test_render(self):
        svg = render({"commits": 1234, "repositories": 2, "days": 3, "merged_prs": 4})
        root = ET.fromstring(svg)
        self.assertEqual(root.tag, "{http://www.w3.org/2000/svg}svg")
        text = " ".join(root.itertext())
        for expected in ("ALL TIME", "1,234", "Active commit days (UTC)", "Merged pull requests"):
            self.assertIn(expected, text)


if __name__ == "__main__":
    unittest.main()
