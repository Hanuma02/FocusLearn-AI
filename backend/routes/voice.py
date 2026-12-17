import datetime
from flask import Blueprint, request, jsonify
from backend.database.models import db, StudySession, DistractionEvent, AdminAlertLog, VoiceAnalysisLog
from backend.utils.auth import login_required
from ai.speech_analysis.voice_analyzer import voice_analyzer

voice_bp = Blueprint("voice", __name__, url_prefix="/api/voice")

@voice_bp.route("/analyze", methods=["POST"])
@login_required
def analyze_voice(current_user):
    data = request.get_json() or {}
    transcript = (data.get("transcript") or "").strip()
    session_id = data.get("session_id")
    subject_name = data.get("subject_name", "")

    if not transcript:
        return jsonify({"success": False, "error": "Transcript text is required."}), 400

    # Run semantic speech focus analysis
    analysis = voice_analyzer.analyze_transcript(transcript, subject_context=subject_name)

    # Persist in VoiceAnalysisLog
    voice_log = VoiceAnalysisLog(
        user_id=current_user.id,
        session_id=session_id,
        timestamp=datetime.datetime.utcnow(),
        transcript=transcript,
        classification=analysis["classification"],
        confidence=analysis["confidence"],
        matched_keywords=";".join(analysis.get("distraction_matches", []) or analysis.get("study_matches", []))
    )
    db.session.add(voice_log)

    # If classified as a distraction during an active study session:
    if analysis.get("is_distraction") and session_id:
        sess = StudySession.query.filter_by(id=session_id, user_id=current_user.id).first()
        if sess and sess.status == "active":
            # Record DistractionEvent
            dist_ev = DistractionEvent(
                session_id=sess.id,
                timestamp=datetime.datetime.utcnow(),
                duration_seconds=10,
                indicator_type="voice_distraction",
                alert_level=2,
                supporting_signals=f'{{"transcript": "{transcript[:50]}", "classification": "{analysis["classification"]}"}}',
                confidence=analysis["confidence"],
                user_acknowledged=False
            )
            db.session.add(dist_ev)

            # Record Admin Alert if enabled
            st = current_user.settings
            if st and st.admin_alerts_enabled:
                admin_alert = AdminAlertLog(
                    user_id=current_user.id,
                    session_id=sess.id,
                    timestamp=datetime.datetime.utcnow(),
                    alert_type="voice_distraction",
                    severity="warning",
                    message=f"Student {current_user.full_name or current_user.username}: Casual speech detected during sprint ({transcript[:40]}...)"
                )
                db.session.add(admin_alert)

    db.session.commit()

    return jsonify({
        "success": True,
        "analysis": analysis,
        "is_distraction": analysis.get("is_distraction", False),
        "alert_message": analysis.get("feedback_message"),
        "log_id": voice_log.id
    })


@voice_bp.route("/history", methods=["GET"])
@login_required
def get_voice_history(current_user):
    logs = VoiceAnalysisLog.query.filter_by(user_id=current_user.id).order_by(VoiceAnalysisLog.timestamp.desc()).limit(25).all()
    return jsonify({
        "success": True,
        "logs": [l.to_dict() for l in logs]
    })


@voice_bp.route("/ambient_sound", methods=["POST"])
@login_required
def classify_ambient_sound(current_user):
    """
    Classifies environmental background sound using the 5-fold AudioNet ensemble.
    Accepts raw audio samples array or base64 wav data.
    """
    from inference import audio_classifier
    data = request.get_json() or {}
    samples = data.get("samples")
    sample_rate = int(data.get("sample_rate", 22050))

    if samples and isinstance(samples, list):
        import numpy as np
        waveform = np.array(samples, dtype=np.float32)
    else:
        waveform = None

    result = audio_classifier.predict(waveform, sample_rate=sample_rate)
    return jsonify({
        "success": True,
        "sound_classification": result
    })
