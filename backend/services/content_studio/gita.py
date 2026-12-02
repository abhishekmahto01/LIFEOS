"""
Bhagavad Gita verse data for the Content Studio.

Only the Sanskrit verse (public domain) is fetched. Meanings and explanations are
written fresh by the script agent — no modern translation is copied.
"""

import requests

# Verses per chapter, matching the verse source below: 18 chapters, 701 verses.
# (Many editions count 700 by not numbering Arjuna's question that opens chapter 13.)
VERSE_COUNTS = [47, 72, 43, 42, 29, 47, 30, 28, 34, 42, 55, 20, 35, 27, 20, 24, 28, 78]
TOTAL_VERSES = sum(VERSE_COUNTS)

_SOURCES = [
    "https://vedicscriptures.github.io/slok/{chapter}/{verse}/",
    "https://raw.githubusercontent.com/vedicscriptures/bhagavad-gita-data/main/slok/bhagavadgita_chapter_{chapter}_slok_{verse}.json",
]
_HEADERS = {"User-Agent": "LifeOS-ContentStudio/1.0 (personal project)"}


def is_valid_verse(chapter: int, verse: int) -> bool:
    return 1 <= chapter <= len(VERSE_COUNTS) and 1 <= verse <= VERSE_COUNTS[chapter - 1]


def next_verse(chapter: int, verse: int) -> tuple[int, int]:
    """The verse after (chapter, verse); wraps from 18.78 back to 1.1."""
    if not is_valid_verse(chapter, verse):
        raise ValueError(f"Invalid Bhagavad Gita reference {chapter}.{verse}.")
    if verse < VERSE_COUNTS[chapter - 1]:
        return chapter, verse + 1
    if chapter < len(VERSE_COUNTS):
        return chapter + 1, 1
    return 1, 1


def verse_number(chapter: int, verse: int) -> int:
    """1-based position of a verse in the whole Gita (1..700)."""
    return sum(VERSE_COUNTS[: chapter - 1]) + verse


def fetch_shloka(chapter: int, verse: int) -> dict:
    """
    Return {"sanskrit": str, "speaker": str} for a verse.
    Raises RuntimeError if no source answers with the verse.
    """
    if not is_valid_verse(chapter, verse):
        raise ValueError(f"Invalid Bhagavad Gita reference {chapter}.{verse}.")

    last_error = None
    for template in _SOURCES:
        url = template.format(chapter=chapter, verse=verse)
        try:
            resp = requests.get(url, headers=_HEADERS, timeout=20)
            if resp.status_code != 200:
                last_error = f"HTTP {resp.status_code}"
                continue
            data = resp.json()
            sanskrit = (data.get("slok") or "").strip()
            if sanskrit:
                return {"sanskrit": sanskrit, "speaker": (data.get("speaker") or "").strip()}
            last_error = "empty verse"
        except (requests.RequestException, ValueError) as e:
            last_error = type(e).__name__
    raise RuntimeError(f"Could not fetch Bhagavad Gita {chapter}.{verse} ({last_error}).")
