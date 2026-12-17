from flask import Blueprint, request, jsonify
from backend.database.models import db, StudySession, UserSettings
from backend.utils.auth import login_required

focus_bp = Blueprint("focus", __name__, url_prefix="/api/focus")

@focus_bp.route("/adaptive", methods=["GET"])
@login_required
def get_adaptive_settings(current_user):
    # Calculate recommended focus session and break duration
    past_sessions = StudySession.query.filter_by(
        user_id=current_user.id,
        status="completed"
    ).order_by(StudySession.started_at.desc()).limit(10).all()

    st = current_user.settings
    default_focus = st.default_session_duration if st else 25
    default_break = st.default_break_duration if st else 5

    if len(past_sessions) >= 3:
        avg_minutes = sum(s.actual_duration_seconds for s in past_sessions) / len(past_sessions) / 60
        # If user regularly completes ~45 mins, recommend 45; if ~20, recommend 25
        if avg_minutes >= 40:
            recommended_focus = 45
            recommended_break = 10
        elif avg_minutes >= 25:
            recommended_focus = 30
            recommended_break = 5
        else:
            recommended_focus = 20
            recommended_break = 5
    else:
        recommended_focus = default_focus
        recommended_break = default_break

    return jsonify({
        "success": True,
        "recommended_focus_duration": recommended_focus,
        "recommended_break_duration": recommended_break,
        "user_default_focus": default_focus,
        "user_default_break": default_break
    })


@focus_bp.route("/deep-mode", methods=["POST"])
@login_required
def configure_deep_mode(current_user):
    data = request.get_json() or {}
    st = current_user.settings
    if not st:
        st = UserSettings(user_id=current_user.id)
        db.session.add(st)
        
    if "restricted_apps" in data:
        st.deep_focus_restricted_apps = data["restricted_apps"]
    if "restricted_urls" in data:
        st.deep_focus_restricted_urls = data["restricted_urls"]
        
    db.session.commit()
    return jsonify({
        "success": True,
        "message": "Deep Focus Mode configurations saved.",
        "restricted_apps": st.deep_focus_restricted_apps,
        "restricted_urls": st.deep_focus_restricted_urls
    })


@focus_bp.route("/smart-break", methods=["GET"])
def get_smart_break_activities():
    activities = [
        {
            "id": "20-20-20",
            "title": "20-20-20 Eye Rest",
            "description": "Look at an object at least 20 feet away for 20 seconds to alleviate ocular strain.",
            "duration_seconds": 30,
            "category": "ocular"
        },
        {
            "id": "hydration",
            "title": "Hydration Refresh",
            "description": "Drink a full glass of cool water to maintain cognitive clarity and alertness.",
            "duration_seconds": 60,
            "category": "physical"
        },
        {
            "id": "shoulder_stretch",
            "title": "Desk Shoulder & Neck Roll",
            "description": "Gently roll your shoulders backward 10 times, followed by slow neck tilts.",
            "duration_seconds": 90,
            "category": "physical"
        },
        {
            "id": "diaphragmatic_breathing",
            "title": "Box Breathing Reset",
            "description": "Inhale 4 seconds, hold 4 seconds, exhale 4 seconds, hold 4 seconds.",
            "duration_seconds": 120,
            "category": "mental"
        }
    ]
    return jsonify({"success": True, "activities": activities})
