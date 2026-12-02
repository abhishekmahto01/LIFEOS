"""
Renders a Content Studio script into a 1080x1920 MP4 on macOS.

Per scene:
  1. Hindi voice-over with macOS `say` (voice from Config.CONTENT_STUDIO_VOICE).
  2. A transparent text overlay drawn by headless Chrome, because Pillow on this
     machine cannot shape Devanagari (no libraqm) and ffmpeg has no drawtext.
  3. ffmpeg: slow zoom on the background frame + overlay + voice-over.
Then all scenes are concatenated into one file.
"""

import html
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile

from config import Config
from services.content_studio.visuals import FRAME_H, FRAME_W, compose_background

FPS = 30
SCENE_TAIL_SECONDS = 0.5
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"
SAY = shutil.which("say") or "/usr/bin/say"

OVERLAY_CSS = """
* { margin: 0; padding: 0; box-sizing: border-box; }
html, body { width: 1080px; height: 1920px; background: transparent; overflow: hidden; }
body { font-family: "Kohinoor Devanagari", "Devanagari Sangam MN", "Mukta Mahee", sans-serif; color: #fff; position: relative; }
.top { position: absolute; top: 72px; left: 0; right: 0; display: flex; justify-content: center; }
.chip { background: rgba(0,0,0,0.55); border: 2px solid rgba(255,190,90,0.7); color: #ffd28a;
        padding: 14px 34px; border-radius: 999px; font-size: 40px; font-weight: 600; letter-spacing: 0.5px; }
.band { position: absolute; left: 60px; right: 60px; bottom: 300px; padding: 40px 44px; border-radius: 36px;
        background: rgba(10,6,4,0.72); border: 2px solid rgba(255,255,255,0.12); text-align: center; }
.caption { font-size: 68px; line-height: 1.32; font-weight: 700; color: #fff; text-shadow: 0 4px 18px rgba(0,0,0,0.6); }
.shloka { font-size: 50px; line-height: 1.5; font-weight: 600; color: #ffe2a8; white-space: pre-line; }
.shloka-ref { margin-top: 18px; font-size: 34px; color: rgba(255,255,255,0.75); }
.cta { position: absolute; bottom: 150px; left: 0; right: 0; display: flex; justify-content: center; }
.cta span { background: #ff7a1a; color: #fff; font-size: 40px; font-weight: 700; padding: 16px 40px; border-radius: 999px; }
"""


class RenderError(RuntimeError):
    """Rendering failed; the message is safe to show the user."""


def renderer_available() -> tuple[bool, str]:
    """Whether this machine can render videos, and why not if it can't."""
    if sys.platform != "darwin":
        return False, "Video rendering runs only on macOS (it uses the built-in Hindi voice)."
    for name, path in (("ffmpeg", FFMPEG), ("ffprobe", FFPROBE), ("say", SAY)):
        if not shutil.which(path) and not os.path.exists(path):
            return False, f"{name} is not installed."
    if not os.path.exists(Config.CONTENT_STUDIO_CHROME_PATH):
        return False, "Google Chrome was not found (needed to draw Hindi captions)."
    return True, ""


def _run(cmd: list[str], what: str, timeout: int = 300) -> subprocess.CompletedProcess:
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise RenderError(f"{what} timed out.")
    if result.returncode != 0:
        tail = (result.stderr or result.stdout or "").strip().splitlines()[-3:]
        raise RenderError(f"{what} failed: {' | '.join(tail)[:300]}")
    return result


def media_duration(path: str) -> float:
    out = _run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "json", path], "ffprobe").stdout
    try:
        return float(json.loads(out)["format"]["duration"])
    except (KeyError, ValueError, TypeError):
        raise RenderError("Could not read the audio duration.")


def synthesize_voice(text: str, out_path: str) -> float:
    """Hindi voice-over for one scene. Returns its duration in seconds."""
    _run([SAY, "-v", Config.CONTENT_STUDIO_VOICE, "-r", "165", "-o", out_path, text], "Voice-over (say)", timeout=120)
    return media_duration(out_path)


def overlay_html(scene: dict, index: int, total: int, reference: str, sanskrit: str) -> str:
    esc = html.escape
    parts = [f'<div class="top"><div class="chip">गीता {esc(reference)} · रोज़ एक श्लोक</div></div>']
    if index == 0 and sanskrit:
        parts.append(
            f'<div class="band"><div class="shloka">{esc(sanskrit)}</div>'
            f'<div class="shloka-ref">श्रीमद्भगवद्गीता {esc(reference)}</div></div>'
        )
    elif scene.get("on_screen_text"):
        parts.append(f'<div class="band"><div class="caption">{esc(scene["on_screen_text"])}</div></div>')
    if index == total - 1:
        parts.append('<div class="cta"><span>फ़ॉलो करें · कल अगला श्लोक</span></div>')
    return (
        "<!doctype html><html lang=\"hi\"><head><meta charset=\"utf-8\">"
        f"<style>{OVERLAY_CSS}</style></head><body>{''.join(parts)}</body></html>"
    )


def render_overlay(html_doc: str, out_png: str, work_dir: str) -> None:
    html_path = out_png.replace(".png", ".html")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_doc)
    profile = os.path.join(work_dir, "chrome-profile")
    _run([
        Config.CONTENT_STUDIO_CHROME_PATH,
        "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
        "--default-background-color=00000000", f"--user-data-dir={profile}",
        f"--window-size={FRAME_W},{FRAME_H}", f"--screenshot={out_png}", f"file://{html_path}",
    ], "Caption rendering (Chrome)", timeout=90)
    if not os.path.exists(out_png):
        raise RenderError("Chrome did not produce the caption image.")


def render_scene(bg_jpg: str, overlay_png: str, audio: str, duration: float, out_mp4: str) -> None:
    total = duration + SCENE_TAIL_SECONDS
    frames = math.ceil(total * FPS)
    zoom_step = 0.07 / max(frames, 1)  # slow 7% push-in across the scene
    filters = (
        f"[0:v]scale={FRAME_W * 3 // 2}:{FRAME_H * 3 // 2},"
        f"zoompan=z='min(zoom+{zoom_step:.6f},1.07)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
        f":d={frames}:s={FRAME_W}x{FRAME_H}:fps={FPS}[bg];"
        f"[bg][1:v]overlay=0:0:format=auto,format=yuv420p[v];"
        f"[2:a]apad=pad_dur={SCENE_TAIL_SECONDS},aresample=48000[a]"
    )
    _run([
        FFMPEG, "-y", "-v", "error",
        "-i", bg_jpg, "-loop", "1", "-framerate", str(FPS), "-i", overlay_png, "-i", audio,
        "-filter_complex", filters, "-map", "[v]", "-map", "[a]",
        "-t", f"{total:.3f}", "-r", str(FPS),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k", "-ac", "2",
        out_mp4,
    ], "Scene encoding (ffmpeg)", timeout=600)


def concat_scenes(scene_files: list[str], out_mp4: str, work_dir: str) -> None:
    list_path = os.path.join(work_dir, "scenes.txt")
    with open(list_path, "w", encoding="utf-8") as f:
        for path in scene_files:
            f.write(f"file '{path}'\n")
    _run([FFMPEG, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", list_path,
          "-c", "copy", "-movflags", "+faststart", out_mp4], "Joining scenes (ffmpeg)", timeout=300)


def render_video(script: dict, images: list[dict], reference: str, sanskrit: str, out_mp4: str) -> float:
    """
    Render the full video. `images` is aligned with script["scenes"] (one local image per scene).
    Returns the final duration in seconds. Intermediate files are removed afterwards.
    """
    ok, reason = renderer_available()
    if not ok:
        raise RenderError(reason)

    scenes = script["scenes"]
    work_dir = tempfile.mkdtemp(prefix="studio_render_", dir=Config.CONTENT_STUDIO_MEDIA_DIR)
    try:
        scene_files = []
        for i, scene in enumerate(scenes):
            base = os.path.join(work_dir, f"s{i + 1}")
            audio = f"{base}.aiff"
            duration = synthesize_voice(scene["narration"], audio)
            bg = compose_background(images[i]["path"], f"{base}_bg.jpg")
            overlay = f"{base}_overlay.png"
            render_overlay(overlay_html(scene, i, len(scenes), reference, sanskrit), overlay, work_dir)
            scene_mp4 = f"{base}.mp4"
            render_scene(bg, overlay, audio, duration, scene_mp4)
            scene_files.append(scene_mp4)

        concat_scenes(scene_files, out_mp4, work_dir)
        return media_duration(out_mp4)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
