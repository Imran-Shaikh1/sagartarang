#!/usr/bin/env python3
"""Assemble only public website files into Vercel's static output directory."""

from __future__ import annotations

from pathlib import Path
from html.parser import HTMLParser
import re
import shutil
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
STATIC_DIRS = (
    Path("assets/optimized"),
)
STATIC_FILES = (
    Path("assets/sagar-tarang-favicon.png"),
    Path("fonts/font-1.woff2"),
)
CSS_URL = re.compile(r"url\(\s*(['\"]?)(.*?)\1\s*\)", re.IGNORECASE)


class HTMLReferences(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.paths: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for name, value in attrs:
            if not value:
                continue
            if name in {"href", "src", "poster"}:
                self.paths.append(value)
            elif name == "srcset":
                self.paths.extend(candidate.strip().split()[0] for candidate in value.split(",") if candidate.strip())


def verify_references() -> None:
    references: list[tuple[Path, str]] = []
    for html_file in DIST.glob("*.html"):
        parser = HTMLReferences()
        parser.feed(html_file.read_text(encoding="utf-8"))
        references.extend((html_file, reference) for reference in parser.paths)

    for css_file in DIST.glob("*.min.css"):
        css = css_file.read_text(encoding="utf-8")
        references.extend((css_file, match.group(2)) for match in CSS_URL.finditer(css))

    missing: list[str] = []
    checked = 0
    for source, reference in references:
        parsed = urlsplit(reference)
        if parsed.scheme or not parsed.path or parsed.path.startswith("#"):
            continue
        target = unquote(parsed.path).lstrip("/")
        if target.startswith("api/") and not Path(target).suffix:
            target = f"{target}.js"
            if (ROOT / target).is_file():
                checked += 1
                continue
        if (DIST / target).is_file():
            checked += 1
        else:
            missing.append(f"{source.name} -> {reference}")

    if missing:
        raise FileNotFoundError("Broken local references in dist/:\n" + "\n".join(missing))
    print(f"Verified {checked} local page and asset references in dist/.")


def main() -> None:
    html_files = sorted(ROOT.glob("*.html"))
    minified_files = sorted(ROOT.glob("*.min.css")) + sorted(ROOT.glob("*.min.js"))
    if not html_files:
        raise RuntimeError("No root HTML pages found to stage for Vercel.")

    for relative_path in STATIC_FILES + STATIC_DIRS:
        if not (ROOT / relative_path).exists():
            raise FileNotFoundError(f"Required static path is missing: {relative_path}")

    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)

    for source in [*html_files, *minified_files, *(ROOT / path for path in STATIC_FILES)]:
        destination = DIST / source.relative_to(ROOT)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)

    for relative_path in STATIC_DIRS:
        shutil.copytree(ROOT / relative_path, DIST / relative_path)

    verify_references()
    copied = sum(1 for path in DIST.rglob("*") if path.is_file())
    print(f"Staged {len(html_files)} pages and {copied - len(html_files)} public assets in dist/.")


if __name__ == "__main__":
    main()
