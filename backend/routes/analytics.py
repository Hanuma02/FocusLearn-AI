import datetime
from collections import defaultdict
from flask import Blueprint, request, jsonify
from backend.database.models import db, StudySession, StudySubject, DistractionEvent, FocusJournal
from backend.utils.auth import login_required

analytics_bp = Blueprint("analytics", __name__, url_prefix="/api")

@analytics_bp.route("/analytics", methods=["GET"])
@login_required
def get_analytics(current_user):
    days = int(request.args.get("days", 14))
    since_date = datetime.datetime.utcnow() - datetime.timedelta(days=days)
    
    # Fetch sessions
    sessions = StudySession.query.filter(
        StudySession.user_id == current_user.id,
        StudySession.started_at >= since_date
    ).order_by(StudySession.started_at.asc()).all()

    # 1. Daily Study Duration Trend
    daily_map = defaultdict(int)
    for i in range(days):
        dt = (datetime.date.today() - datetime.timedelta(days=days - 1 - i)).isoformat()
        daily_map[dt] = 0

    for s in sessions:
        date_str = s.started_at.date().isoformat()
        daily_map[date_str] += round(s.actual_duration_seconds / 60, 1)

    daily_labels = list(daily_map.keys())
    daily_values = [daily_map[k] for k in daily_labels]

    # 2. Subject-wise duration
    subject_map = defaultdict(int)
    subject_names = {}
    for s in sessions:
        subj_name = s.subject.name if s.subject else "General Study"
        subject_map[subj_name] += round(s.actual_duration_seconds / 60, 1)

    # 3. Distraction category breakdown
    distraction_events = DistractionEvent.query.join(StudySession).filter(
        StudySession.user_id == current_user.id,
        DistractionEvent.timestamp >= since_date
    ).all()

    distraction_counts = defaultdict(int)
    for ev in distraction_events:
        distraction_counts[ev.indicator_type] += 1

    # 4. Self-reported Focus Ratings over time
    rated_sessions = [s for s in sessions if s.self_reported_focus is not None]
    focus_trend = [{
        "date": s.started_at.strftime("%b %d"),
        "rating": s.self_reported_focus,
        "session_id": s.id
    } for s in rated_sessions[-15:]]

    # Overall Summary
    total_study_minutes = sum(daily_values)
    avg_daily_minutes = round(total_study_minutes / max(days, 1), 1)
    total_distractions = len(distraction_events)
    distraction_rate_per_hour = round((total_distractions / (total_study_minutes / 60)) if total_study_minutes > 0 else 0, 1)

    return jsonify({
        "success": True,
        "summary": {
            "total_study_minutes": round(total_study_minutes, 1),
            "avg_daily_minutes": avg_daily_minutes,
            "total_sessions": len(sessions),
            "total_distraction_events": total_distractions,
            "distraction_rate_per_hour": distraction_rate_per_hour
        },
        "daily_trend": {
            "labels": daily_labels,
            "values": daily_values
        },
        "subject_distribution": {
            "labels": list(subject_map.keys()),
            "values": list(subject_map.values())
        },
        "distraction_breakdown": {
            "labels": [k.replace("_", " ").title() for k in distraction_counts.keys()],
            "values": list(distraction_counts.values())
        },
        "focus_ratings": focus_trend
    })
