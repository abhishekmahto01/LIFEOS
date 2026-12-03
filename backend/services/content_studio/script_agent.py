"""
Script agent: turns one Bhagavad Gita verse into a short Hindi video script
(scene by scene) using Claude with structured JSON output.
"""

import json
import os

import anthropic

from config import Config

# Claude Opus 5.5 list prices (USD per 1M tokens), used to track spend against the monthly budget.
PRICE_PER_MTOK = {"claude-opus-5-5": (4.0, 20.0)}
DEFAULT_PRICE = (4.0, 20.0)

MIN_SCENES, MAX_SCENES = 4, 7

SYSTEM_PROMPT = """You write scripts for "Gita Shlok by Shlok", a daily Hindi short-video series (YouTube Shorts and Instagram Reels, 45–75 seconds). Each video tells one short real-life story and shows how one Bhagavad Gita verse speaks to it.

The audience is young Indians who are curious about the Gita but have never read it. They watch on a phone, often half-distracted, so every line must be simple, warm and easy to follow when heard once.

Write in natural, everyday Hindi in Devanagari script. Use common words; when a Sanskrit term matters, say it and explain it in the same breath. Do not use English words written in Devanagari unless they are everyday Hindi (like "मोबाइल").

Faithfulness comes first. Explain what the verse actually says, in its context in the dialogue (who is speaking to whom, and why). Never stretch the verse to fit the story; pick a story that fits the verse. Where interpretations genuinely differ, give the widely accepted plain meaning and say "एक अर्थ यह है". Be respectful toward the text and toward every tradition.

Choose one kind of story:
- "everyday": a realistic situation from ordinary Indian life (a student before results, a young employee facing a hard boss, a parent, a small shopkeeper). Introduce it clearly as a story, for example "यह कहानी है नेहा की…". Do not present it as something that really happened.
- "true_story": a well-documented event from the life of a real public figure or from history. Use this only when you are certain of the facts, the verse genuinely fits, and the story treats the person respectfully. Never invent quotes, dates, numbers or private details, and do not attribute views on the Gita to anyone unless that is documented.
When in doubt, choose "everyday".

Structure the video as 4 to 7 scenes:
- Scene 1: the hook — the moment of struggle in the story, in one or two sentences. (The Sanskrit verse appears on screen during this scene; do not read it out.)
- Middle scenes: the story unfolds to its turning point; then what the verse says, in plain words and in its context; then how it changes the story's ending.
- Last scene: one practical takeaway for today, then invite the viewer to follow for tomorrow's verse.

Keep the total narration between 110 and 170 Hindi words so the video lasts about a minute.

For each scene also give:
- on_screen_text: a short Hindi caption of at most 8 words that reinforces the narration.
- visual_query: 3 to 6 English words describing a classical Indian painting to show, chosen from subjects common in public-domain art (for example "Krishna Arjuna chariot Kurukshetra", "Krishna flute painting", "Raja Ravi Varma Arjuna", "Mahabharata battle painting", "meditating sage painting", "Indian village painting"). Never ask for photos of modern people.

Also return:
- story_kind: "everyday" or "true_story".
- factual_claims: every checkable fact the script states about the real world — names of real people, events, dates, places, numbers, quotes — each as one short sentence. Leave it empty for an everyday story that states no real-world facts.
- a title (at most 80 characters, Hindi, including the verse reference like "गीता 2.47"), a YouTube description in Hindi (2–4 short paragraphs ending with the verse reference), 5 to 8 hashtags (single words without the # sign, Hindi or English), and accuracy_notes: anything a human reviewer should double-check, or an empty string."""

SCRIPT_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "meaning_hi": {"type": "string", "description": "One-sentence plain Hindi meaning of the verse."},
        "scenes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "narration": {"type": "string"},
                    "on_screen_text": {"type": "string"},
                    "visual_query": {"type": "string"},
                },
                "required": ["narration", "on_screen_text", "visual_query"],
                "additionalProperties": False,
            },
        },
        "description": {"type": "string"},
        "hashtags": {"type": "array", "items": {"type": "string"}},
        "accuracy_notes": {"type": "string"},
        "story_kind": {"type": "string", "enum": ["everyday", "true_story"]},
        "factual_claims": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["title", "meaning_hi", "scenes", "description", "hashtags", "accuracy_notes",
                 "story_kind", "factual_claims"],
    "additionalProperties": False,
}


def api_key_configured() -> bool:
    return bool(os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN"))


class ScriptError(RuntimeError):
    """The script could not be produced; the message is safe to show the user."""


def estimate_cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    in_price, out_price = PRICE_PER_MTOK.get(model, DEFAULT_PRICE)
    return round((input_tokens * in_price + output_tokens * out_price) / 1_000_000, 4)


def _build_user_message(chapter: int, verse: int, sanskrit: str, speaker: str,
                        previous: dict | None = None, issues: list | None = None) -> str:
    who = f"Speaker in the dialogue: {speaker}\n" if speaker else ""
    message = (
        f"Today's verse: Bhagavad Gita, chapter {chapter}, verse {verse}.\n"
        f"{who}"
        f"Sanskrit text:\n{sanskrit}\n\n"
    )
    if previous and issues:
        problems = "\n".join(
            f"- Scene {i.get('scene') or '-'}: {i.get('problem', '')} Suggested fix: {i.get('fix', '')}" for i in issues
        )
        message += (
            "A fact-checker reviewed your previous script and found these problems:\n"
            f"{problems}\n\n"
            f"Previous script:\n{json.dumps(previous, ensure_ascii=False)}\n\n"
            "Rewrite the script so every problem is fixed. If a true story cannot be made accurate, "
            "switch to an everyday story."
        )
    else:
        message += "Write the script for today's video."
    return message


def _call_claude(system: str, user_message: str) -> tuple[dict, int, int]:
    """Call Claude and return (parsed_json, input_tokens, output_tokens). Isolated for tests."""
    client = anthropic.Anthropic()
    response = client.beta.messages.create(
        model=Config.CONTENT_STUDIO_MODEL,
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        thinking={"type": "adaptive"},
        output_config={
            "effort": "high",
            "format": {"type": "json_schema", "schema": SCRIPT_SCHEMA},
        },
        system=system,
        messages=[{"role": "user", "content": user_message}],
    )

    if response.stop_reason == "refusal":
        raise ScriptError("Claude declined to write this script. Try regenerating, or skip this verse.")
    if response.stop_reason == "max_tokens":
        raise ScriptError("The script was cut off before it finished. Please regenerate.")

    text = next((b.text for b in response.content if b.type == "text"), None)
    if not text:
        raise ScriptError("Claude returned no script text.")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        raise ScriptError("Claude returned a script that was not valid JSON.")

    usage = response.usage
    return data, int(usage.input_tokens or 0), int(usage.output_tokens or 0)


def normalize_script(data: dict) -> dict:
    """Validate the model output and clean it into the shape the renderer expects."""
    scenes = []
    for s in data.get("scenes") or []:
        narration = (s.get("narration") or "").strip()
        if not narration:
            continue
        scenes.append({
            "narration": narration,
            "on_screen_text": (s.get("on_screen_text") or "").strip(),
            "visual_query": (s.get("visual_query") or "").strip() or "Krishna Arjuna painting",
        })
    if not (MIN_SCENES <= len(scenes) <= MAX_SCENES):
        raise ScriptError(f"The script had {len(scenes)} scenes; expected {MIN_SCENES}–{MAX_SCENES}. Please regenerate.")

    title = (data.get("title") or "").strip()
    if not title:
        raise ScriptError("The script has no title. Please regenerate.")

    hashtags = []
    for h in data.get("hashtags") or []:
        tag = "".join(ch for ch in str(h).strip().lstrip("#") if not ch.isspace())
        if tag and tag.lower() not in {t.lower() for t in hashtags}:
            hashtags.append(tag)

    return {
        "title": title[:100],
        "meaning_hi": (data.get("meaning_hi") or "").strip(),
        "scenes": scenes,
        "description": (data.get("description") or "").strip(),
        "hashtags": hashtags[:8],
        "accuracy_notes": (data.get("accuracy_notes") or "").strip(),
        "story_kind": "true_story" if data.get("story_kind") == "true_story" else "everyday",
        "factual_claims": [str(c).strip() for c in (data.get("factual_claims") or []) if str(c).strip()],
    }


def write_script(chapter: int, verse: int, sanskrit: str, speaker: str = "",
                 previous: dict | None = None, issues: list | None = None) -> dict:
    """
    Produce a normalized script for one verse.
    Returns {"script": dict, "input_tokens": int, "output_tokens": int, "cost_usd": float}.
    Raises ScriptError with a user-safe message on any failure.
    """
    try:
        raw, in_tok, out_tok = _call_claude(
            SYSTEM_PROMPT, _build_user_message(chapter, verse, sanskrit, speaker, previous, issues)
        )
    except ScriptError:
        raise
    except anthropic.AuthenticationError:
        raise ScriptError("Claude API key is missing or invalid. Add ANTHROPIC_API_KEY to backend/.env and restart.")
    except anthropic.PermissionDeniedError:
        raise ScriptError("This API key cannot use the configured Claude model.")
    except anthropic.RateLimitError:
        raise ScriptError("Claude API rate limit reached. Try again in a few minutes.")
    except anthropic.APIStatusError as e:
        raise ScriptError(f"Claude API error ({e.status_code}). Try again later.")
    except anthropic.APIConnectionError:
        raise ScriptError("Could not reach the Claude API. Check the internet connection.")
    except anthropic.AnthropicError:
        # e.g. the client could not find any credentials at construction time
        raise ScriptError("Claude client is not configured. Add ANTHROPIC_API_KEY to backend/.env and restart.")

    script = normalize_script(raw)
    return {
        "script": script,
        "input_tokens": in_tok,
        "output_tokens": out_tok,
        "cost_usd": estimate_cost_usd(Config.CONTENT_STUDIO_MODEL, in_tok, out_tok),
    }
