"""Render all-time public development activity from GitHub REST data."""
import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
API = "https://api.github.com"


class GitHub:
    def __init__(self, token=None):
        self.token = token

    def page(self, path, params):
        url = API + path + "?" + urlencode(params)
        headers = {"Accept": "application/vnd.github+json",
                   "X-GitHub-Api-Version": "2022-11-28",
                   "User-Agent": "profile-development-activity"}
        # Public data only. Try the workflow token when available, falling back
        # to anonymous requests if the installation cannot access another repo.
        for token in (self.token, None) if self.token else (None,):
            request = Request(url, headers=headers)
            if token:
                request.add_header("Authorization", f"Bearer {token}")
            try:
                with urlopen(request, timeout=30) as response:
                    data = json.load(response)
                    if not isinstance(data, list):
                        raise ValueError(f"Expected a list from {path}")
                    return data, 'rel="next"' in response.headers.get("Link", "")
            except HTTPError as error:
                if token and error.code in (401, 403, 404, 429):
                    continue
                if path.endswith("/commits") and error.code == 409:
                    return [], False  # Empty Git repository.
                raise

    def items(self, path, **params):
        page = 1
        while True:
            data, has_next = self.page(path, dict(params, per_page=100, page=page))
            yield from data
            if not has_next:
                return
            page += 1


def collect(api, username):
    account = username.casefold()
    commits, days, repos, pulls = set(), set(), set(), set()
    # No date filter: all retained history on current default branches.
    for repo in api.items(f"/users/{quote(username, safe='')}/repos", type="owner"):
        if (repo["private"] or repo["fork"]
                or repo["owner"]["login"].casefold() != account):
            continue
        name = repo["full_name"]
        path = "/repos/" + "/".join(quote(part, safe="") for part in name.split("/"))
        for commit in api.items(path + "/commits", sha=repo["default_branch"], author=username):
            if (commit.get("author") or {}).get("login", "").casefold() != account:
                continue
            commits.add(commit["sha"])
            date = datetime.fromisoformat(commit["commit"]["author"]["date"].replace("Z", "+00:00"))
            days.add(date.astimezone(timezone.utc).date())
            repos.add(name)
        for pr in api.items(path + "/pulls", state="closed"):
            if pr.get("merged_at") and (pr.get("user") or {}).get("login", "").casefold() == account:
                pulls.add((name, pr["number"]))
    return {"commits": len(commits), "repositories": len(repos),
            "days": len(days), "merged_prs": len(pulls)}


def render(stats):
    metrics = (
        ("Authored commits", stats["commits"], "#bb9af7"),
        ("Repositories contributed to", stats["repositories"], "#7aa2f7"),
        ("Active commit days (UTC)", stats["days"], "#7dcfff"),
        ("Merged pull requests", stats["merged_prs"], "#f7768e"),
    )
    desc = "; ".join(f"{label}: {value:,}" for label, value, _ in metrics)
    sections = []
    for i, (label, value, color) in enumerate(metrics):
        x, y = 15 + (i % 2) * 211, 40 + (i // 2) * 57
        sections.append(f'''<rect x="{x}" y="{y}" width="204" height="50" rx="5" fill="#24283b"/>
<text x="{x + 10}" y="{y + 23}" font-size="20" font-weight="700" fill="{color}">{value:,}</text>
<text x="{x + 10}" y="{y + 39}" font-size="11" fill="#c0caf5">{escape(label)}</text>''')
    tiles = "\n".join(sections)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="445" height="165" viewBox="0 0 445 165" role="img" aria-labelledby="title desc">
<title id="title">Development Activity — All Time</title>
<desc id="desc">{escape(desc)}. Public owned non-fork repositories; commits reachable from current default branches; pull requests authored by the account.</desc>
<rect x=".5" y=".5" width="444" height="164" rx="5" fill="#1a1b27" stroke="#414868"/>
<g font-family="Segoe UI, Ubuntu, Arial, sans-serif">
<text x="15" y="27" font-size="18" font-weight="600" fill="#7aa2f7">Development Activity</text>
<rect x="354" y="12" width="76" height="20" rx="10" fill="#302b45" stroke="#565f89"/>
<text x="392" y="26" text-anchor="middle" font-size="10" font-weight="600" fill="#bb9af7">ALL TIME</text>
{tiles}
<text x="15" y="158" font-size="9" fill="#a9b1d6">Public owned repositories · default-branch commit history</text>
</g></svg>
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--username", default=os.environ.get("GITHUB_REPOSITORY_OWNER", "Quang365"))
    parser.add_argument("--output", type=Path, default=ROOT / "assets/generated/development-activity.svg")
    args = parser.parse_args()
    stats = collect(GitHub(os.environ.get("GITHUB_TOKEN")), args.username)
    svg = render(stats)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_suffix(".svg.tmp")
    temp.write_text(svg, encoding="utf-8")
    temp.replace(args.output)
    print(json.dumps(stats))


if __name__ == "__main__":
    main()
