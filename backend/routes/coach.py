from flask import Blueprint, request, jsonify
from backend.database.models import db, CoachRecommendation, DistractionEvent, UserFeedback
from backend.utils.auth import login_required
from backend.services.focus_engine import FocusEngine

coach_bp = Blueprint("coach", __name__, url_prefix="/api/coach")

@coach_bp.route("/respond", methods=["POST"])
@login_required
def respond_to_coach(current_user):
    data = request.get_json() or {}
    reason = data.get("reason", "I got distracted")
    event_id = data.get("event_id")
    session_id = data.get("session_id")

    # Update event if provided
    if event_id:
        ev = DistractionEvent.query.get(event_id)
        if ev:
            ev.user_acknowledged = True
            ev.user_reason = reason
            db.session.commit()

    guidance = FocusEngine.get_coach_recovery_guidance(reason, session_id)
    return jsonify({
        "success": True,
        "guidance": guidance
    })


@coach_bp.route("/recommendations", methods=["GET"])
@login_required
def get_recommendations(current_user):
    # Trigger analysis to discover fresh patterns
    recs = FocusEngine.analyze_patterns_and_recommend(current_user.id)
    return jsonify({
        "success": True,
        "recommendations": [r.to_dict() for r in recs]
    })


@coach_bp.route("/recommendations/<int:rec_id>/dismiss", methods=["POST"])
@login_required
def dismiss_recommendation(current_user, rec_id):
    rec = CoachRecommendation.query.filter_by(id=rec_id, user_id=current_user.id).first()
    if not rec:
        return jsonify({"success": False, "error": "Recommendation not found."}), 404
        
    rec.is_dismissed = True
    db.session.commit()
    return jsonify({"success": True, "message": "Recommendation dismissed."})


@coach_bp.route("/recommendations/<int:rec_id>/accept", methods=["POST"])
@login_required
def accept_recommendation(current_user, rec_id):
    rec = CoachRecommendation.query.filter_by(id=rec_id, user_id=current_user.id).first()
    if not rec:
        return jsonify({"success": False, "error": "Recommendation not found."}), 404
        
    rec.user_accepted = True
    rec.is_dismissed = True
    
    # Apply settings change if applicable
    st = current_user.settings
    if st and rec.recommendation_type == "session_length":
        st.default_session_duration = 25
    db.session.commit()
    
    return jsonify({"success": True, "message": "Recommendation accepted and preferences adapted."})
