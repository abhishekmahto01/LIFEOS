"""
Content Studio pipeline: series, video jobs, review, approval and publishing.

Video lifecycle:
  QUEUED -> SCRIPTING -> RENDERING -> READY (waits for the user's review)
  READY -> APPROVED -> PUBLISHING -> PUBLISHED | FAILED
  READY | FAILED -> REJECTED,   READY | FAILED | REJECTED -> QUEUED (regenerate)
Nothing is ever published without the user approving it.
"""

import datetime
import json
import logging
import os
import shutil
import threading
import uuid

from config import Config
from database.db import get_connection
from services.content_studio import gita
from services.content_studio.renderer import RenderError, render_video
from services.content_studio.script_agent import ScriptError, api_key_configured, write_script
from services.content_studio.verifier import verify_script

# One rewrite is attempted when the fact-checker finds problems; after that a human decides.
MAX_REVISIONS = 1
from services.content_studio.visuals import credits_text, pick_images

log = logging.getLogger(__name__)

SERIES_CATALOG = {
    "bhagavad_gita": {"title": "Bhagavad Gita — Shlok by Shlok", "language": "hi"},
}
VIDEO_FIELDS = (
    "id", "series_id", "chapter", "verse", "status", "sanskrit", "speaker", "script", "title",
    "description", "hashtags", "video_filename", "duration_seconds", "image_credits",
    "input_tokens", "output_tokens", "cost_usd", "error_message", "content_id",
    "publish_targets", "publish_result", "verification", "approved_at", "created_at", "updated_at",
)
SERIES_FIELDS = ("id", "slug", "title", "language", "next_chapter", "next_verse", "is_active", "daily_auto",
                 "created_at")
SUPPORTED_TARGETS = {"YOUTUBE", "INSTAGRAM", "FACEBOOK"}

# One render at a time: the Mac has 8 GB RAM and ffmpeg/Chrome are heavy.
_render_lock = threading.Lock()


class StudioError(Exception):
    """A user-facing error with an HTTP status."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


# =============================================================================
# Helpers
# =============================================================================

def _serialize(row: tuple, fields: tuple) -> dict:
    out = {}
    for key, value in zip(fields, row):
        if isinstance(value, (datetime.datetime, datetime.date)):
            value = value.isoformat()
        elif hasattr(value, "is_finite"):  # Decimal
            value = float(value)
        out[key] = value
    return out


def media_dir() -> str:
    path = os.path.realpath(Config.CONTENT_STUDIO_MEDIA_DIR)
    os.makedirs(path, exist_ok=True)
    return path


def video_path(filename: str) -> str:
    if not filename or "/" in filename or "\\" in filename or ".." in filename:
        raise StudioError("Invalid video file.", 404)
    return os.path.join(media_dir(), filename)


def _delete_video_file(filename: str | None) -> None:
    if not filename:
        return
    try:
        os.remove(video_path(filename))
    except (OSError, StudioError):
        pass


def _update_video(video_id: int, **fields) -> None:
    if not fields:
        return
    cols, values = [], []
    for key, value in fields.items():
        if key in ("script", "image_credits", "publish_targets", "publish_result", "verification") and value is not None:
            cols.append(f"{key} = %s::jsonb")
            values.append(json.dumps(value, ensure_ascii=False))
        else:
            cols.append(f"{key} = %s")
            values.append(value)
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            f"UPDATE studio_videos SET {', '.join(cols)}, updated_at = CURRENT_TIMESTAMP WHERE id = %s;",
            (*values, video_id),
        )
        conn.commit()
    finally:
        cur.close()
        conn.close()


# =============================================================================
# Series
# =============================================================================

def list_series(user_id: int) -> list[dict]:
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(f"SELECT {', '.join(SERIES_FIELDS)} FROM studio_series WHERE user_id = %s ORDER BY id;", (user_id,))
        return [_serialize(r, SERIES_FIELDS) for r in cur.fetchall()]
    finally:
        cur.close()
        conn.close()


def start_series(user_id: int, slug: str) -> dict:
    meta = SERIES_CATALOG.get(slug)
    if not meta:
        raise StudioError(f"Unknown series '{slug}'.")
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("""
            INSERT INTO studio_series (user_id, slug, title, language)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (user_id, slug) DO UPDATE SET is_active = TRUE, updated_at = CURRENT_TIMESTAMP
            RETURNING id;
        """, (user_id, slug, meta["title"], meta["language"]))
        series_id = cur.fetchone()[0]
        conn.commit()
    finally:
        cur.close()
        conn.close()
    return get_series(user_id, series_id)


def get_series(user_id: int, series_id: int) -> dict:
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(f"SELECT {', '.join(SERIES_FIELDS)} FROM studio_series WHERE id = %s AND user_id = %s;",
                    (series_id, user_id))
        row = cur.fetchone()
    finally:
        cur.close()
        conn.close()
    if not row:
        raise StudioError("Series not found.", 404)
    return _serialize(row, SERIES_FIELDS)


def update_series(user_id: int, series_id: int, changes: dict) -> dict:
    current = get_series(user_id, series_id)
    fields = {}
    for key in ("is_active", "daily_auto"):
        if key in changes:
            if not isinstance(changes[key], bool):
                raise StudioError(f"{key} must be true or false.")
            fields[key] = changes[key]
    if "next_chapter" in changes or "next_verse" in changes:
        chapter = changes.get("next_chapter", current["next_chapter"])
        verse = changes.get("next_verse", current["next_verse"])
        if not (isinstance(chapter, int) and isinstance(verse, int) and gita.is_valid_verse(chapter, verse)):
            raise StudioError("That chapter/verse does not exist in the Bhagavad Gita.")
        fields["next_chapter"], fields["next_verse"] = chapter, verse
    if not fields:
        return current

    conn = get_connection()
    cur = conn.cursor()
    try:
        sets = ", ".join(f"{k} = %s" for k in fields)
        cur.execute(f"UPDATE studio_series SET {sets}, updated_at = CURRENT_TIMESTAMP WHERE id = %s AND user_id = %s;",
                    (*fields.values(), series_id, user_id))
        conn.commit()
    finally:
        cur.close()
        conn.close()
    return get_series(user_id, series_id)


# =============================================================================
# Budget
# =============================================================================

def monthly_spend_usd(user_id: int) -> float:
    start = datetime.datetime.now(datetime.timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT COALESCE(SUM(cost_usd), 0) FROM studio_videos WHERE user_id = %s AND created_at >= %s;",
                    (user_id, start))
        return float(cur.fetchone()[0])
    finally:
        cur.close()
        conn.close()


# =============================================================================
# Videos
# =============================================================================

def list_videos(user_id: int, limit: int = 30) -> list[dict]:
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(f"""
            SELECT {', '.join(VIDEO_FIELDS)} FROM studio_videos
            WHERE user_id = %s ORDER BY created_at DESC, id DESC LIMIT %s;
        """, (user_id, limit))
        return [_serialize(r, VIDEO_FIELDS) for r in cur.fetchall()]
    finally:
        cur.close()
        conn.close()


def get_video(user_id: int, video_id: int) -> dict:
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(f"SELECT {', '.join(VIDEO_FIELDS)} FROM studio_videos WHERE id = %s AND user_id = %s;",
                    (video_id, user_id))
        row = cur.fetchone()
    finally:
        cur.close()
        conn.close()
    if not row:
        raise StudioError("Video not found.", 404)
    return _serialize(row, VIDEO_FIELDS)


def queue_next_video(user_id: int, series_id: int, run_async: bool = True) -> dict:
    """Reserve the series' next verse as a new video and start generating it."""
    if not api_key_configured():
        raise StudioError("Add ANTHROPIC_API_KEY to backend/.env and restart LifeOS to generate scripts.")
    if monthly_spend_usd(user_id) >= Config.CONTENT_STUDIO_MONTHLY_BUDGET_USD:
        raise StudioError(
            f"This month's Content Studio budget (${Config.CONTENT_STUDIO_MONTHLY_BUDGET_USD:.2f}) is used up. "
            "Raise CONTENT_STUDIO_MONTHLY_BUDGET_USD in backend/.env to continue."
        )

    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("""
            SELECT next_chapter, next_verse, is_active FROM studio_series
            WHERE id = %s AND user_id = %s FOR UPDATE;
        """, (series_id, user_id))
        row = cur.fetchone()
        if not row:
            raise StudioError("Series not found.", 404)
        chapter, verse, is_active = row
        if not is_active:
            raise StudioError("This series is paused. Resume it to generate videos.")

        video_id = None
        for _ in range(gita.TOTAL_VERSES):  # skip verses that already have a video
            cur.execute("""
                INSERT INTO studio_videos (user_id, series_id, chapter, verse, status)
                VALUES (%s, %s, %s, %s, 'QUEUED')
                ON CONFLICT (series_id, chapter, verse) DO NOTHING
                RETURNING id;
            """, (user_id, series_id, chapter, verse))
            inserted = cur.fetchone()
            chapter, verse = gita.next_verse(chapter, verse)
            if inserted:
                video_id = inserted[0]
                break
        if video_id is None:
            raise StudioError("Every verse in this series already has a video.")

        cur.execute("""
            UPDATE studio_series SET next_chapter = %s, next_verse = %s, updated_at = CURRENT_TIMESTAMP
            WHERE id = %s;
        """, (chapter, verse, series_id))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()

    _start_generation(video_id, run_async)
    return get_video(user_id, video_id)


def regenerate_video(user_id: int, video_id: int, run_async: bool = True) -> dict:
    video = get_video(user_id, video_id)
    if video["status"] not in ("READY", "FAILED", "REJECTED"):
        raise StudioError(f"A {video['status'].lower()} video cannot be regenerated.")
    if not api_key_configured():
        raise StudioError("Add ANTHROPIC_API_KEY to backend/.env and restart LifeOS to generate scripts.")
    if monthly_spend_usd(user_id) >= Config.CONTENT_STUDIO_MONTHLY_BUDGET_USD:
        raise StudioError("This month's Content Studio budget is used up.")
    _delete_video_file(video["video_filename"])
    _update_video(video_id, status="QUEUED", error_message=None, video_filename=None, duration_seconds=None)
    _start_generation(video_id, run_async)
    return get_video(user_id, video_id)


def reject_video(user_id: int, video_id: int) -> dict:
    video = get_video(user_id, video_id)
    if video["status"] not in ("READY", "FAILED"):
        raise StudioError(f"A {video['status'].lower()} video cannot be rejected.")
    _delete_video_file(video["video_filename"])  # free disk space
    _update_video(video_id, status="REJECTED", video_filename=None)
    return get_video(user_id, video_id)


def _start_generation(video_id: int, run_async: bool) -> None:
    if run_async:
        threading.Thread(target=generate_video, args=(video_id,), daemon=True, name=f"studio-{video_id}").start()
    else:
        generate_video(video_id)


def generate_video(video_id: int) -> None:
    """Script -> visuals -> render for one QUEUED video. Never raises; failures are stored."""
    with _render_lock:
        conn = get_connection()
        cur = conn.cursor()
        try:
            cur.execute("SELECT user_id, chapter, verse, cost_usd, input_tokens, output_tokens FROM studio_videos "
                        "WHERE id = %s AND status = 'QUEUED';", (video_id,))
            row = cur.fetchone()
        finally:
            cur.close()
            conn.close()
        if not row:
            return
        user_id, chapter, verse, prior_cost, prior_in, prior_out = row
        reference = f"{chapter}.{verse}"

        try:
            _update_video(video_id, status="SCRIPTING", verification=None)
            shloka = gita.fetch_shloka(chapter, verse)
            script, verification, spend = _write_and_verify(chapter, verse, shloka)
            # Regenerations add to the same video's running cost.
            _update_video(
                video_id,
                sanskrit=shloka["sanskrit"], speaker=shloka["speaker"] or None,
                script=script, title=script["title"], verification=verification,
                hashtags=" ".join(f"#{h}" for h in script["hashtags"]),
                input_tokens=int(prior_in or 0) + spend["input_tokens"],
                output_tokens=int(prior_out or 0) + spend["output_tokens"],
                cost_usd=float(prior_cost or 0) + spend["cost_usd"],
                status="RENDERING",
            )

            work = os.path.join(media_dir(), f"images_{video_id}")
            try:
                images = pick_images([s["visual_query"] for s in script["scenes"]], work)
                filename = f"studio_{video_id}_{uuid.uuid4().hex[:8]}.mp4"
                duration = render_video(script, images, reference, shloka["sanskrit"], video_path(filename))
            finally:
                shutil.rmtree(work, ignore_errors=True)

            description = script["description"]
            if script.get("story_kind") == "true_story" and verification.get("sources"):
                cited = "\n".join(f"• {src['title']} — {src['url']}" for src in verification["sources"][:5])
                description = f"{description}\n\nस्रोत:\n{cited}"
            credits = credits_text(images)
            if credits:
                description = f"{description}\n\nचित्र (Public domain, Wikimedia Commons):\n{credits}"
            _update_video(
                video_id, status="READY", video_filename=filename, duration_seconds=round(duration, 2),
                description=description,
                image_credits=[{k: i[k] for k in ("title", "artist", "license", "page_url")} for i in images],
                error_message=None,
            )
        except (ScriptError, RenderError, RuntimeError, ValueError) as e:
            _update_video(video_id, status="FAILED", error_message=str(e)[:500])
        except Exception:  # unexpected: keep the UI informative without leaking internals
            log.exception("Content Studio generation failed for video %s", video_id)
            _update_video(video_id, status="FAILED", error_message="Unexpected error while generating the video.")


def _write_and_verify(chapter: int, verse: int, shloka: dict) -> tuple[dict, dict, dict]:
    """
    Write the script, fact-check it, and rewrite once if the checker finds problems.
    Returns (script, verification, spend) where verification includes the attempt count and
    `needs_review` when problems remain for the human reviewer.
    """
    spend = {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0}

    def add(result: dict) -> None:
        spend["input_tokens"] += result["input_tokens"]
        spend["output_tokens"] += result["output_tokens"]
        spend["cost_usd"] = round(spend["cost_usd"] + result["cost_usd"], 4)

    written = write_script(chapter, verse, shloka["sanskrit"], shloka["speaker"])
    add(written)
    script = written["script"]
    check = verify_script(chapter, verse, shloka["sanskrit"], script)
    add(check)

    attempts = 1
    while check["verdict"] != "pass" and attempts <= MAX_REVISIONS:
        rewritten = write_script(chapter, verse, shloka["sanskrit"], shloka["speaker"],
                                 previous=script, issues=check["issues"] or [
                                     {"scene": 0, "problem": check["summary"], "fix": "Fix the problem described."}])
        add(rewritten)
        script = rewritten["script"]
        check = verify_script(chapter, verse, shloka["sanskrit"], script)
        add(check)
        attempts += 1

    verification = {
        key: check[key] for key in ("verdict", "fidelity_ok", "summary", "issues", "sources", "searches")
    }
    verification["attempts"] = attempts
    verification["needs_review"] = check["verdict"] != "pass"
    return script, verification, spend


def recover_interrupted_jobs() -> int:
    """Videos left mid-generation by a restart are marked FAILED so they can be regenerated."""
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("""
            UPDATE studio_videos SET status = 'FAILED',
                   error_message = 'Interrupted by a LifeOS restart. Click Regenerate.',
                   updated_at = CURRENT_TIMESTAMP
            WHERE status IN ('QUEUED', 'SCRIPTING', 'RENDERING');
        """)
        count = cur.rowcount
        cur.execute("""
            UPDATE studio_videos SET status = 'FAILED',
                   error_message = 'Publishing was interrupted by a LifeOS restart. Check Post History.',
                   updated_at = CURRENT_TIMESTAMP
            WHERE status IN ('APPROVED', 'PUBLISHING');
        """)
        count += cur.rowcount
        conn.commit()
        return count
    finally:
        cur.close()
        conn.close()


# =============================================================================
# Approval & publishing
# =============================================================================

def _validate_targets(targets) -> list[dict]:
    if not isinstance(targets, list) or not targets:
        raise StudioError("Choose at least one account to publish to.")
    clean, seen = [], set()
    for t in targets:
        if not isinstance(t, dict):
            raise StudioError("Each target must be an object.")
        platform = str(t.get("platform") or "").upper().strip()
        account_id = t.get("account_id")
        if platform not in SUPPORTED_TARGETS:
            raise StudioError(f"Unsupported platform '{platform}'.")
        if not isinstance(account_id, int) or isinstance(account_id, bool) or account_id <= 0:
            raise StudioError("Each target needs a valid account_id.")
        if (platform, account_id) in seen:
            continue
        seen.add((platform, account_id))
        clean.append({"platform": platform, "account_id": account_id})
    return clean


def approve_video(user_id: int, video_id: int, targets, title: str | None = None,
                  description: str | None = None, run_async: bool = True,
                  confirm_unverified: bool = False) -> dict:
    """Approve a READY video and publish it to the chosen accounts in the background."""
    from services.upload_service import create_social_content_record, get_safe_temp_path, probe_video_with_ffprobe

    video = get_video(user_id, video_id)
    if video["status"] != "READY":
        raise StudioError("Only a video that is ready for review can be approved.")
    if (video.get("verification") or {}).get("needs_review") and not confirm_unverified:
        raise StudioError("The fact-checker flagged problems in this script. Review them and confirm before publishing.")
    clean_targets = _validate_targets(targets)

    final_title = (title if title is not None else video["title"] or "").strip()
    final_description = (description if description is not None else video["description"] or "").strip()
    if not final_title:
        raise StudioError("A title is required.")
    if len(final_title) > 100:
        raise StudioError("The title can be at most 100 characters (YouTube limit).")

    source = video_path(video["video_filename"])
    if not os.path.exists(source):
        raise StudioError("The rendered video file is missing. Regenerate it.", 410)

    # The publishing pipeline reads videos from temp_uploads; give it its own copy.
    upload_name = f"{uuid.uuid4().hex}.mp4"
    upload_path = get_safe_temp_path(upload_name)
    shutil.copyfile(source, upload_path)
    try:
        probe = probe_video_with_ffprobe(upload_path) or {}
    except ValueError:
        probe = {}  # fall back to what the renderer recorded
    media_meta = {
        "media_filename": upload_name,
        "file_size_bytes": os.path.getsize(upload_path),
        "duration_seconds": probe.get("duration_seconds") or video["duration_seconds"],
        "width": probe.get("width") or 1080,
        "height": probe.get("height") or 1920,
        "aspect_ratio": "9:16",
        "media_type": "VIDEO",
    }

    try:
        record = create_social_content_record(
            user_id=user_id,
            title=final_title,
            common_caption=final_description,
            hashtags=video["hashtags"] or "",
            media_meta=media_meta,
            platforms=None,
            original_timezone=Config.CONTENT_STUDIO_TIMEZONE,
            privacy_status="PUBLIC",
            made_for_kids=False,
            category_id="27",  # YouTube: Education
        )
    except ValueError as e:
        raise StudioError(str(e))

    content_id = record["content_id"]
    _update_video(
        video_id, status="APPROVED", content_id=content_id, title=final_title, description=final_description,
        publish_targets=clean_targets, approved_at=datetime.datetime.now(datetime.timezone.utc),
    )

    if run_async:
        threading.Thread(target=_publish, args=(user_id, video_id, content_id, clean_targets),
                         daemon=True, name=f"studio-publish-{video_id}").start()
    else:
        _publish(user_id, video_id, content_id, clean_targets)
    return get_video(user_id, video_id)


def _publish(user_id: int, video_id: int, content_id: int, targets: list[dict]) -> None:
    from services.social_publish_service import publish_content_to_platforms

    _update_video(video_id, status="PUBLISHING")
    try:
        result = publish_content_to_platforms(user_id=user_id, content_id=content_id, platform_targets=targets)
    except Exception:
        log.exception("Content Studio publish failed for video %s", video_id)
        _update_video(video_id, status="FAILED", error_message="Publishing crashed unexpectedly. Check Post History.")
        return

    results = [
        {k: r.get(k) for k in ("platform", "account_id", "publish_status", "publish_url", "error")}
        for r in result.get("results", [])
    ]
    if result.get("success"):
        _update_video(video_id, status="PUBLISHED", publish_result=results, error_message=None)
    else:
        failed = [f"{r['platform']}: {r.get('error') or 'failed'}" for r in results if r.get("publish_status") != "PUBLISHED"]
        message = "; ".join(failed) or result.get("error") or "Publishing failed."
        _update_video(video_id, status="FAILED", publish_result=results, error_message=message[:500])


# =============================================================================
# Daily scheduler
# =============================================================================

def run_daily_generation() -> list[int]:
    """For each active daily series with nothing generated today, queue its next verse."""
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("""
            SELECT s.id, s.user_id FROM studio_series s
            WHERE s.is_active AND s.daily_auto
              AND NOT EXISTS (
                  SELECT 1 FROM studio_videos v
                  WHERE v.series_id = s.id
                    AND (v.created_at AT TIME ZONE %s)::date = (now() AT TIME ZONE %s)::date
              );
        """, (Config.CONTENT_STUDIO_TIMEZONE, Config.CONTENT_STUDIO_TIMEZONE))
        due = cur.fetchall()
    finally:
        cur.close()
        conn.close()

    queued = []
    for series_id, user_id in due:
        try:
            # Synchronous: the scheduler thread renders one video after another.
            video = queue_next_video(user_id, series_id, run_async=False)
            queued.append(video["id"])
        except StudioError as e:
            log.warning("Daily generation skipped for series %s: %s", series_id, e.message)
    return queued


_scheduler = None


def start_scheduler() -> None:
    """Start the daily job inside this process (call once, from the main process only)."""
    global _scheduler
    if _scheduler or not Config.CONTENT_STUDIO_SCHEDULER_ENABLED:
        return
    from apscheduler.schedulers.background import BackgroundScheduler
    from apscheduler.triggers.cron import CronTrigger

    _scheduler = BackgroundScheduler(timezone=Config.CONTENT_STUDIO_TIMEZONE)
    _scheduler.add_job(
        run_daily_generation,
        CronTrigger(hour=Config.CONTENT_STUDIO_DAILY_HOUR, minute=0, timezone=Config.CONTENT_STUDIO_TIMEZONE),
        id="content_studio_daily",
        misfire_grace_time=6 * 3600,  # Mac was asleep at 6:00? still run when it wakes, same morning
        coalesce=True,
        max_instances=1,
    )
    _scheduler.start()
    log.info("Content Studio scheduler started (daily at %02d:00 %s).",
             Config.CONTENT_STUDIO_DAILY_HOUR, Config.CONTENT_STUDIO_TIMEZONE)
