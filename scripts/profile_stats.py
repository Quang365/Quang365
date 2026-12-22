"""Generate a public GitHub statistics SVG using the documented REST API."""
import argparse
import json
import os
import re
import tempfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

API = "https://api.github.com"
NS = "{http://www.w3.org/2000/svg}"


def api_get(path, token=None):
    headers = {"Accept": "application/vnd.github+json",
               "User-Agent": "Quang365-profile-visuals",
               "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        with urlopen(Request(API + path, headers=headers), timeout=25) as response:
            return json.load(response)
    except HTTPError as exc:
        # Installation tokens may be restricted. Public-only access is sufficient.
        if token and exc.code in (401, 403, 404):
            return api_get(path)
        raise


def collect(username, token=None, fetch=api_get):
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}", username):
        raise ValueError("Invalid GitHub username")
    user_path = "/users/" + quote(username, safe="")
    user = fetch(user_path, token)
    repos = []
    page = 1
    while True:
        query = urlencode({"type": "owner", "per_page": 100, "page": page})
        batch = fetch(f"{user_path}/repos?{query}", token)
        if not isinstance(batch, list):
            raise ValueError("Unexpected repository response")
        repos.extend(repo for repo in batch
                     if repo.get("private") is False
                     and repo.get("owner", {}).get("login", "").lower() == username.lower())
        if len(batch) < 100:
            break
        page += 1
    return {
        "Public repositories": len(repos),
        "Total stars": sum(repo["stargazers_count"] for repo in repos),
        "Total forks": sum(repo["forks_count"] for repo in repos),
        "Followers": user["followers"],
    }


def render(username, metrics):
    cells = []
    colors = ["#7aa2f7", "#e0af68", "#bb9af7", "#7dcfff"]
    for index, (label, value) in enumerate(metrics.items()):
        x, y = 15 + (index % 2) * 211, 48 + (index // 2) * 55
        cells.append(
            f'<rect x="{x}" y="{y}" width="204" height="48" rx="5" fill="#24283b"/>'
            f'<circle cx="{x+12}" cy="{y+13}" r="3.5" fill="{colors[index]}"/>'
            f'<text x="{x+21}" y="{y+17}" font-size="11" fill="#a9b1d6">{escape(label)}</text>'
            f'<text x="{x+10}" y="{y+38}" font-size="19" font-weight="700" '
            f'fill="{colors[index]}">{value:,}</text>'
        )
    description = escape("; ".join(f"{k}: {v:,}" for k, v in metrics.items()))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="445" height="165" viewBox="0 0 445 165" role="img" aria-labelledby="title desc">
<title id="title">{escape(username)}'s public GitHub statistics</title>
<desc id="desc">{description}</desc>
<rect x=".5" y=".5" width="444" height="164" rx="5" fill="#1a1b27" stroke="#414868"/>
<g font-family="Segoe UI, Ubuntu, Arial, sans-serif">
<text x="15" y="28" font-size="18" font-weight="600" fill="#7aa2f7">Public GitHub Stats</text>
<text x="430" y="28" text-anchor="end" font-size="11" fill="#a9b1d6">@{escape(username)}</text>
{''.join(cells)}
</g>
</svg>
'''


def validate(paths):
    for path in paths:
        root = ET.parse(path).getroot()
        if root.tag != NS + "svg":
            raise ValueError(f"{path}: expected SVG")
        svg_text = " ".join(root.itertext()).casefold()
        if any(marker in svg_text for marker in (
            "something went wrong", "resource not accessible",
            "rate limit exceeded", "could not fetch", "awaiting the first",
        )):
            raise ValueError(f"{path}: generated SVG contains an error or placeholder")


def write_svg(path, content):
    ET.fromstring(content)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     delete=False) as temp:
        temp.write(content)
        temp_path = Path(temp.name)
    temp_path.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--username", default=os.getenv("GITHUB_REPOSITORY_OWNER"))
    parser.add_argument("--output", type=Path, default=Path("assets/generated/stats.svg"))
    parser.add_argument("--validate", nargs="+", type=Path)
    args = parser.parse_args()
    if args.validate:
        validate(args.validate)
    else:
        if not args.username:
            parser.error("--username is required")
        metrics = collect(args.username, os.getenv("GITHUB_TOKEN"))
        write_svg(args.output, render(args.username, metrics))
        validate([args.output])
        print(f"Generated {args.output}")


if __name__ == "__main__":
    main()
