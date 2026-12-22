import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

from profile_stats import collect, render, validate, write_svg


class ProfileStatsTests(unittest.TestCase):
    def test_public_only_and_pagination(self):
        def repository(owner="Test", private=False):
            return {"private": private, "owner": {"login": owner},
                    "stargazers_count": 2, "forks_count": 1}

        def fetch(path, token):
            if path == "/users/Test":
                return {"followers": 8}
            if path.endswith("page=1"):
                return [repository()] * 98 + [repository(private=True), repository(owner="Other")]
            if path.endswith("page=2"):
                return [repository()]
            raise AssertionError(path)

        metrics = collect("Test", fetch=fetch)
        self.assertEqual(metrics, {"Public repositories": 99, "Total stars": 198,
                                   "Total forks": 99, "Followers": 8})
        svg = render("Test", metrics)
        self.assertEqual(ET.fromstring(svg).tag, "{http://www.w3.org/2000/svg}svg")
        self.assertIn("Total stars: 198", svg)

    def test_reject_error_card(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "stats.svg"
            write_svg(path, '<svg xmlns="http://www.w3.org/2000/svg"><text>Resource not accessible by integration</text></svg>')
            with self.assertRaises(ValueError):
                validate([path])

    def test_write_and_validate(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "stats.svg"
            write_svg(path, render("Test", {"Public repositories": 1, "Total stars": 2,
                                           "Total forks": 3, "Followers": 4}))
            validate([path])


if __name__ == "__main__":
    unittest.main()
