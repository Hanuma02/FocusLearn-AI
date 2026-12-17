import datetime
from flask import Blueprint, request, jsonify
from backend.database.models import db, FocusJournal, UserAchievement, Achievement
from backend.utils.auth import login_required

journal_bp = Blueprint("journal", __name__, url_prefix="/api/journal")

@journal_bp.route("", methods=["GET"])
@login_required
def get_journal_entries(current_user):
    search = request.args.get("search", "").strip().lower()
    query = FocusJournal.query.filter_by(user_id=current_user.id)
    
    if search:
        query = query.filter(
            (FocusJournal.what_studied.ilike(f"%{search}%")) |
            (FocusJournal.key_learnings.ilike(f"%{search}%")) |
            (FocusJournal.improvement_goal.ilike(f"%{search}%"))
        )
        
    entries = query.order_by(FocusJournal.created_at.desc()).all()
    return jsonify({
        "success": True,
        "entries": [e.to_dict() for e in entries]
    })


@journal_bp.route("", methods=["POST"])
@login_required
def create_journal_entry(current_user):
    data = request.get_json() or {}
    what_studied = (data.get("what_studied") or "").strip()
    session_id = data.get("session_id")
    what_completed = data.get("what_completed", "").strip()
    interruptions = data.get("interruptions_faced", "").strip()
    rating = int(data.get("focus_rating", 4))
    learnings = data.get("key_learnings", "").strip()
    goal = data.get("improvement_goal", "").strip()

    if not what_studied:
        return jsonify({"success": False, "error": "Please describe what you studied."}), 400

    entry = FocusJournal(
        user_id=current_user.id,
        session_id=session_id,
        entry_date=datetime.date.today(),
        what_studied=what_studied,
        what_completed=what_completed,
        interruptions_faced=interruptions,
        focus_rating=max(1, min(5, rating)),
        key_learnings=learnings,
        improvement_goal=goal
    )
    db.session.add(entry)
    
    # Check reflective scholar achievement
    count = FocusJournal.query.filter_by(user_id=current_user.id).count() + 1
    if count >= 5:
        ach = Achievement.query.filter_by(code="MINDFUL_REFLECT").first()
        if ach and not UserAchievement.query.filter_by(user_id=current_user.id, achievement_id=ach.id).first():
            db.session.add(UserAchievement(user_id=current_user.id, achievement_id=ach.id))

    db.session.commit()
    return jsonify({"success": True, "message": "Journal entry saved.", "entry": entry.to_dict()}), 201


@journal_bp.route("/<int:entry_id>", methods=["PUT"])
@login_required
def update_journal_entry(current_user, entry_id):
    entry = FocusJournal.query.filter_by(id=entry_id, user_id=current_user.id).first()
    if not entry:
        return jsonify({"success": False, "error": "Journal entry not found."}), 404

    data = request.get_json() or {}
    if "what_studied" in data:
        entry.what_studied = data["what_studied"].strip()
    if "what_completed" in data:
        entry.what_completed = data["what_completed"].strip()
    if "interruptions_faced" in data:
        entry.interruptions_faced = data["interruptions_faced"].strip()
    if "focus_rating" in data:
        entry.focus_rating = max(1, min(5, int(data["focus_rating"])))
    if "key_learnings" in data:
        entry.key_learnings = data["key_learnings"].strip()
    if "improvement_goal" in data:
        entry.improvement_goal = data["improvement_goal"].strip()

    db.session.commit()
    return jsonify({"success": True, "message": "Journal entry updated.", "entry": entry.to_dict()})


@journal_bp.route("/<int:entry_id>", methods=["DELETE"])
@login_required
def delete_journal_entry(current_user, entry_id):
    entry = FocusJournal.query.filter_by(id=entry_id, user_id=current_user.id).first()
    if not entry:
        return jsonify({"success": False, "error": "Journal entry not found."}), 404

    db.session.delete(entry)
    db.session.commit()
    return jsonify({"success": True, "message": "Journal entry deleted."})
