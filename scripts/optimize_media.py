#!/usr/bin/env python3
"""Create WebP derivatives and responsive image sources for the site."""

from __future__ import annotations

import html
import json
import re
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import quote, unquote

import imageio_ffmpeg
from PIL import Image, ImageOps
from fontTools.ttLib import TTFont


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
OPTIMIZED = ASSETS / "optimized"
RASTER_RE = re.compile(r"\.(?:png|jpe?g|webp)$", re.IGNORECASE)
ASSET_RE = re.compile(
    r"[\"'](assets/[^\"']+?\.(?:png|jpe?g|webp))[\"']", re.IGNORECASE
)
IMAGE_FILES = (".html", ".css", ".js")


def source_documents() -> list[Path]:
    return [
        path
        for path in ROOT.iterdir()
        if path.is_file() and path.suffix.lower() in IMAGE_FILES
    ]


def referenced_images() -> list[Path]:
    found: set[Path] = set()
    for document in source_documents():
        contents = document.read_text(encoding="utf-8")
        for match in ASSET_RE.finditer(contents):
            relative = unquote(html.unescape(match.group(1))).split("?", 1)[0]
            candidate = (ROOT / relative).resolve()
            if (
                candidate.is_file()
                and candidate.is_relative_to(ASSETS.resolve())
                and not candidate.is_relative_to(OPTIMIZED.resolve())
                and RASTER_RE.search(candidate.name)
                and candidate.name.lower() != "sagar-tarang-favicon.png"
            ):
                found.add(candidate)
    return sorted(found)


def optimized_relative(source: Path) -> Path:
    relative = source.relative_to(ASSETS)
    stem = relative.stem.replace(" ", "-")
    return Path("assets") / "optimized" / relative.parent / f"{stem}.webp"


def save_webp(image: Image.Image, destination: Path, quality: int) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    image_info = image.info
    if image.mode not in ("RGB", "RGBA"):
        image = image.convert("RGBA" if "A" in image.getbands() else "RGB")
    save_options = {
        "format": "WEBP",
        "quality": quality,
        "method": 6,
        "exact": True,
    }
    if "A" in image.getbands():
        save_options["alpha_quality"] = 100
    if image_info.get("icc_profile"):
        save_options["icc_profile"] = image_info["icc_profile"]
    image.save(destination, **save_options)


def resize_to_width(image: Image.Image, target_width: int) -> Image.Image:
    target_height = max(1, round(image.height * target_width / image.width))
    return image.resize((target_width, target_height), Image.Resampling.LANCZOS)


def compress_image(source: Path) -> dict:
    relative_source = source.relative_to(ROOT).as_posix()
    relative_output = optimized_relative(source)
    output = ROOT / relative_output

    with Image.open(source) as opened:
        if getattr(opened, "n_frames", 1) > 1 and opened.format != "MPO":
            image = ImageOps.exif_transpose(opened).copy()
            return {
                "source": relative_source,
                "url": relative_source,
                "width": image.width,
                "height": image.height,
                "originalWidth": image.width,
                "originalHeight": image.height,
                "originalBytes": source.stat().st_size,
                "bytes": source.stat().st_size,
                "alpha": "A" in image.getbands(),
                "variants": [],
            }
        if opened.format == "MPO":
            opened.seek(0)
        image = ImageOps.exif_transpose(opened).copy()

    original_width, original_height = image.size
    alpha = "A" in image.getbands()
    full = image.copy()
    full.thumbnail((2200, 2200), Image.Resampling.LANCZOS)
    save_webp(full, output, 90 if alpha else 82)

    variants = []
    for target_width in (600, 1100):
        if original_width <= target_width:
            continue
        variant_relative = relative_output.with_name(
            f"{relative_output.stem}-{target_width}w.webp"
        )
        variant = resize_to_width(image, target_width)
        variant_path = ROOT / variant_relative
        save_webp(variant, variant_path, 90 if alpha else 76)
        variants.append(
            {
                "url": variant_relative.as_posix(),
                "width": variant.width,
                "height": variant.height,
                "bytes": variant_path.stat().st_size,
            }
        )

    return {
        "source": relative_source,
        "url": relative_output.as_posix(),
        "width": full.width,
        "height": full.height,
        "originalWidth": original_width,
        "originalHeight": original_height,
        "originalBytes": source.stat().st_size,
        "bytes": output.stat().st_size,
        "alpha": alpha,
        "variants": variants,
    }


def encode_video() -> dict:
    source = ASSETS / "hero-video.mp4"
    output = OPTIMIZED / "hero-video.mp4"
    output.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()

    chosen_crf = None
    for crf in (28, 30, 32, 34):
        command = [
            ffmpeg,
            "-y",
            "-i",
            str(source),
            "-map",
            "0:v:0",
            "-an",
            "-vf",
            "scale='min(1280,iw)':-2",
            "-c:v",
            "libx264",
            "-preset",
            "slow",
            "-crf",
            str(crf),
            "-profile:v",
            "high",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "-map_metadata",
            "-1",
            str(output),
        ]
        subprocess.run(
            command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        chosen_crf = crf
        if output.stat().st_size <= 5_000_000:
            break

    if output.stat().st_size > 5_000_000:
        raise RuntimeError("The encoded hero video is still larger than 5 MB.")

    with tempfile.NamedTemporaryFile(suffix=".png") as frame_file:
        subprocess.run(
            [
                ffmpeg,
                "-y",
                "-ss",
                "1.5",
                "-i",
                str(source),
                "-frames:v",
                "1",
                "-vf",
                "scale='min(1100,iw)':-2",
                frame_file.name,
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        poster = OPTIMIZED / "hero-poster.webp"
        with Image.open(frame_file.name) as frame:
            poster_image = ImageOps.exif_transpose(frame).convert("RGB")
            save_webp(poster_image, poster, 78)

    return {
        "source": source.relative_to(ROOT).as_posix(),
        "sourceBytes": source.stat().st_size,
        "url": output.relative_to(ROOT).as_posix(),
        "bytes": output.stat().st_size,
        "crf": chosen_crf,
        "poster": poster.relative_to(ROOT).as_posix(),
        "posterBytes": poster.stat().st_size,
    }


def write_report(images: list[dict], video: dict, font: dict | None = None) -> None:
    manifest = {
        "images": images,
        "video": video,
        "font": font,
        "imageSourceBytes": sum(image["originalBytes"] for image in images),
        "imageOptimizedBytes": sum(
            image["bytes"] + sum(v["bytes"] for v in image["variants"])
            for image in images
        ),
    }
    (OPTIMIZED / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )


def convert_local_font() -> dict | None:
    source = ROOT / "fonts" / "font 1.otf"
    if not source.exists():
        return None
    output = ROOT / "fonts" / "font-1.woff2"
    font = TTFont(source)
    font.flavor = "woff2"
    font.save(output)
    return {
        "source": source.relative_to(ROOT).as_posix(),
        "sourceBytes": source.stat().st_size,
        "url": output.relative_to(ROOT).as_posix(),
        "bytes": output.stat().st_size,
    }


def main() -> None:
    if (OPTIMIZED / "manifest.json").exists():
        raise SystemExit(
            "assets/optimized/manifest.json already exists; this source-to-output optimization is complete."
        )

    images = [compress_image(path) for path in referenced_images()]
    video = encode_video()
    font = convert_local_font()

    replacements = {
        image["source"]: image["url"] for image in images
    }
    replacements["assets/hero-video.mp4"] = video["url"]
    if font:
        replacements[font["source"]] = font["url"]

    for document in source_documents():
        contents = document.read_text(encoding="utf-8")
        for old, new in sorted(replacements.items(), key=lambda item: -len(item[0])):
            contents = contents.replace(old, new)
        if document.suffix.lower() == ".html":
            contents = make_google_fonts_nonblocking(contents)
            contents = use_minified_references(contents)
        if document.name in ("booking.js", "gallery.js"):
            contents = add_dynamic_image_metadata(contents, images)
            contents = update_dynamic_images(contents, document.name)
        if document.name == "hotel.css":
            contents = contents.replace(
                'url("fonts/font-1.woff2") format("opentype")',
                'url("fonts/font-1.woff2") format("woff2")',
            )
            contents = re.sub(
                r'(@font-face\s*\{[^}]*font-family:\s*"HotelFont";)',
                r"\1\n  font-display: swap;",
                contents,
                count=1,
                flags=re.S,
            )
        if document.suffix.lower() == ".html":
            contents = add_image_attributes(document.name, contents, images)
            if document.name == "index.html":
                contents = add_home_video_poster(contents, video["poster"])
                contents = add_lazy_youtube(contents)
            if document.name == "hotel.html":
                contents = add_hotel_background_preload(contents)
        document.write_text(contents, encoding="utf-8")

    write_report(images, video, font)
    print(json.dumps({"images": len(images), "video": video}, indent=2))


def add_image_attributes(page_name: str, contents: str, images: list[dict]) -> str:
    by_url = {entry["url"]: entry for entry in images}
    reverse = {entry["source"]: entry for entry in images}

    def set_attribute(tag: str, name: str, value: str) -> str:
        attr = re.compile(rf"\s{re.escape(name)}\s*=\s*([\"']).*?\1", re.I | re.S)
        replacement = f' {name}="{html.escape(value, quote=True)}"'
        if attr.search(tag):
            return attr.sub(replacement, tag, count=1)
        trimmed = tag.rstrip()
        if trimmed.endswith("/>"):
            return trimmed[:-2].rstrip() + replacement + " />"
        return trimmed[:-1].rstrip() + replacement + ">"

    def is_priority(tag: str, src: str, index: int) -> bool:
        cls = re.search(r"\bclass\s*=\s*([\"'])(.*?)\1", tag, re.I | re.S)
        classes = set(cls.group(2).split()) if cls else set()
        if page_name == "index.html":
            return "img" in classes
        if page_name == "events.html":
            return "Events at Sagar Tarang Beach Resort" in tag
        if page_name == "about-2.html":
            return "about-2-image" in classes
        if page_name == "admin.html":
            return "login-logo" in classes
        if page_name == "hotel.html":
            return "door-img-left" in classes
        if page_name == "gallery.html":
            return "card-bg-img" in classes and index == 1
        if page_name == "booking.html":
            return "logo-img" not in classes and index == 1
        if page_name in ("pool.html", "beach.html"):
            return index == 0
        return False

    image_index = 0

    def process_tag(match: re.Match) -> str:
        nonlocal image_index
        tag = match.group(0)
        src_match = re.search(r"\bsrc\s*=\s*([\"'])(.*?)\1", tag, re.I | re.S)
        src = html.unescape(src_match.group(2)) if src_match else ""
        info = by_url.get(src)
        if info is None:
            source_key = src
            info = reverse.get(source_key)
        if info:
            width, height = info["width"], info["height"]
            tag = set_attribute(tag, "width", str(width))
            tag = set_attribute(tag, "height", str(height))
            variants = info["variants"]
            if variants and not re.search(r"\bsrcset\s*=", tag, re.I):
                candidates = [
                    f'{quote(variant["url"], safe="/:@") } {variant["width"]}w'
                    for variant in variants
                ]
                candidates.append(f'{quote(info["url"], safe="/:@")} {info["width"]}w')
                tag = set_attribute(tag, "srcset", ", ".join(candidates))
                cls = re.search(r"\bclass\s*=\s*([\"'])(.*?)\1", tag, re.I | re.S)
                classes = set(cls.group(2).split()) if cls else set()
                if "logo-img" in classes or "end" in classes or "login-logo" in classes:
                    sizes = "80px"
                elif "img" in classes:
                    sizes = "(max-width: 480px) 180px, (max-width: 768px) 240px, 450px"
                elif "card-bg-img" in classes or "collage-img" in classes:
                    sizes = "(max-width: 768px) 70vw, 25vw"
                elif "door-img-left" in classes or "door-img-right" in classes:
                    sizes = "(max-width: 768px) 90vw, 55vw"
                elif "room-image-area" in classes:
                    sizes = "(max-width: 768px) 90vw, 45vw"
                else:
                    sizes = "(max-width: 768px) 100vw, 50vw"
                tag = set_attribute(tag, "sizes", sizes)
        else:
            local_src = unquote(src.split("?", 1)[0])
            image_path = (ROOT / local_src).resolve()
            if src and image_path.is_file() and image_path.is_relative_to(ASSETS.resolve()):
                try:
                    with Image.open(image_path) as opened:
                        width, height = ImageOps.exif_transpose(opened).size
                except Exception:
                    width, height = 1200, 800
            else:
                width, height = 1200, 800
            tag = set_attribute(tag, "width", str(width))
            tag = set_attribute(tag, "height", str(height))

        high = is_priority(tag, src, image_index)
        if high:
            tag = set_attribute(tag, "loading", "eager")
            tag = set_attribute(tag, "fetchpriority", "high")
            tag = set_attribute(tag, "decoding", "sync")
        else:
            cls = re.search(r"\bclass\s*=\s*([\"'])(.*?)\1", tag, re.I | re.S)
            classes = set(cls.group(2).split()) if cls else set()
            if "logo-img" in classes or "login-logo" in classes or "admin-logo" in classes:
                tag = set_attribute(tag, "loading", "eager")
            else:
                tag = set_attribute(tag, "loading", "lazy")
            tag = set_attribute(tag, "decoding", "async")
        image_index += 1
        return tag

    return re.sub(r"<img\b[^>]*>", process_tag, contents, flags=re.I | re.S)


def add_home_video_poster(contents: str, poster_url: str) -> str:
    contents = re.sub(
        r'(<video\b[^>]*class="hero-video"[^>]*?)\s+preload="[^"]*"',
        rf'\1 poster="{poster_url}" preload="metadata"',
        contents,
        count=1,
        flags=re.I,
    )
    if "poster=\"" not in contents:
        contents = re.sub(
            r'(<video\b[^>]*class="hero-video"[^>]*?)>',
            rf'\1 poster="{poster_url}" preload="metadata">',
            contents,
            count=1,
            flags=re.I,
        )
    preload = (
        f'<link rel="preload" as="image" href="{poster_url}" '
        'fetchpriority="high">'
    )
    return contents.replace("</head>", f"  {preload}\n</head>", 1)


def add_lazy_youtube(contents: str) -> str:
    return re.sub(
        r'(<iframe\b(?=[^>]*youtube\.com/embed/)[^>]*?)(?=>)',
        r'\1 loading="lazy"',
        contents,
        count=1,
        flags=re.I | re.S,
    )


def add_dynamic_image_metadata(contents: str, images: list[dict]) -> str:
    metadata = {}
    for entry in images:
        if entry["url"] not in contents:
            continue
        candidates = [
            f'{quote(variant["url"], safe="/:@")} {variant["width"]}w'
            for variant in entry["variants"]
        ]
        candidates.append(f'{quote(entry["url"], safe="/:@")} {entry["width"]}w')
        metadata[entry["url"]] = {
            "width": entry["width"],
            "height": entry["height"],
            "srcset": ", ".join(candidates) if entry["variants"] else "",
            "sizes": "(max-width: 768px) 90vw, 45vw",
        }
    if not metadata:
        return contents
    declaration = (
        "const optimizedImageMetadata = Object.freeze("
        + json.dumps(metadata, ensure_ascii=False, separators=(",", ":"))
        + ");\n"
        "const applyOptimizedImageMetadata = (image, source) => {\n"
        "  const metadata = optimizedImageMetadata[source];\n"
        "  if (!metadata) return;\n"
        "  image.width = metadata.width;\n"
        "  image.height = metadata.height;\n"
        "  if (metadata.srcset) image.srcset = metadata.srcset;\n"
        "  image.sizes = metadata.sizes;\n"
        "};\n\n"
    )
    return declaration + contents


def update_dynamic_images(contents: str, page_name: str) -> str:
    if page_name == "booking.js":
        contents = contents.replace(
            "images.forEach((imgSrc) => {",
            "images.forEach((imgSrc, index) => {",
            1,
        )
        contents = contents.replace(
            "            img.src = imgSrc;\n\n            img.alt =",
            "            img.loading = index === 0 ? 'eager' : 'lazy';\n"
            "            img.decoding = 'async';\n"
            "            if (index === 0) img.fetchPriority = 'high';\n"
            "            applyOptimizedImageMetadata(img, imgSrc);\n"
            "            img.src = imgSrc;\n\n            img.alt =",
            1,
        )
        contents = contents.replace(
            "                img.src = fallbackImage;\n",
            "                applyOptimizedImageMetadata(img, fallbackImage);\n"
            "                img.src = fallbackImage;\n",
            1,
        )
        return contents

    contents = contents.replace(
        '        <img class="collage-img" src="${encodeURI(src)}" alt="${folderName} moment ${index + 1}" loading="lazy" />',
        '        <img class="collage-img" src="${encodeURI(src)}" alt="${folderName} moment ${index + 1}" loading="lazy" decoding="async" />',
        1,
    )
    marker = "      // Trigger the upward push animation\n"
    contents = contents.replace(
        marker,
        "      applyOptimizedImageMetadata(item.querySelector('.collage-img'), src);\n\n"
        "      // Trigger the upward push animation\n",
        1,
    )
    contents = contents.replace(
        "    lightboxActiveImg.src = encodeURI(src);",
        "    applyOptimizedImageMetadata(lightboxActiveImg, src);\n"
        "    lightboxActiveImg.loading = 'eager';\n"
        "    lightboxActiveImg.decoding = 'async';\n"
        "    lightboxActiveImg.src = encodeURI(src);",
        1,
    )
    return contents


def add_hotel_background_preload(contents: str) -> str:
    preload = (
        '<link rel="preload" as="image" '
        'href="assets/optimized/hotel/background.webp" fetchpriority="high">'
    )
    font_preload = (
        '<link rel="preload" href="fonts/font-1.woff2" as="font" '
        'type="font/woff2" crossorigin>'
    )
    contents = contents.replace("</head>", f"  {font_preload}\n</head>", 1)
    return contents.replace("</head>", f"  {preload}\n</head>", 1)


def make_google_fonts_nonblocking(contents: str) -> str:
    link_pattern = re.compile(r"<link\b[^>]*>", re.I | re.S)

    def update_link(match: re.Match) -> str:
        tag = match.group(0)
        rel = re.search(r"\brel\s*=\s*([\"'])(.*?)\1", tag, re.I | re.S)
        href = re.search(r"\bhref\s*=\s*([\"'])(.*?)\1", tag, re.I | re.S)
        if not rel or rel.group(2).lower() != "stylesheet" or not href:
            return tag
        if re.search(r'\bmedia\s*=\s*(["\'])print\1', tag, re.I):
            return tag
        url = html.unescape(href.group(2))
        if not url.startswith("https://fonts.googleapis.com/css2?"):
            return tag
        safe_url = html.escape(url, quote=True)
        return (
            f'<link rel="preload" as="style" href="{safe_url}">\n'
            f'<link rel="stylesheet" href="{safe_url}" media="print" '
            'onload="this.media=\'all\'">\n'
            f'<noscript><link rel="stylesheet" href="{safe_url}"></noscript>'
        )

    contents = link_pattern.sub(update_link, contents)

    for host in ("https://fonts.googleapis.com", "https://fonts.gstatic.com"):
        seen = False

        def dedupe_preconnect(match: re.Match) -> str:
            nonlocal seen
            tag = match.group(0)
            href = re.search(r"\bhref\s*=\s*([\"'])(.*?)\1", tag, re.I)
            if not href or html.unescape(href.group(2)).rstrip("/") != host:
                return tag
            if seen:
                return ""
            seen = True
            return tag

        contents = re.sub(r"<link\b[^>]*>", dedupe_preconnect, contents, flags=re.I | re.S)
    return contents


def use_minified_references(contents: str) -> str:
    bundles = (
        "style.css",
        "about-2.css",
        "admin.css",
        "booking.css",
        "events.css",
        "gallery.css",
        "hotel.css",
        "script.js",
        "about-2.js",
        "admin.js",
        "booking.js",
        "events.js",
        "gallery.js",
        "hotel.js",
    )
    for filename in bundles:
        stem, suffix = Path(filename).stem, Path(filename).suffix
        minified = f"{stem}.min{suffix}?v=2.0.0"
        pattern = re.compile(
            rf'([\"\']){re.escape(filename)}(?:\?[^\"\']*)?([\"\'])',
            re.I,
        )
        contents = pattern.sub(lambda match: match.group(1) + minified + match.group(2), contents)
    return contents


if __name__ == "__main__":
    main()
