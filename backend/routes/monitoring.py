import json
import datetime
from flask import Blueprint, request, jsonify
from backend.database.models import db, StudySession, FocusMetric, DistractionEvent, ApplicationCategory, ApplicationRule
from backend.utils.auth import login_required
from backend.services.vision_service import vision_service

monitoring_bp = Blueprint("monitoring", __name__, url_prefix="/api/monitoring")

@monitoring_bp.route("/status", methods=["GET"])
@login_required
def get_monitoring_status(current_user):
    st = current_user.settings
    return jsonify({
        "success": True,
        "webcam_enabled": st.webcam_enabled if st else True,
        "active_window_monitoring": st.active_window_monitoring if st else True,
        "sensitivity": st.detection_sensitivity if st else "medium",
        "has_cnn_model": vision_service.eye_classifier.has_model,
        "has_head_pose_model": vision_service.head_pose_estimator.has_model,
        "has_gaze_model": vision_service.gaze_estimator.has_model,
        "has_emotion_model": vision_service.emotion_classifier.has_model,
        "emotion_classes": vision_service.emotion_classifier.classes,
        "has_yolo_model": vision_service.yolo_detector.model is not None,
        "has_audio_model": vision_service.audio_classifier.has_models,
        "hardware_device": str(vision_service.eye_classifier.device),
        "categories_count": ApplicationCategory.query.count()
    })


@monitoring_bp.route("/frame", methods=["POST"])
@login_required
def process_frame(current_user):
    data = request.get_json() or {}
    base64_frame = data.get("frame")
    session_id = data.get("session_id")
    is_deep_focus = bool(data.get("is_deep_focus", False))
    
    # Fetch all rules for current user + global default rules
    rules = ApplicationRule.query.filter(
        (ApplicationRule.user_id == current_user.id) | (ApplicationRule.user_id == None)
    ).all()
    rules_data = [r.to_dict() for r in rules]

    # Process through vision and desktop pipeline
    result = vision_service.process_monitoring_frame(
        user_id=current_user.id,
        base64_frame=base64_frame,
        active_session_id=session_id,
        rules=rules_data,
        is_deep_focus=is_deep_focus
    )

    evaluation = result["evaluation"]
    visual = result["visual"]
    desktop = result["desktop"]

    # If associated with an active study session, persist metrics & distraction alerts
    if session_id:
        sess = StudySession.query.filter_by(id=session_id, user_id=current_user.id).first()
        if sess and sess.status == "active":
            signals = evaluation.get("supporting_signals", {})
            metric = FocusMetric(
                session_id=sess.id,
                recorded_at=datetime.datetime.utcnow(),
                window_duration_seconds=30,
                face_detected_ratio=signals.get("face_ratio", 1.0),
                gaze_forward_ratio=round(1.0 - signals.get("looking_away_ratio", 0.0), 2),
                eyes_open_ratio=round(1.0 - signals.get("eyes_closed_ratio", 0.0), 2),
                dominant_emotion=visual.get("emotion", {}).get("dominant_emotion", "neutral"),
                emotion_confidence=visual.get("emotion", {}).get("confidence", 0.0),
                phone_detected=visual.get("phone_detected", False),
                multiple_people_detected=visual.get("multiple_persons", False),
                active_app_category=desktop.get("category", "STUDY"),
                app_switches_count=desktop.get("switches_in_30s", 0),
                classification_state=evaluation.get("classification_state", "Likely engaged")
            )
            db.session.add(metric)

            # If alert required, record DistractionEvent
            if evaluation.get("alert_required"):
                dist_ev = DistractionEvent(
                    session_id=sess.id,
                    timestamp=datetime.datetime.utcnow(),
                    duration_seconds=5,
                    indicator_type=evaluation.get("indicator_type", "distraction"),
                    alert_level=evaluation.get("alert_level", 1),
                    supporting_signals=json.dumps(evaluation.get("supporting_signals", {})),
                    confidence=evaluation.get("confidence", 0.8),
                    user_acknowledged=False
                )
                db.session.add(dist_ev)

            db.session.commit()

    return jsonify({"success": True, "result": result})


@monitoring_bp.route("/calibrate", methods=["POST"])
@login_required
def calibrate_user(current_user):
    data = request.get_json() or {}
    ear = float(data.get("neutral_ear", 0.25))
    yaw = float(data.get("neutral_yaw", 0.0))
    pitch = float(data.get("neutral_pitch", 0.0))

    engine = vision_service.get_fusion_engine(current_user.id)
    cal_res = engine.calibrate(ear, yaw, pitch)

    return jsonify({
        "success": True,
        "message": "Personal baseline calibrated successfully.",
        "calibration": cal_res
    })


@monitoring_bp.route("/categories", methods=["GET"])
@login_required
def get_categories(current_user):
    cats = ApplicationCategory.query.all()
    rules = ApplicationRule.query.filter(
        (ApplicationRule.user_id == current_user.id) | (ApplicationRule.user_id == None)
    ).all()
    
    return jsonify({
        "success": True,
        "categories": [{
            "id": c.id,
            "name": c.name,
            "color": c.color,
            "description": c.description
        } for c in cats],
        "rules": [r.to_dict() for r in rules]
    })


@monitoring_bp.route("/rules", methods=["POST"])
@login_required
def add_rule(current_user):
    data = request.get_json() or {}
    cat_id = data.get("category_id")
    proc = (data.get("process_pattern") or "").strip()
    title_pat = (data.get("window_title_pattern") or "").strip()
    rule_type = data.get("rule_type", "")

    if not cat_id or not proc:
        return jsonify({"success": False, "error": "Category ID and process pattern are required."}), 400

    cat = ApplicationCategory.query.get(cat_id)
    if not cat:
        return jsonify({"success": False, "error": "Category not found."}), 404

    # Determine whitelist / blacklist based on category or explicit rule_type
    if rule_type == "blacklist" or cat.name == "POTENTIALLY DISTRACTING":
        is_white = False
        is_black = True
    elif rule_type == "whitelist" or cat.name == "STUDY":
        is_white = True
        is_black = False
    else:
        is_white = bool(data.get("is_whitelisted", False))
        is_black = bool(data.get("is_blacklisted", False))

    rule = ApplicationRule(
        user_id=current_user.id,
        category_id=cat_id,
        process_pattern=proc,
        window_title_pattern=title_pat,
        is_whitelisted=is_white,
        is_blacklisted=is_black
    )
    db.session.add(rule)
    db.session.commit()

    return jsonify({"success": True, "message": "Rule saved.", "rule": rule.to_dict()}), 201


@monitoring_bp.route("/rules/<int:rule_id>", methods=["DELETE"])
@login_required
def delete_rule(current_user, rule_id):
    rule = ApplicationRule.query.get(rule_id)
    if not rule:
        return jsonify({"success": False, "error": "Rule not found."}), 404

    # Allow deleting if rule belongs to user or is an unowned default rule
    if rule.user_id is not None and rule.user_id != current_user.id:
        return jsonify({"success": False, "error": "Unauthorized to delete this rule."}), 403

    db.session.delete(rule)
    db.session.commit()

    return jsonify({"success": True, "message": "Rule removed successfully."})
