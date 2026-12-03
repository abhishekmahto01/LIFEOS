"""
LifeOS — Content Studio routes (AI short videos, reviewed before publishing).
All routes require the social_media module and only touch the caller's own data.
"""

import os

from flask import Blueprint, jsonify, request, send_file

from config import Config
from utils.helpers import module_required
from services.content_studio import pipeline
from services.content_studio.renderer import renderer_available
from services.content_studio.script_agent import api_key_configured

studio_blueprint = Blueprint("studio", __name__, url_prefix="/api/social-media/studio")


def _error(e: pipeline.StudioError):
    return jsonify({"success": False, "error": e.message}), e.status_code


@studio_blueprint.route("/status", methods=["GET"])
@module_required("social_media")
def studio_status(current_user):
    can_render, render_reason = renderer_available()
    return jsonify({
        "success": True,
        "api_key_configured": api_key_configured(),
        "can_render": can_render,
        "render_issue": render_reason,
        "model": Config.CONTENT_STUDIO_MODEL,
        "monthly_spend_usd": round(pipeline.monthly_spend_usd(current_user["user_id"]), 4),
        "monthly_budget_usd": Config.CONTENT_STUDIO_MONTHLY_BUDGET_USD,
        "daily_hour": Config.CONTENT_STUDIO_DAILY_HOUR,
        "timezone": Config.CONTENT_STUDIO_TIMEZONE,
        "series_catalog": [{"slug": k, **v} for k, v in pipeline.SERIES_CATALOG.items()],
    }), 200


@studio_blueprint.route("/series", methods=["GET"])
@module_required("social_media")
def list_series(current_user):
    return jsonify({"success": True, "series": pipeline.list_series(current_user["user_id"])}), 200


@studio_blueprint.route("/series", methods=["POST"])
@module_required("social_media")
def start_series(current_user):
    data = request.get_json(silent=True) or {}
    try:
        series = pipeline.start_series(current_user["user_id"], str(data.get("slug") or ""))
    except pipeline.StudioError as e:
        return _error(e)
    return jsonify({"success": True, "series": series}), 201


@studio_blueprint.route("/series/<int:series_id>", methods=["PATCH"])
@module_required("social_media")
def update_series(current_user, series_id):
    data = request.get_json(silent=True) or {}
    try:
        series = pipeline.update_series(current_user["user_id"], series_id, data)
    except pipeline.StudioError as e:
        return _error(e)
    return jsonify({"success": True, "series": series}), 200


@studio_blueprint.route("/series/<int:series_id>/generate", methods=["POST"])
@module_required("social_media")
def generate_next(current_user, series_id):
    can_render, reason = renderer_available()
    if not can_render:
        return jsonify({"success": False, "error": reason}), 400
    try:
        video = pipeline.queue_next_video(current_user["user_id"], series_id)
    except pipeline.StudioError as e:
        return _error(e)
    return jsonify({"success": True, "video": video}), 202


@studio_blueprint.route("/videos", methods=["GET"])
@module_required("social_media")
def list_videos(current_user):
    try:
        limit = max(1, min(int(request.args.get("limit", 30)), 100))
    except ValueError:
        limit = 30
    return jsonify({"success": True, "videos": pipeline.list_videos(current_user["user_id"], limit)}), 200


@studio_blueprint.route("/videos/<int:video_id>", methods=["GET"])
@module_required("social_media")
def get_video(current_user, video_id):
    try:
        video = pipeline.get_video(current_user["user_id"], video_id)
    except pipeline.StudioError as e:
        return _error(e)
    return jsonify({"success": True, "video": video}), 200


@studio_blueprint.route("/videos/<int:video_id>/media", methods=["GET"])
@module_required("social_media")
def video_media(current_user, video_id):
    try:
        video = pipeline.get_video(current_user["user_id"], video_id)
        path = pipeline.video_path(video["video_filename"])
    except pipeline.StudioError as e:
        return _error(e)
    if not os.path.exists(path):
        return jsonify({"success": False, "error": "Video file not found."}), 404
    return send_file(path, mimetype="video/mp4", conditional=True)


@studio_blueprint.route("/videos/<int:video_id>/regenerate", methods=["POST"])
@module_required("social_media")
def regenerate(current_user, video_id):
    can_render, reason = renderer_available()
    if not can_render:
        return jsonify({"success": False, "error": reason}), 400
    try:
        video = pipeline.regenerate_video(current_user["user_id"], video_id)
    except pipeline.StudioError as e:
        return _error(e)
    return jsonify({"success": True, "video": video}), 202


@studio_blueprint.route("/videos/<int:video_id>/reject", methods=["POST"])
@module_required("social_media")
def reject(current_user, video_id):
    try:
        video = pipeline.reject_video(current_user["user_id"], video_id)
    except pipeline.StudioError as e:
        return _error(e)
    return jsonify({"success": True, "video": video}), 200


@studio_blueprint.route("/videos/<int:video_id>/approve", methods=["POST"])
@module_required("social_media")
def approve(current_user, video_id):
    data = request.get_json(silent=True) or {}
    title = data.get("title")
    description = data.get("description")
    if title is not None and not isinstance(title, str):
        return jsonify({"success": False, "error": "title must be text."}), 400
    if description is not None and not isinstance(description, str):
        return jsonify({"success": False, "error": "description must be text."}), 400
    try:
        video = pipeline.approve_video(
            current_user["user_id"], video_id, data.get("targets"), title, description,
            confirm_unverified=data.get("confirm_unverified") is True,
        )
    except pipeline.StudioError as e:
        return _error(e)
    return jsonify({"success": True, "video": video}), 202
