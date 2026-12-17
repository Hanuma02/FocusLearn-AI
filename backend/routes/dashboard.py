import datetime
from flask import Blueprint, jsonify
from backend.database.models import db, StudySession, StudyTask, CoachRecommendation, DistractionEvent
from backend.utils.auth import login_required

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/api")

@dashboard_bp.route("/dashboard", methods=["GET"])
@login_required
def get_dashboard(current_user):
    today = datetime.date.today()
    start_of_today = datetime.datetime.combine(today, datetime.time.min)
    
    # Calculate start of this week (Monday)
    start_of_week = start_of_today - datetime.timedelta(days=today.weekday())

    # Today's sessions
    today_sessions = StudySession.query.filter(
        StudySession.user_id == current_user.id,
        StudySession.started_at >= start_of_today
    ).all()

    today_duration_seconds = sum(s.actual_duration_seconds for s in today_sessions)
    today_completed_count = sum(1 for s in today_sessions if s.status == "completed")

    # Weekly duration
    week_sessions = StudySession.query.filter(
        StudySession.user_id == current_user.id,
        StudySession.started_at >= start_of_week
    ).all()
    week_duration_seconds = sum(s.actual_duration_seconds for s in week_sessions)

    # Weekly distribution (Mon - Sun)
    weekly_distribution = [0] * 7 # Mon to Sun in minutes
    for s in week_sessions:
        weekday = s.started_at.weekday() # 0 = Monday, 6 = Sunday
        weekly_distribution[weekday] += round(s.actual_duration_seconds / 60, 1)

    # Upcoming / Pending Tasks
    pending_tasks = StudyTask.query.filter_by(
        user_id=current_user.id, 
        is_completed=False
    ).order_by(StudyTask.priority.desc(), StudyTask.created_at.desc()).limit(5).all()

    # Recent 5 sessions
    recent_sessions = StudySession.query.filter_by(
        user_id=current_user.id
    ).order_by(StudySession.started_at.desc()).limit(5).all()

    # Active recommendations
    recommendations = CoachRecommendation.query.filter_by(
        user_id=current_user.id,
        is_dismissed=False
    ).order_by(CoachRecommendation.created_at.desc()).limit(3).all()

    # Today's distraction events
    today_distractions = DistractionEvent.query.join(StudySession).filter(
        StudySession.user_id == current_user.id,
        DistractionEvent.timestamp >= start_of_today
    ).count()

    return jsonify({
        "success": True,
        "date": today.strftime("%A, %B %d, %Y"),
        "user_name": current_user.full_name or current_user.username,
        "metrics": {
            "today_study_minutes": round(today_duration_seconds / 60, 1),
            "today_sessions_completed": today_completed_count,
            "weekly_study_hours": round(week_duration_seconds / 3600, 2),
            "today_distraction_events": today_distractions,
            "pending_tasks_count": StudyTask.query.filter_by(user_id=current_user.id, is_completed=False).count()
        },
        "weekly_distribution": {
            "labels": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
            "minutes": weekly_distribution
        },
        "pending_tasks": [t.to_dict() for t in pending_tasks],
        "recent_sessions": [s.to_dict() for s in recent_sessions],
        "recommendations": [r.to_dict() for r in recommendations]
    })
