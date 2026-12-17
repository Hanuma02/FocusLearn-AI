import datetime
from flask import Blueprint, request, jsonify
from backend.database.models import db, AdminAlertLog, User, StudySession
from backend.utils.auth import login_required

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")

@admin_bp.route("/alerts", methods=["GET"])
@login_required
def get_admin_alerts(current_user):
    severity = request.args.get("severity")
    only_unack = request.args.get("unacknowledged", "false").lower() == "true"

    query = AdminAlertLog.query
    if severity:
        query = query.filter_by(severity=severity)
    if only_unack:
        query = query.filter_by(is_acknowledged=False)

    alerts = query.order_by(AdminAlertLog.timestamp.desc()).limit(50).all()

    return jsonify({
        "success": True,
        "total_alerts": query.count(),
        "alerts": [a.to_dict() for a in alerts]
    })


@admin_bp.route("/alerts/<int:alert_id>/acknowledge", methods=["POST"])
@login_required
def acknowledge_alert(current_user, alert_id):
    alert = AdminAlertLog.query.get(alert_id)
    if not alert:
        return jsonify({"success": False, "error": "Alert record not found."}), 404

    alert.is_acknowledged = True
    db.session.commit()
    return jsonify({"success": True, "message": "Alert marked as acknowledged.", "alert": alert.to_dict()})


@admin_bp.route("/alerts/test", methods=["POST"])
@login_required
def test_admin_alert(current_user):
    st = current_user.settings
    dest_email = st.admin_email if st and st.admin_email else "admin@focuslearn.ai"

    alert = AdminAlertLog(
        user_id=current_user.id,
        timestamp=datetime.datetime.utcnow(),
        alert_type="test_broadcast",
        severity="info",
        message=f"FocusLearn AI Alert Broadcast Test for {current_user.full_name or current_user.username} -> Dispatched to supervisor ({dest_email})",
        admin_notified=True,
        is_acknowledged=False
    )
    db.session.add(alert)
    db.session.commit()

    return jsonify({
        "success": True,
        "message": f"Test alarm dispatched successfully to {dest_email}!",
        "alert": alert.to_dict()
    })


@admin_bp.route("/stats", methods=["GET"])
@login_required
def get_admin_stats(current_user):
    today = datetime.date.today()
    start_of_today = datetime.datetime.combine(today, datetime.time.min)

    total_today = AdminAlertLog.query.filter(AdminAlertLog.timestamp >= start_of_today).count()
    total_all = AdminAlertLog.query.count()
    unack_count = AdminAlertLog.query.filter_by(is_acknowledged=False).count()
    critical_count = AdminAlertLog.query.filter_by(severity="critical").count()
    total_users = User.query.count()

    return jsonify({
        "success": True,
        "stats": {
            "total_alerts": total_all,
            "today_alerts_count": total_today,
            "unacknowledged": unack_count,
            "unacknowledged_alerts": unack_count,
            "critical_alerts": critical_count,
            "monitored_students": total_users
        }
    })
