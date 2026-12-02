"""
Visuals for Content Studio videos.

Finds public-domain paintings on Wikimedia Commons for each scene and composes a
1080x1920 background frame: the painting centred over a blurred, darkened copy of itself.
Every image used is recorded with its title, author and licence for the video description.
"""

import io
import os
import re
import time

import requests
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

FRAME_W, FRAME_H = 1080, 1920
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
HEADERS = {"User-Agent": "LifeOS-ContentStudio/1.0 (personal project; Wikimedia API etiquette)"}

# Searched when a scene's own query finds nothing usable.
FALLBACK_QUERIES = [
    "Raja Ravi Varma Krishna",
    "Krishna Arjuna chariot painting",
    "Bhagavad Gita painting",
    "Mahabharata painting",
]
# Licences that need no permission. Attribution is still given in the description.
PUBLIC_DOMAIN_LICENSES = {"public domain", "pd", "cc0"}
MIN_IMAGE_HEIGHT = 500


def _strip_html(value: str) -> str:
    return re.sub(r"<[^>]+>", "", value or "").strip()


def search_public_domain_images(query: str, limit: int = 12) -> list[dict]:
    """Return candidate public-domain images for a search query, best first."""
    params = {
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrnamespace": 6,  # File: namespace
        "gsrsearch": f"{query} filetype:bitmap",
        "gsrlimit": limit,
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": 1400,
        "iiextmetadatafilter": "LicenseShortName|Artist",
    }
    try:
        resp = requests.get(COMMONS_API, params=params, headers=HEADERS, timeout=20)
        resp.raise_for_status()
        pages = resp.json().get("query", {}).get("pages", {})
    except (requests.RequestException, ValueError):
        return []

    results = []
    for page in sorted(pages.values(), key=lambda p: p.get("index", 0)):
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata") or {}
        license_name = _strip_html(meta.get("LicenseShortName", {}).get("value", ""))
        if license_name.lower() not in PUBLIC_DOMAIN_LICENSES:
            continue
        if info.get("mime") not in ("image/jpeg", "image/png"):
            continue
        if (info.get("height") or 0) < MIN_IMAGE_HEIGHT:
            continue
        results.append({
            "title": page.get("title", "").removeprefix("File:"),
            "url": info.get("thumburl") or info.get("url"),
            "page_url": info.get("descriptionurl", ""),
            "artist": _strip_html(meta.get("Artist", {}).get("value", "")) or "Unknown",
            "license": license_name,
        })
    return results


def pick_images(queries: list[str], download_dir: str) -> list[dict]:
    """
    Download one public-domain image per query (avoiding repeats where possible).
    Returns [{"path", "title", "artist", "license", "page_url"}] aligned with `queries`.
    Raises RuntimeError if not even the fallback queries return an image.
    """
    os.makedirs(download_dir, exist_ok=True)
    used_titles: set[str] = set()
    cache: dict[str, list[dict]] = {}
    picked: list[dict] = []

    def candidates(q: str) -> list[dict]:
        if q not in cache:
            cache[q] = search_public_domain_images(q)
        return cache[q]

    for i, query in enumerate(queries):
        path = os.path.join(download_dir, f"scene_{i + 1}.jpg")
        choice = None
        for q in [query, *FALLBACK_QUERIES]:
            options = candidates(q)
            # Prefer images not used yet in this video, then allow repeats.
            ordered = [c for c in options if c["title"] not in used_titles] + \
                      [c for c in options if c["title"] in used_titles]
            for candidate in ordered[:4]:
                if _download(candidate["url"], path):
                    choice = candidate
                    break
            if choice:
                break

        if not choice:
            if picked:  # reuse an earlier image rather than fail the whole video
                picked.append(dict(picked[-1]))
                continue
            raise RuntimeError("No public-domain images could be downloaded from Wikimedia Commons.")

        used_titles.add(choice["title"])
        picked.append({**{k: choice[k] for k in ("title", "artist", "license", "page_url")}, "path": path})
    return picked


def _download(url: str, path: str, attempts: int = 3) -> bool:
    """Download an image to `path` as JPEG. Backs off on rate limits; returns False on failure."""
    for attempt in range(attempts):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=30)
            if resp.status_code == 429 or resp.status_code >= 500:
                time.sleep(2 * (attempt + 1))
                continue
            if resp.status_code != 200:
                return False
            Image.open(io.BytesIO(resp.content)).convert("RGB").save(path, "JPEG", quality=92)
            return True
        except (requests.RequestException, OSError):
            time.sleep(1)
    return False


def compose_background(image_path: str, out_path: str) -> str:
    """Painting centred on a blurred, darkened fill of itself, at 1080x1920."""
    src = Image.open(image_path).convert("RGB")

    fill = ImageOps.fit(src, (FRAME_W, FRAME_H), method=Image.LANCZOS)
    fill = fill.filter(ImageFilter.GaussianBlur(28))
    fill = ImageEnhance.Brightness(fill).enhance(0.45)

    # Leave room for the caption band at the bottom third.
    max_w, max_h = FRAME_W - 80, int(FRAME_H * 0.62)
    painting = ImageOps.contain(src, (max_w, max_h), method=Image.LANCZOS)
    x = (FRAME_W - painting.width) // 2
    y = int(FRAME_H * 0.12) + (max_h - painting.height) // 2

    shadow = Image.new("RGB", (painting.width + 24, painting.height + 24), (0, 0, 0))
    fill.paste(Image.blend(fill.crop((x - 12, y - 12, x + shadow.width - 12, y + shadow.height - 12)), shadow, 0.5),
               (x - 12, y - 12))
    fill.paste(painting, (x, y))
    fill.save(out_path, "JPEG", quality=92)
    return out_path


def credits_text(images: list[dict]) -> str:
    """Attribution lines for the video description (one per distinct image)."""
    seen, lines = set(), []
    for img in images:
        if img["title"] in seen:
            continue
        seen.add(img["title"])
        lines.append(f"• {img['title']} — {img['artist']} ({img['license']}, Wikimedia Commons)")
    return "\n".join(lines)
