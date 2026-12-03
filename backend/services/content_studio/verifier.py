"""
Verification agent: an independent Claude pass that checks a script before it is rendered.

It checks two things:
  1. Fidelity — does the script's explanation match what the Sanskrit verse says, in context?
  2. Facts — is every real-world claim in the story true? It uses web search to confirm
     claims and cites the sources it relied on.

It answers by calling the strict `submit_verdict` tool, so the verdict always has a fixed shape.
"""

import json

import anthropic

from config import Config
from services.content_studio.script_agent import ScriptError, estimate_cost_usd

# Web search is billed per search on top of tokens (approximate, for budget tracking).
WEB_SEARCH_COST_USD = 0.01
MAX_CONTINUATIONS = 4
MAX_SEARCHES = 6

SYSTEM_PROMPT = """You are the fact-checker for "Gita Shlok by Shlok", a daily Hindi short-video series in which each video tells a real-life story and explains one Bhagavad Gita verse. A writer has drafted today's script. Your job is to protect the channel's credibility before anything is published.

Check two things.

1. Fidelity to the verse. Read the Sanskrit and decide whether the script's explanation matches what the verse says and its place in the dialogue (who speaks to whom, about what). Flag meanings that are wrong, stretched to fit the story, or presented as the only interpretation where respected traditions genuinely differ. A simple, plain-language explanation is fine; a different meaning is not.

2. Real-world facts. For a "true_story", and for any factual claim in any script, confirm each claim — names, events, dates, places, numbers and quotes — with web search, preferring reliable sources (reputable news organisations, official or institutional sites, encyclopaedias, published interviews). A quote counts as verified only if a reliable source records those words being said. Also flag an "everyday" story that reads as if it were a true event, or that makes a factual claim of its own.

Do not judge style or Hindi wording unless it changes the meaning.

When you are done, call submit_verdict exactly once:
- verdict "pass": the meaning is faithful and every factual claim is confirmed (or there are none).
- verdict "revise": fixable problems; give each one with the scene number and a concrete fix.
- verdict "fail": the story is built on something false or unverifiable and should be replaced with an everyday story; say why.
List the sources you actually relied on, with the claim each supports."""

VERDICT_TOOL = {
    "name": "submit_verdict",
    "description": "Submit the final verification result for the script. Call exactly once, after checking.",
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {
            "verdict": {"type": "string", "enum": ["pass", "revise", "fail"]},
            "fidelity_ok": {"type": "boolean"},
            "summary": {"type": "string", "description": "One or two sentences for the human reviewer."},
            "issues": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "scene": {"type": "integer", "description": "1-based scene number, or 0 for the whole script."},
                        "problem": {"type": "string"},
                        "fix": {"type": "string"},
                    },
                    "required": ["scene", "problem", "fix"],
                    "additionalProperties": False,
                },
            },
            "sources": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "url": {"type": "string"},
                        "supports": {"type": "string", "description": "Which claim this source confirms."},
                    },
                    "required": ["title", "url", "supports"],
                    "additionalProperties": False,
                },
            },
        },
        "required": ["verdict", "fidelity_ok", "summary", "issues", "sources"],
        "additionalProperties": False,
    },
}


def _script_for_review(script: dict) -> dict:
    keys = ("title", "meaning_hi", "story_kind", "factual_claims", "scenes")
    return {k: script.get(k) for k in keys}


def _create(client, messages):
    return client.beta.messages.create(
        model=Config.CONTENT_STUDIO_MODEL,
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        thinking={"type": "adaptive"},
        output_config={"effort": "high"},
        system=SYSTEM_PROMPT,
        tools=[
            {"type": "web_search_20260209", "name": "web_search", "max_uses": MAX_SEARCHES},
            VERDICT_TOOL,
        ],
        messages=messages,
    )


def _searches_used(usage) -> int:
    server = getattr(usage, "server_tool_use", None)
    return int(getattr(server, "web_search_requests", 0) or 0) if server else 0


def _run_checker(user_message: str) -> tuple[dict, int, int, int]:
    """Run the checker until it submits a verdict. Isolated for tests."""
    client = anthropic.Anthropic()
    messages = [{"role": "user", "content": user_message}]
    in_tok = out_tok = searches = 0

    for _ in range(MAX_CONTINUATIONS + 1):
        response = _create(client, messages)
        in_tok += int(response.usage.input_tokens or 0)
        out_tok += int(response.usage.output_tokens or 0)
        searches += _searches_used(response.usage)

        if response.stop_reason == "refusal":
            raise ScriptError("The fact-checker declined to review this script. Regenerate it.")

        verdict_block = next(
            (b for b in response.content if b.type == "tool_use" and b.name == "submit_verdict"), None
        )
        if verdict_block is not None:
            data = verdict_block.input if isinstance(verdict_block.input, dict) else json.loads(verdict_block.input)
            return data, in_tok, out_tok, searches

        if response.stop_reason == "pause_turn":
            # Server-side search loop paused: resend so the server resumes where it left off.
            messages = [messages[0], {"role": "assistant", "content": response.content}]
            continue
        break

    raise ScriptError("The fact-checker finished without a verdict. Regenerate to try again.")


def verify_script(chapter: int, verse: int, sanskrit: str, script: dict) -> dict:
    """
    Check a script. Returns
    {"verdict", "fidelity_ok", "summary", "issues", "sources",
     "searches", "input_tokens", "output_tokens", "cost_usd"}.
    Raises ScriptError with a user-safe message when the check itself cannot run.
    """
    user_message = (
        f"Verse: Bhagavad Gita {chapter}.{verse}\n"
        f"Sanskrit:\n{sanskrit}\n\n"
        f"Script to check (JSON):\n{json.dumps(_script_for_review(script), ensure_ascii=False, indent=1)}"
    )
    try:
        data, in_tok, out_tok, searches = _run_checker(user_message)
    except ScriptError:
        raise
    except anthropic.AuthenticationError:
        raise ScriptError("Claude API key is missing or invalid. Add ANTHROPIC_API_KEY to backend/.env and restart.")
    except anthropic.RateLimitError:
        raise ScriptError("Claude API rate limit reached during fact-checking. Try again in a few minutes.")
    except anthropic.APIStatusError as e:
        raise ScriptError(f"Claude API error during fact-checking ({e.status_code}). Try again later.")
    except anthropic.APIConnectionError:
        raise ScriptError("Could not reach the Claude API for fact-checking. Check the internet connection.")
    except anthropic.AnthropicError:
        raise ScriptError("Claude client is not configured. Add ANTHROPIC_API_KEY to backend/.env and restart.")

    verdict = data.get("verdict") if data.get("verdict") in ("pass", "revise", "fail") else "revise"
    issues = [
        {"scene": int(i.get("scene") or 0), "problem": str(i.get("problem", "")).strip(), "fix": str(i.get("fix", "")).strip()}
        for i in (data.get("issues") or []) if str(i.get("problem", "")).strip()
    ]
    sources = [
        {"title": str(s.get("title", "")).strip(), "url": str(s.get("url", "")).strip(), "supports": str(s.get("supports", "")).strip()}
        for s in (data.get("sources") or []) if str(s.get("url", "")).startswith("http")
    ]
    if verdict == "pass" and (issues or data.get("fidelity_ok") is False):
        verdict = "revise"  # never let a contradictory verdict through as a pass

    cost = estimate_cost_usd(Config.CONTENT_STUDIO_MODEL, in_tok, out_tok) + searches * WEB_SEARCH_COST_USD
    return {
        "verdict": verdict,
        "fidelity_ok": bool(data.get("fidelity_ok")),
        "summary": str(data.get("summary", "")).strip(),
        "issues": issues,
        "sources": sources,
        "searches": searches,
        "input_tokens": in_tok,
        "output_tokens": out_tok,
        "cost_usd": round(cost, 4),
    }
