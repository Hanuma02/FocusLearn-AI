import datetime
from flask import Blueprint, request, jsonify
from backend.database.models import db, StudyPlan, StudyPlanTask, StudySubject
from backend.utils.auth import login_required
from backend.services.planner_service import StudyPlannerService

planner_bp = Blueprint("planner", __name__, url_prefix="/api/planner")

@planner_bp.route("", methods=["GET"])
@login_required
def get_plans(current_user):
    plans = StudyPlan.query.filter_by(user_id=current_user.id).order_by(StudyPlan.created_at.desc()).all()
    return jsonify({
        "success": True,
        "plans": [p.to_dict() for p in plans]
    })


@planner_bp.route("/generate", methods=["POST"])
@login_required
def generate_plan(current_user):
    data = request.get_json() or {}
    title = (data.get("title") or "").strip()
    subject_id = data.get("subject_id")
    difficulty = data.get("difficulty", "medium")
    available_hours = float(data.get("available_hours_per_day", 2.0))
    target_date_str = data.get("target_date")
    topics = data.get("topics") or []
    include_revision = bool(data.get("include_revision", True))

    if not title:
        return jsonify({"success": False, "error": "Study plan title is required."}), 400

    plan_data = StudyPlannerService.generate_plan(
        subject_id=subject_id,
        title=title,
        chapters_or_topics=topics,
        difficulty=difficulty,
        available_hours=available_hours,
        target_date=target_date_str,
        include_revision=include_revision
    )

    study_plan = StudyPlan(
        user_id=current_user.id,
        subject_id=subject_id,
        title=title,
        target_date=plan_data["target_date"],
        difficulty=difficulty,
        available_hours_per_day=available_hours,
        status="active"
    )
    db.session.add(study_plan)
    db.session.flush()

    for task_info in plan_data["generated_tasks"]:
        plan_task = StudyPlanTask(
            plan_id=study_plan.id,
            chapter_or_topic=task_info["chapter_or_topic"],
            task_type=task_info["task_type"],
            scheduled_date=task_info["scheduled_date"],
            duration_minutes=task_info["duration_minutes"],
            order_index=task_info["order_index"],
            is_completed=False
        )
        db.session.add(plan_task)

    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Study schedule generated successfully.",
        "plan": study_plan.to_dict()
    }), 201


@planner_bp.route("/tasks/<int:task_id>/toggle", methods=["POST"])
@login_required
def toggle_plan_task(current_user, task_id):
    task = StudyPlanTask.query.join(StudyPlan).filter(
        StudyPlanTask.id == task_id,
        StudyPlan.user_id == current_user.id
    ).first()

    if not task:
        return jsonify({"success": False, "error": "Task not found."}), 404

    task.is_completed = not task.is_completed
    task.completed_at = datetime.datetime.utcnow() if task.is_completed else None
    db.session.commit()

    return jsonify({"success": True, "task": task.to_dict()})


@planner_bp.route("/<int:plan_id>", methods=["DELETE"])
@login_required
def delete_plan(current_user, plan_id):
    plan = StudyPlan.query.filter_by(id=plan_id, user_id=current_user.id).first()
    if not plan:
        return jsonify({"success": False, "error": "Plan not found."}), 404

    db.session.delete(plan)
    db.session.commit()
    return jsonify({"success": True, "message": "Study plan deleted."})
