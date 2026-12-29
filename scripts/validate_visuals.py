"""Validate the SVGs displayed on the GitHub profile before publication."""
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
FILES = (
    "assets/header.svg",
    "assets/footer.svg",
    "assets/generated/development-activity.svg",
    "assets/generated/top-languages-filtered.svg",
    "assets/generated/snake-dark.svg",
    "assets/generated/snake-light.svg",
)
ERROR_MARKERS = ("something went wrong", "resource not accessible", "rate limit exceeded", "could not fetch")

def validate():
    for name in FILES:
        root = ET.parse(ROOT / name).getroot()
        if root.tag != "{http://www.w3.org/2000/svg}svg":
            raise ValueError(f"{name}: not a valid SVG")
        text = " ".join(root.itertext()).casefold()
        if any(marker in text for marker in ERROR_MARKERS):
            raise ValueError(f"{name}: SVG contains an error message")
        if name.endswith("top-languages-filtered.svg") and "jupyter notebook" in text:
            raise ValueError(f"{name}: Jupyter Notebook was not filtered")
        if name.endswith("development-activity.svg") and not all(label in text for label in ("all time", "authored commits", "repositories contributed to", "active commit days", "merged pull requests")):
            raise ValueError(f"{name}: missing activity metrics")
        print(f"Validated {name}")

if __name__ == "__main__":
    validate()
