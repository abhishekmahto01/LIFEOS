import os
import sys
import unittest
from unittest.mock import patch

backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

test_db = os.getenv("TEST_DB_NAME", "lifeos_test")
prod_db = os.getenv("PROD_DB_NAME", "lifeos")
if test_db == prod_db or test_db == "lifeos":
    raise RuntimeError(f"SAFETY CHECK FAILED: Refusing to run tests against primary database '{prod_db}'.")
os.environ["DB_NAME"] = test_db

from app import app
from config import Config
from database.db import get_connection, init_db
from utils.jwt_handler import generate_token
from services.content_studio import gita, pipeline, script_agent, verifier
from services.content_studio.renderer import RenderError
from utils.crypto import encrypt_token

SAMPLE_SCRIPT = {
    "title": "गीता 1.1 — धृतराष्ट्र का प्रश्न",
    "meaning_hi": "धृतराष्ट्र संजय से युद्धभूमि का हाल पूछते हैं।",
    "scenes": [
        {"narration": "दृश्य एक", "on_screen_text": "शुरुआत", "visual_query": "Kurukshetra painting"},
        {"narration": "दृश्य दो", "on_screen_text": "अर्थ", "visual_query": "Krishna Arjuna chariot"},
        {"narration": "दृश्य तीन", "on_screen_text": "आज", "visual_query": "Raja Ravi Varma Krishna"},
        {"narration": "दृश्य चार", "on_screen_text": "सीख", "visual_query": "Indian temple sunrise"},
    ],
    "description": "आज का श्लोक।",
    "hashtags": ["#Gita", "gita", "भगवद्गीता", "Krishna"],
    "accuracy_notes": "",
    "story_kind": "everyday",
    "factual_claims": [],
}

PASS_VERDICT = {"verdict": "pass", "fidelity_ok": True, "summary": "Faithful; no factual claims.",
                "issues": [], "sources": [], "searches": 0, "input_tokens": 2000, "output_tokens": 800,
                "cost_usd": 0.024}


def fake_images(queries, download_dir):
    return [{"path": "/dev/null", "title": f"Painting {i}", "artist": "Raja Ravi Varma",
             "license": "Public domain", "page_url": "https://commons.wikimedia.org/x"} for i, _ in enumerate(queries)]


def fake_render(script, images, reference, sanskrit, out_mp4):
    with open(out_mp4, "wb") as f:
        f.write(b"\x00\x00\x00\x18ftypmp42" + b"0" * 64)
    return 58.4


class TestContentStudio(unittest.TestCase):

    def setUp(self):
        self.app = app.test_client()
        init_db()
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO user_master (user_id, user_name, password, is_active)
            VALUES (1, 'admin', 'x', TRUE), (2, 'user2_test', 'x', TRUE)
            ON CONFLICT (user_id) DO UPDATE SET is_active = TRUE;
        """)
        cur.execute("DELETE FROM studio_videos;")
        cur.execute("DELETE FROM studio_series;")
        cur.execute("DELETE FROM social_publish_attempts;")
        cur.execute("DELETE FROM social_content_platforms;")
        cur.execute("DELETE FROM social_content;")
        cur.execute("DELETE FROM social_accounts;")
        conn.commit()
        cur.close()
        conn.close()

        self.h1 = {"Authorization": f"Bearer {generate_token(user_id=1, username='admin')}"}
        self.h2 = {"Authorization": f"Bearer {generate_token(user_id=2, username='user2_test')}"}
        Config.CONTENT_STUDIO_MONTHLY_BUDGET_USD = 15.0

        self.patchers = [
            patch.object(pipeline, "api_key_configured", return_value=True),
            patch("routes.studio_routes.renderer_available", return_value=(True, "")),
            patch.object(pipeline.gita, "fetch_shloka", return_value={"sanskrit": "धर्मक्षेत्रे कुरुक्षेत्रे", "speaker": "धृतराष्ट्र"}),
            patch.object(pipeline, "write_script", return_value={
                "script": script_agent.normalize_script(SAMPLE_SCRIPT),
                "input_tokens": 3000, "output_tokens": 5000, "cost_usd": 0.112}),
            patch.object(pipeline, "verify_script", return_value=dict(PASS_VERDICT)),
            patch.object(pipeline, "pick_images", side_effect=fake_images),
            patch.object(pipeline, "render_video", side_effect=fake_render),
            # Run generation synchronously inside the request.
            patch.object(pipeline, "_start_generation", side_effect=lambda vid, run_async: pipeline.generate_video(vid)),
        ]
        for p in self.patchers:
            p.start()
        self.created_files = []

    def tearDown(self):
        for p in self.patchers:
            p.stop()
        for v in self._all_videos():
            if v[1]:
                try:
                    os.remove(pipeline.video_path(v[1]))
                except OSError:
                    pass

    def _all_videos(self):
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT id, video_filename FROM studio_videos;")
        rows = cur.fetchall()
        cur.close()
        conn.close()
        return rows

    def _start_gita(self, headers=None):
        res = self.app.post("/api/social-media/studio/series", json={"slug": "bhagavad_gita"}, headers=headers or self.h1)
        self.assertEqual(res.status_code, 201, res.get_json())
        return res.get_json()["series"]

    # ------------------------------------------------------------------ pure logic

    def test_01_gita_verse_navigation(self):
        self.assertEqual(gita.TOTAL_VERSES, 701)  # chapter 13 has 35 verses in the source
        self.assertTrue(gita.is_valid_verse(13, 35))
        self.assertEqual(gita.next_verse(1, 1), (1, 2))
        self.assertEqual(gita.next_verse(1, 47), (2, 1))
        self.assertEqual(gita.next_verse(18, 78), (1, 1))
        self.assertEqual(gita.verse_number(2, 47), 94)
        with self.assertRaises(ValueError):
            gita.next_verse(1, 48)

    def test_02_normalize_script_cleans_and_validates(self):
        s = script_agent.normalize_script(SAMPLE_SCRIPT)
        self.assertEqual(s["hashtags"], ["Gita", "भगवद्गीता", "Krishna"])  # '#' stripped, case-insensitive dedupe
        self.assertEqual(len(s["scenes"]), 4)
        too_short = {**SAMPLE_SCRIPT, "scenes": SAMPLE_SCRIPT["scenes"][:2]}
        with self.assertRaises(script_agent.ScriptError):
            script_agent.normalize_script(too_short)

    def test_03_write_script_reports_cost_and_maps_refusal(self):
        with patch.object(script_agent, "_call_claude", return_value=(SAMPLE_SCRIPT, 3000, 5000)):
            out = script_agent.write_script(1, 1, "धर्मक्षेत्रे", "")
        self.assertEqual(out["cost_usd"], 0.112)  # 3000*$4/M + 5000*$20/M
        with patch.object(script_agent, "_call_claude", side_effect=script_agent.ScriptError("declined")):
            with self.assertRaises(script_agent.ScriptError):
                script_agent.write_script(1, 1, "x", "")

    # ------------------------------------------------------------------ generation

    def test_04_requires_login(self):
        self.assertEqual(self.app.get("/api/social-media/studio/videos").status_code, 401)

    def test_05_generate_produces_ready_video_and_advances_series(self):
        series = self._start_gita()
        res = self.app.post(f"/api/social-media/studio/series/{series['id']}/generate", headers=self.h1)
        self.assertEqual(res.status_code, 202, res.get_json())
        video = self.app.get(f"/api/social-media/studio/videos/{res.get_json()['video']['id']}", headers=self.h1).get_json()["video"]

        self.assertEqual(video["status"], "READY", video.get("error_message"))
        self.assertEqual((video["chapter"], video["verse"]), (1, 1))
        self.assertEqual(video["title"], SAMPLE_SCRIPT["title"])
        self.assertEqual(video["hashtags"], "#Gita #भगवद्गीता #Krishna")
        self.assertIn("Wikimedia Commons", video["description"])
        self.assertAlmostEqual(video["cost_usd"], 0.136)  # script 0.112 + fact-check 0.024
        self.assertEqual(video["verification"]["verdict"], "pass")
        self.assertFalse(video["verification"]["needs_review"])
        self.assertTrue(os.path.exists(pipeline.video_path(video["video_filename"])))

        series = self.app.get("/api/social-media/studio/series", headers=self.h1).get_json()["series"][0]
        self.assertEqual((series["next_chapter"], series["next_verse"]), (1, 2))

        media = self.app.get(f"/api/social-media/studio/videos/{video['id']}/media", headers=self.h1)
        self.assertEqual(media.status_code, 200)
        self.assertEqual(media.mimetype, "video/mp4")
        media.close()

    def test_06_generate_skips_verses_that_already_have_videos(self):
        series = self._start_gita()
        self.app.post(f"/api/social-media/studio/series/{series['id']}/generate", headers=self.h1)
        # Move the pointer back to 1.1, which already has a video.
        self.app.patch(f"/api/social-media/studio/series/{series['id']}",
                       json={"next_chapter": 1, "next_verse": 1}, headers=self.h1)
        res = self.app.post(f"/api/social-media/studio/series/{series['id']}/generate", headers=self.h1)
        self.assertEqual((res.get_json()["video"]["chapter"], res.get_json()["video"]["verse"]), (1, 2))

    def test_07_budget_and_api_key_guards(self):
        series = self._start_gita()
        Config.CONTENT_STUDIO_MONTHLY_BUDGET_USD = 0.0
        res = self.app.post(f"/api/social-media/studio/series/{series['id']}/generate", headers=self.h1)
        self.assertEqual(res.status_code, 400)
        self.assertIn("budget", res.get_json()["error"])

        Config.CONTENT_STUDIO_MONTHLY_BUDGET_USD = 15.0
        with patch.object(pipeline, "api_key_configured", return_value=False):
            res = self.app.post(f"/api/social-media/studio/series/{series['id']}/generate", headers=self.h1)
        self.assertEqual(res.status_code, 400)
        self.assertIn("ANTHROPIC_API_KEY", res.get_json()["error"])

    def test_08_render_failure_is_recorded_then_regenerate_recovers(self):
        series = self._start_gita()
        with patch.object(pipeline, "render_video", side_effect=RenderError("Scene encoding (ffmpeg) failed: boom")):
            vid = self.app.post(f"/api/social-media/studio/series/{series['id']}/generate", headers=self.h1).get_json()["video"]["id"]
        video = pipeline.get_video(1, vid)
        self.assertEqual(video["status"], "FAILED")
        self.assertIn("ffmpeg", video["error_message"])

        res = self.app.post(f"/api/social-media/studio/videos/{vid}/regenerate", headers=self.h1)
        self.assertEqual(res.status_code, 202)
        video = pipeline.get_video(1, vid)
        self.assertEqual(video["status"], "READY")
        self.assertAlmostEqual(video["cost_usd"], 0.272)  # both attempts are counted

    def test_09_other_users_cannot_see_or_act_on_videos(self):
        series = self._start_gita()
        vid = self.app.post(f"/api/social-media/studio/series/{series['id']}/generate", headers=self.h1).get_json()["video"]["id"]
        self.assertEqual(self.app.get(f"/api/social-media/studio/videos/{vid}", headers=self.h2).status_code, 404)
        self.assertEqual(self.app.get(f"/api/social-media/studio/videos/{vid}/media", headers=self.h2).status_code, 404)
        self.assertEqual(self.app.post(f"/api/social-media/studio/videos/{vid}/reject", headers=self.h2).status_code, 404)
        self.assertEqual(self.app.post(f"/api/social-media/studio/series/{series['id']}/generate", headers=self.h2).status_code, 404)

    # ------------------------------------------------------------------ review & publish

    def _ready_video(self):
        series = self._start_gita()
        return self.app.post(f"/api/social-media/studio/series/{series['id']}/generate", headers=self.h1).get_json()["video"]["id"]

    def _insert_account(self, platform="INSTAGRAM"):
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO social_accounts (user_id, platform, platform_account_id, encrypted_access_token, connection_status)
            VALUES (1, %s, %s, %s, 'ACTIVE') RETURNING id;
        """, (platform, f"{platform.lower()}_acc", encrypt_token("t")))
        aid = cur.fetchone()[0]
        conn.commit()
        cur.close()
        conn.close()
        return aid

    def test_10_approve_creates_content_and_publishes(self):
        vid = self._ready_video()
        ig = self._insert_account("INSTAGRAM")
        published = {"success": True, "results": [
            {"platform": "INSTAGRAM", "account_id": ig, "publish_status": "PUBLISHED", "publish_url": "https://instagram.com/reel/x"}]}

        with patch("services.social_publish_service.publish_content_to_platforms", return_value=published) as pub, \
             patch.object(pipeline.threading, "Thread") as thread:
            thread.side_effect = lambda target, args, **kw: type("T", (), {"start": lambda self: target(*args)})()
            res = self.app.post(f"/api/social-media/studio/videos/{vid}/approve",
                                json={"targets": [{"platform": "instagram", "account_id": ig}], "title": "नया शीर्षक"},
                                headers=self.h1)
        self.assertEqual(res.status_code, 202, res.get_json())
        video = pipeline.get_video(1, vid)
        self.assertEqual(video["status"], "PUBLISHED")
        self.assertEqual(video["title"], "नया शीर्षक")
        self.assertEqual(video["publish_result"][0]["publish_url"], "https://instagram.com/reel/x")
        pub.assert_called_once_with(user_id=1, content_id=video["content_id"],
                                    platform_targets=[{"platform": "INSTAGRAM", "account_id": ig}])

        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT title, temp_media_path, category_id, hashtags FROM social_content WHERE id = %s;", (video["content_id"],))
        title, temp_name, category, tags = cur.fetchone()
        cur.close()
        conn.close()
        self.assertEqual((title, category, tags), ("नया शीर्षक", "27", "#Gita #भगवद्गीता #Krishna"))
        temp_path = os.path.join(Config.TEMP_UPLOAD_DIR, temp_name)
        self.assertTrue(os.path.exists(temp_path))
        os.remove(temp_path)

    def test_11_approve_validation_and_failed_publish(self):
        vid = self._ready_video()
        res = self.app.post(f"/api/social-media/studio/videos/{vid}/approve", json={"targets": []}, headers=self.h1)
        self.assertEqual(res.status_code, 400)
        res = self.app.post(f"/api/social-media/studio/videos/{vid}/approve",
                            json={"targets": [{"platform": "TIKTOK", "account_id": 1}]}, headers=self.h1)
        self.assertEqual(res.status_code, 400)

        fb = self._insert_account("FACEBOOK")
        failed = {"success": False, "results": [
            {"platform": "FACEBOOK", "account_id": fb, "publish_status": "FAILED", "error": "pages_manage_posts missing"}]}
        with patch("services.social_publish_service.publish_content_to_platforms", return_value=failed), \
             patch.object(pipeline.threading, "Thread") as thread:
            thread.side_effect = lambda target, args, **kw: type("T", (), {"start": lambda self: target(*args)})()
            self.app.post(f"/api/social-media/studio/videos/{vid}/approve",
                          json={"targets": [{"platform": "FACEBOOK", "account_id": fb}]}, headers=self.h1)
        video = pipeline.get_video(1, vid)
        self.assertEqual(video["status"], "FAILED")
        self.assertIn("pages_manage_posts", video["error_message"])

        # A video that is no longer READY cannot be approved again.
        res = self.app.post(f"/api/social-media/studio/videos/{vid}/approve",
                            json={"targets": [{"platform": "FACEBOOK", "account_id": fb}]}, headers=self.h1)
        self.assertEqual(res.status_code, 400)
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT temp_media_path FROM social_content WHERE id = %s;", (video["content_id"],))
        os.remove(os.path.join(Config.TEMP_UPLOAD_DIR, cur.fetchone()[0]))
        cur.close()
        conn.close()

    def test_12_reject_deletes_the_file(self):
        vid = self._ready_video()
        path = pipeline.video_path(pipeline.get_video(1, vid)["video_filename"])
        res = self.app.post(f"/api/social-media/studio/videos/{vid}/reject", headers=self.h1)
        self.assertEqual(res.get_json()["video"]["status"], "REJECTED")
        self.assertFalse(os.path.exists(path))

    # ------------------------------------------------------------------ scheduler & recovery

    def test_13_daily_generation_runs_once_per_day(self):
        series = self._start_gita()
        first = pipeline.run_daily_generation()
        self.assertEqual(len(first), 1)
        self.assertEqual(pipeline.run_daily_generation(), [])  # already generated today

        self.app.patch(f"/api/social-media/studio/series/{series['id']}", json={"daily_auto": False}, headers=self.h1)
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("DELETE FROM studio_videos;")
        conn.commit()
        cur.close()
        conn.close()
        self.assertEqual(pipeline.run_daily_generation(), [])  # paused series is skipped

    def test_14_recover_interrupted_jobs(self):
        series = self._start_gita()
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("INSERT INTO studio_videos (user_id, series_id, chapter, verse, status) VALUES (1, %s, 5, 5, 'RENDERING');",
                    (series["id"],))
        conn.commit()
        cur.close()
        conn.close()
        self.assertEqual(pipeline.recover_interrupted_jobs(), 1)
        video = pipeline.list_videos(1)[0]
        self.assertEqual(video["status"], "FAILED")
        self.assertIn("Regenerate", video["error_message"])

    def test_15_series_update_validation(self):
        series = self._start_gita()
        res = self.app.patch(f"/api/social-media/studio/series/{series['id']}",
                             json={"next_chapter": 1, "next_verse": 99}, headers=self.h1)
        self.assertEqual(res.status_code, 400)
        res = self.app.patch(f"/api/social-media/studio/series/{series['id']}",
                             json={"next_chapter": 2, "next_verse": 47, "is_active": False}, headers=self.h1)
        s = res.get_json()["series"]
        self.assertEqual((s["next_chapter"], s["next_verse"], s["is_active"]), (2, 47, False))
        res = self.app.post(f"/api/social-media/studio/series/{series['id']}/generate", headers=self.h1)
        self.assertEqual(res.status_code, 400)
        self.assertIn("paused", res.get_json()["error"])


    # ------------------------------------------------------------------ fact-checking

    def test_16_revise_verdict_triggers_one_rewrite_with_issues(self):
        issue = {"scene": 2, "problem": "Meaning stretched", "fix": "Say the plain meaning"}
        verdicts = [
            {**PASS_VERDICT, "verdict": "revise", "fidelity_ok": False, "issues": [issue]},
            dict(PASS_VERDICT),
        ]
        with patch.object(pipeline, "verify_script", side_effect=verdicts) as check, \
             patch.object(pipeline, "write_script", wraps=pipeline.write_script) as write:
            vid = self._ready_video()
        video = pipeline.get_video(1, vid)
        self.assertEqual(video["status"], "READY")
        self.assertEqual(check.call_count, 2)
        self.assertEqual(write.call_count, 2)
        self.assertEqual(write.call_args.kwargs["issues"], [issue])
        self.assertIsNotNone(write.call_args.kwargs["previous"])
        self.assertEqual(video["verification"]["attempts"], 2)
        self.assertFalse(video["verification"]["needs_review"])
        self.assertAlmostEqual(video["cost_usd"], 0.272)

    def test_17_unresolved_problems_need_explicit_confirmation(self):
        bad = {**PASS_VERDICT, "verdict": "fail", "fidelity_ok": True, "summary": "Quote is unverifiable",
               "issues": [{"scene": 3, "problem": "Quote not found in any source", "fix": "Remove it"}]}
        with patch.object(pipeline, "verify_script", return_value=bad):
            vid = self._ready_video()
        video = pipeline.get_video(1, vid)
        self.assertEqual(video["status"], "READY")
        self.assertTrue(video["verification"]["needs_review"])

        ig = self._insert_account("INSTAGRAM")
        body = {"targets": [{"platform": "INSTAGRAM", "account_id": ig}]}
        res = self.app.post(f"/api/social-media/studio/videos/{vid}/approve", json=body, headers=self.h1)
        self.assertEqual(res.status_code, 400)
        self.assertIn("fact-checker", res.get_json()["error"])

        ok = {"success": True, "results": [{"platform": "INSTAGRAM", "account_id": ig, "publish_status": "PUBLISHED"}]}
        with patch("services.social_publish_service.publish_content_to_platforms", return_value=ok), \
             patch.object(pipeline.threading, "Thread") as thread:
            thread.side_effect = lambda target, args, **kw: type("T", (), {"start": lambda self: target(*args)})()
            res = self.app.post(f"/api/social-media/studio/videos/{vid}/approve",
                                json={**body, "confirm_unverified": True}, headers=self.h1)
        self.assertEqual(res.status_code, 202, res.get_json())
        content_id = pipeline.get_video(1, vid)["content_id"]
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT temp_media_path FROM social_content WHERE id = %s;", (content_id,))
        os.remove(os.path.join(Config.TEMP_UPLOAD_DIR, cur.fetchone()[0]))
        cur.close()
        conn.close()

    def test_18_true_story_sources_are_cited_in_description(self):
        true_story = script_agent.normalize_script({**SAMPLE_SCRIPT, "story_kind": "true_story",
                                                    "factual_claims": ["X won Y in 2011."]})
        sourced = {**PASS_VERDICT, "sources": [{"title": "Reliable source", "url": "https://example.org/a", "supports": "X won Y"}]}
        with patch.object(pipeline, "write_script", return_value={"script": true_story, "input_tokens": 1,
                                                                   "output_tokens": 1, "cost_usd": 0.0}), \
             patch.object(pipeline, "verify_script", return_value=sourced):
            vid = self._ready_video()
        description = pipeline.get_video(1, vid)["description"]
        self.assertIn("स्रोत", description)
        self.assertIn("https://example.org/a", description)


class FakeBlock:
    def __init__(self, **kw):
        self.__dict__.update(kw)


class FakeResponse:
    def __init__(self, content, stop_reason, searches=0):
        self.content = content
        self.stop_reason = stop_reason
        self.usage = FakeBlock(input_tokens=1000, output_tokens=500,
                               server_tool_use=FakeBlock(web_search_requests=searches))


class TestVerifier(unittest.TestCase):

    def test_pause_turn_is_resumed_and_verdict_parsed(self):
        verdict_input = {"verdict": "pass", "fidelity_ok": True, "summary": "ok", "issues": [],
                         "sources": [{"title": "S", "url": "https://s.org", "supports": "claim"}]}
        responses = [
            FakeResponse([FakeBlock(type="server_tool_use", name="web_search")], "pause_turn", searches=2),
            FakeResponse([FakeBlock(type="tool_use", name="submit_verdict", input=verdict_input)], "tool_use", searches=1),
        ]
        sent = []

        def fake_create(client, messages):
            sent.append(list(messages))
            return responses.pop(0)

        with patch.object(verifier, "_create", side_effect=fake_create), \
             patch.object(verifier.anthropic, "Anthropic"):
            out = verifier.verify_script(1, 1, "धर्मक्षेत्रे", SAMPLE_SCRIPT)

        self.assertEqual(out["verdict"], "pass")
        self.assertEqual(out["searches"], 3)
        self.assertEqual(out["sources"][0]["url"], "https://s.org")
        # 2000 in * $4/M + 1000 out * $20/M + 3 searches * $0.01
        self.assertAlmostEqual(out["cost_usd"], 0.058)
        # The resume request replays the user message and the paused assistant turn, nothing else.
        self.assertEqual(len(sent[1]), 2)
        self.assertEqual(sent[1][1]["role"], "assistant")

    def test_contradictory_pass_is_downgraded_and_no_verdict_errors(self):
        contradictory = {"verdict": "pass", "fidelity_ok": False, "summary": "", "issues": [], "sources": []}
        with patch.object(verifier, "_run_checker", return_value=(contradictory, 10, 10, 0)):
            self.assertEqual(verifier.verify_script(1, 1, "x", SAMPLE_SCRIPT)["verdict"], "revise")

        with patch.object(verifier, "_create", return_value=FakeResponse([FakeBlock(type="text", text="hm")], "end_turn")), \
             patch.object(verifier.anthropic, "Anthropic"):
            with self.assertRaises(script_agent.ScriptError):
                verifier.verify_script(1, 1, "x", SAMPLE_SCRIPT)


if __name__ == "__main__":
    unittest.main()
