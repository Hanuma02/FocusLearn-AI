import datetime
import json
from flask import Blueprint, request, jsonify
from backend.database.models import db, StudySession, StudySubject, StudyTask, DistractionEvent, BreakRecord, FocusMetric, UserAchievement, Achievement
from backend.utils.auth import login_required

sessions_bp = Blueprint("sessions", __name__, url_prefix="/api/sessions")

def check_session_achievements(user):
    # Check First Session
    total_completed = StudySession.query.filter_by(user_id=user.id, status="completed").count()
    first_ach = Achievement.query.filter_by(code="FIRST_SESSION").first()
    if total_completed >= 1 and first_ach:
        if not UserAchievement.query.filter_by(user_id=user.id, achievement_id=first_ach.id).first():
            db.session.add(UserAchievement(user_id=user.id, achievement_id=first_ach.id))
            
    # Check 5 sessions
    five_ach = Achievement.query.filter_by(code="FIVE_SESSIONS").first()
    if total_completed >= 5 and five_ach:
        if not UserAchievement.query.filter_by(user_id=user.id, achievement_id=five_ach.id).first():
            db.session.add(UserAchievement(user_id=user.id, achievement_id=five_ach.id))
            
    # Check deep dive (session >= 45 mins)
    deep_ach = Achievement.query.filter_by(code="DEEP_DIVE").first()
    if deep_ach:
        long_sess = StudySession.query.filter(
            StudySession.user_id == user.id,
            StudySession.status == "completed",
            StudySession.actual_duration_seconds >= 45 * 60
        ).first()
        if long_sess and not UserAchievement.query.filter_by(user_id=user.id, achievement_id=deep_ach.id).first():
            db.session.add(UserAchievement(user_id=user.id, achievement_id=deep_ach.id))

    db.session.commit()


@sessions_bp.route("/active", methods=["GET"])
@login_required
def get_active_session(current_user):
    active_sess = StudySession.query.filter(
        StudySession.user_id == current_user.id,
        StudySession.status.in_(["active", "paused"])
    ).order_by(StudySession.started_at.desc()).first()
    
    if not active_sess:
        return jsonify({"success": True, "active": False, "session": None})
        
    return jsonify({
        "success": True,
        "active": True,
        "session": active_sess.to_dict()
    })


@sessions_bp.route("/start", methods=["POST"])
@login_required
def start_session(current_user):
    # If there's an ongoing active session, mark it completed or return it
    existing = StudySession.query.filter(
        StudySession.user_id == current_user.id,
        StudySession.status.in_(["active", "paused"])
    ).first()
    
    if existing:
        return jsonify({
            "success": True,
            "message": "Continuing active session.",
            "session": existing.to_dict()
        })
        
    data = request.get_json() or {}
    subject_id = data.get("subject_id")
    task_id = data.get("task_id")
    session_type = data.get("session_type", "pomodoro")
    target_duration = int(data.get("target_duration_minutes", 25))
    
    # Validate subject if provided
    if subject_id:
        subj = StudySubject.query.filter_by(id=subject_id, user_id=current_user.id).first()
        if not subj:
            subject_id = None
            
    # Validate task if provided
    if task_id:
        task = StudyTask.query.filter_by(id=task_id, user_id=current_user.id).first()
        if not task:
            task_id = None

    session = StudySession(
        user_id=current_user.id,
        subject_id=subject_id,
        task_id=task_id,
        session_type=session_type,
        target_duration_minutes=target_duration,
        actual_duration_seconds=0,
        status="active",
        started_at=datetime.datetime.utcnow()
    )
    db.session.add(session)
    db.session.commit()
    
    return jsonify({
        "success": True,
        "message": "Study session initiated.",
        "session": session.to_dict()
    }), 201


@sessions_bp.route("/<int:session_id>/pause", methods=["POST"])
@login_required
def pause_session(current_user, session_id):
    session = StudySession.query.filter_by(id=session_id, user_id=current_user.id).first()
    if not session:
        return jsonify({"success": False, "error": "Session not found."}), 404
        
    data = request.get_json() or {}
    duration = data.get("actual_duration_seconds")
    if duration is not None:
        session.actual_duration_seconds = int(duration)
        
    session.status = "paused"
    db.session.commit()
    return jsonify({"success": True, "message": "Session paused.", "session": session.to_dict()})


@sessions_bp.route("/<int:session_id>/resume", methods=["POST"])
@login_required
def resume_session(current_user, session_id):
    session = StudySession.query.filter_by(id=session_id, user_id=current_user.id).first()
    if not session:
        return jsonify({"success": False, "error": "Session not found."}), 404
        
    session.status = "active"
    db.session.commit()
    return jsonify({"success": True, "message": "Session resumed.", "session": session.to_dict()})


@sessions_bp.route("/<int:session_id>/end", methods=["POST"])
@login_required
def end_session(current_user, session_id):
    session = StudySession.query.filter_by(id=session_id, user_id=current_user.id).first()
    if not session:
        return jsonify({"success": False, "error": "Session not found."}), 404
        
    data = request.get_json() or {}
    actual_seconds = data.get("actual_duration_seconds")
    if actual_seconds is not None:
        session.actual_duration_seconds = int(actual_seconds)
    else:
        # Calculate from started_at
        now = datetime.datetime.utcnow()
        diff = int((now - session.started_at).total_seconds())
        session.actual_duration_seconds = max(diff, session.actual_duration_seconds)

    session.notes = data.get("notes", session.notes)
    if "self_reported_focus" in data and data["self_reported_focus"]:
        session.self_reported_focus = int(data["self_reported_focus"])
        
    session.status = "completed"
    session.ended_at = datetime.datetime.utcnow()
    
    # If task is attached and user marked it completed
    if session.task_id and data.get("mark_task_completed"):
        task = StudyTask.query.get(session.task_id)
        if task:
            task.is_completed = True
            task.completed_at = datetime.datetime.utcnow()

    db.session.commit()
    
    # Check achievements
    check_session_achievements(current_user)

    return jsonify({
        "success": True,
        "message": "Session completed successfully.",
        "session": session.to_dict()
    })


@sessions_bp.route("/<int:session_id>/distractions", methods=["POST"])
@login_required
def record_distraction(current_user, session_id):
    session = StudySession.query.filter_by(id=session_id, user_id=current_user.id).first()
    if not session:
        return jsonify({"success": False, "error": "Session not found."}), 404
        
    data = request.get_json() or {}
    indicator = data.get("indicator_type", "looking_away")
    level = int(data.get("alert_level", 1))
    duration = int(data.get("duration_seconds", 5))
    confidence = float(data.get("confidence", 0.9))
    signals = data.get("supporting_signals", {})
    reason = data.get("user_reason")

    event = DistractionEvent(
        session_id=session.id,
        timestamp=datetime.datetime.utcnow(),
        duration_seconds=duration,
        indicator_type=indicator,
        alert_level=level,
        supporting_signals=json.dumps(signals) if isinstance(signals, dict) else str(signals),
        confidence=confidence,
        user_reason=reason
    )
    db.session.add(event)
    db.session.commit()

    return jsonify({"success": True, "event": event.to_dict()}), 201


@sessions_bp.route("/<int:session_id>/break", methods=["POST"])
@login_required
def record_break(current_user, session_id):
    session = StudySession.query.filter_by(id=session_id, user_id=current_user.id).first()
    if not session:
        return jsonify({"success": False, "error": "Session not found."}), 404
        
    data = request.get_json() or {}
    b_type = data.get("break_type", "short")
    duration = int(data.get("duration_seconds", 300))
    act = data.get("completed_activity")

    brk = BreakRecord(
        session_id=session.id,
        break_type=b_type,
        started_at=datetime.datetime.utcnow(),
        duration_seconds=duration,
        completed_activity=act
    )
    session.break_duration_seconds += duration
    db.session.add(brk)
    db.session.commit()

    return jsonify({"success": True, "break": brk.to_dict()})


@sessions_bp.route("/history", methods=["GET"])
@login_required
def get_session_history(current_user):
    page = int(request.args.get("page", 1))
    limit = int(request.args.get("limit", 20))
    subject_id = request.args.get("subject_id")
    
    query = StudySession.query.filter_by(user_id=current_user.id)
    if subject_id:
        query = query.filter_by(subject_id=int(subject_id))
        
    total = query.count()
    sessions = query.order_by(StudySession.started_at.desc()).offset((page - 1) * limit).limit(limit).all()
    
    return jsonify({
        "success": True,
        "total": total,
        "page": page,
        "limit": limit,
        "sessions": [s.to_dict() for s in sessions]
    })


@sessions_bp.route("/subjects", methods=["GET", "POST"])
@login_required
def handle_subjects(current_user):
    if request.method == "POST":
        data = request.get_json() or {}
        name = (data.get("name") or "").strip()
        color = data.get("color", "#4f46e5")
        desc = (data.get("description") or "").strip()
        
        if not name:
            return jsonify({"success": False, "error": "Subject name is required."}), 400
            
        subj = StudySubject(user_id=current_user.id, name=name, color=color, description=desc)
        db.session.add(subj)
        db.session.commit()
        return jsonify({"success": True, "subject": subj.to_dict()}), 201

    subjects = StudySubject.query.filter_by(user_id=current_user.id).all()
    return jsonify({"success": True, "subjects": [s.to_dict() for s in subjects]})


@sessions_bp.route("/tasks", methods=["GET", "POST"])
@login_required
def handle_tasks(current_user):
    if request.method == "POST":
        data = request.get_json() or {}
        title = (data.get("title") or "").strip()
        subject_id = data.get("subject_id")
        priority = data.get("priority", "medium")
        est_min = int(data.get("estimated_minutes", 30))
        due_str = data.get("due_date")
        due_dt = None
        if due_str:
            try:
                due_dt = datetime.datetime.fromisoformat(due_str.replace("Z", "+00:00"))
            except Exception:
                pass

        if not title:
            return jsonify({"success": False, "error": "Task title is required."}), 400

        task = StudyTask(
            user_id=current_user.id,
            subject_id=subject_id,
            title=title,
            description=data.get("description", ""),
            priority=priority,
            estimated_minutes=est_min,
            due_date=due_dt
        )
        db.session.add(task)
        db.session.commit()
        return jsonify({"success": True, "task": task.to_dict()}), 201

    tasks = StudyTask.query.filter_by(user_id=current_user.id).order_by(StudyTask.is_completed.asc(), StudyTask.created_at.desc()).all()
    return jsonify({"success": True, "tasks": [t.to_dict() for t in tasks]})


@sessions_bp.route("/tasks/<int:task_id>/toggle", methods=["POST"])
@login_required
def toggle_task(current_user, task_id):
    task = StudyTask.query.filter_by(id=task_id, user_id=current_user.id).first()
    if not task:
        return jsonify({"success": False, "error": "Task not found."}), 404
        
    task.is_completed = not task.is_completed
    task.completed_at = datetime.datetime.utcnow() if task.is_completed else None
    db.session.commit()
    return jsonify({"success": True, "task": task.to_dict()})
