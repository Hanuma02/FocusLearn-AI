import datetime
from flask import Blueprint, jsonify
from backend.database.models import db, Achievement, UserAchievement, StudySession
from backend.utils.auth import login_required

achievements_bp = Blueprint("achievements", __name__, url_prefix="/api/achievements")

@achievements_bp.route("", methods=["GET"])
@login_required
def get_achievements(current_user):
    all_achievements = Achievement.query.all()
    user_achievements = UserAchievement.query.filter_by(user_id=current_user.id).all()
    earned_ids = {ua.achievement_id: ua.earned_at.isoformat() for ua in user_achievements}

    # Calculate streaks (consecutive days with completed study sessions)
    sessions = StudySession.query.filter_by(
        user_id=current_user.id, 
        status="completed"
    ).order_by(StudySession.started_at.desc()).all()

    unique_dates = sorted(list(set(s.started_at.date() for s in sessions)), reverse=True)
    current_streak = 0
    today = datetime.date.today()

    if unique_dates:
        # Check if user studied today or yesterday
        if unique_dates[0] in [today, today - datetime.timedelta(days=1)]:
            current_streak = 1
            check_date = unique_dates[0] - datetime.timedelta(days=1)
            for d in unique_dates[1:]:
                if d == check_date:
                    current_streak += 1
                    check_date -= datetime.timedelta(days=1)
                else:
                    break

    # Calculate total points
    total_points = sum(a.points for a in all_achievements if a.id in earned_ids)

    result = []
    for a in all_achievements:
        result.append({
            "id": a.id,
            "code": a.code,
            "title": a.title,
            "description": a.description,
            "category": a.category,
            "icon": a.icon,
            "points": a.points,
            "is_unlocked": a.id in earned_ids,
            "earned_at": earned_ids.get(a.id)
        })

    return jsonify({
        "success": True,
        "current_streak_days": current_streak,
        "total_points": total_points,
        "unlocked_count": len(earned_ids),
        "total_badges": len(all_achievements),
        "achievements": result
    })
