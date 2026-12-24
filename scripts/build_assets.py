#!/usr/bin/env python3
"""Minify first-party CSS and JavaScript while keeping source files intact."""

from pathlib import Path
from shutil import copy2

from rcssmin import cssmin
from rjsmin import jsmin


ROOT = Path(__file__).resolve().parents[1]
CSS_FILES = (
    "style.css",
    "about-2.css",
    "admin.css",
    "booking.css",
    "events.css",
    "gallery.css",
    "hotel.css",
)
JS_FILES = (
    "script.js",
    "about-2.js",
    "admin.js",
    "booking.js",
    "events.js",
    "gallery.js",
    "hotel.js",
)


def build_group(files: tuple[str, ...], minifier) -> list[tuple[str, int, int]]:
    results = []
    for name in files:
        source = ROOT / name
        if not source.is_file():
            continue
        original = source.read_text(encoding="utf-8")
        output = minifier(original)
        destination = source.with_name(f"{source.stem}.min{source.suffix}")
        destination.write_text(output, encoding="utf-8")
        results.append((destination.name, source.stat().st_size, destination.stat().st_size))
    return results


def main() -> None:
    results = build_group(CSS_FILES, cssmin) + build_group(JS_FILES, jsmin)
    output = ROOT / "dist"
    output.mkdir(exist_ok=True)
    copy2(ROOT / "events.min.css", output / "events.min.css")
    for name in ("inquiry.html", "inquiry.css", "inquiry.js"):
        copy2(ROOT / name, output / name)
    for name, before, after in results:
        saved = before - after
        percent = (saved / before * 100) if before else 0
        print(f"{name}: {before:,} -> {after:,} bytes ({percent:.1f}% smaller)")
    print(f"Built {len(results)} minified CSS/JS files.")


if __name__ == "__main__":
    main()
