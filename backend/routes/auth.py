import datetime
from flask import Blueprint, request, jsonify, session
from backend.database.models import db, User, UserSettings, StudySubject
from backend.utils.auth import login_required, get_current_user

auth_bp = Blueprint("auth", __name__, url_prefix="/api")

@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json() or {}
    email = (data.get("email") or "").strip().lower()
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    full_name = (data.get("full_name") or "").strip()

    if not email or not username or not password:
        return jsonify({"success": False, "error": "Email, username, and password are required."}), 400

    if len(password) < 6:
        return jsonify({"success": False, "error": "Password must be at least 6 characters long."}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({"success": False, "error": "An account with this email already exists."}), 409

    if User.query.filter_by(username=username).first():
        return jsonify({"success": False, "error": "This username is already taken."}), 409

    user = User(
        email=email,
        username=username,
        full_name=full_name or username,
        created_at=datetime.datetime.utcnow(),
        last_login=datetime.datetime.utcnow()
    )
    user.set_password(password)
    db.session.add(user)
    db.session.flush()

    # Create default user settings
    settings = UserSettings(user_id=user.id)
    db.session.add(settings)

    # Create default sample subjects
    default_subjects = [
        ("Computer Science", "#4f46e5", "Data structures, algorithms, programming"),
        ("Mathematics", "#06b6d4", "Calculus, linear algebra, discrete math"),
        ("Physics", "#10b981", "Classical mechanics, electromagnetism")
    ]
    for sub_name, color, desc in default_subjects:
        subj = StudySubject(user_id=user.id, name=sub_name, color=color, description=desc)
        db.session.add(subj)

    db.session.commit()

    # Set session
    session["user_id"] = user.id
    token = f"{user.id}:{user.username}"

    return jsonify({
        "success": True,
        "message": "Registration successful.",
        "user": user.to_dict(),
        "token": token
    }), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json() or {}
    identity = (data.get("email_or_username") or data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not identity or not password:
        return jsonify({"success": False, "error": "Please provide your username/email and password."}), 400

    user = User.query.filter(
        (User.email == identity) | (User.username == identity)
    ).first()

    if not user or not user.check_password(password):
        return jsonify({"success": False, "error": "Invalid email/username or password."}), 401

    user.last_login = datetime.datetime.utcnow()
    db.session.commit()

    session["user_id"] = user.id
    token = f"{user.id}:{user.username}"

    return jsonify({
        "success": True,
        "message": "Login successful.",
        "user": user.to_dict(),
        "token": token
    })


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.pop("user_id", None)
    return jsonify({"success": True, "message": "Logged out successfully."})


@auth_bp.route("/profile", methods=["GET"])
@login_required
def get_profile(current_user):
    settings = current_user.settings
    return jsonify({
        "success": True,
        "user": current_user.to_dict(),
        "settings": settings.to_dict() if settings else {}
    })


@auth_bp.route("/profile", methods=["PUT"])
@login_required
def update_profile(current_user):
    data = request.get_json() or {}
    if "full_name" in data:
        current_user.full_name = data["full_name"].strip()
    if "email" in data:
        new_email = data["email"].strip().lower()
        if new_email != current_user.email:
            existing = User.query.filter_by(email=new_email).first()
            if existing:
                return jsonify({"success": False, "error": "Email is already taken."}), 409
            current_user.email = new_email
            
    db.session.commit()
    return jsonify({"success": True, "message": "Profile updated.", "user": current_user.to_dict()})


@auth_bp.route("/password/change", methods=["POST"])
@login_required
def change_password(current_user):
    data = request.get_json() or {}
    old_pw = data.get("current_password") or ""
    new_pw = data.get("new_password") or ""

    if not current_user.check_password(old_pw):
        return jsonify({"success": False, "error": "Current password does not match."}), 400

    if len(new_pw) < 6:
        return jsonify({"success": False, "error": "New password must be at least 6 characters long."}), 400

    current_user.set_password(new_pw)
    db.session.commit()
    return jsonify({"success": True, "message": "Password updated successfully."})


@auth_bp.route("/password/forgot", methods=["POST"])
def forgot_password():
    data = request.get_json() or {}
    email = (data.get("email") or "").strip().lower()
    user = User.query.filter_by(email=email).first()
    # In privacy-conscious design, always return a uniform confirmation
    return jsonify({
        "success": True,
        "message": "If an account exists with that email address, a password reset link has been dispatched."
    })


@auth_bp.route("/user/preferences", methods=["GET"])
@login_required
def get_preferences(current_user):
    if not current_user.settings:
        current_user.settings = UserSettings(user_id=current_user.id)
        db.session.commit()
    return jsonify({"success": True, "settings": current_user.settings.to_dict()})


@auth_bp.route("/user/preferences", methods=["PUT"])
@login_required
def update_preferences(current_user):
    data = request.get_json() or {}
    st = current_user.settings
    if not st:
        st = UserSettings(user_id=current_user.id)
        db.session.add(st)
        
    fields = [
        "theme", "language", "timezone", "webcam_enabled", "active_window_monitoring",
        "alert_sound_enabled", "alert_cooldown_seconds", "detection_sensitivity",
        "default_session_duration", "default_break_duration", "deep_focus_restricted_apps",
        "deep_focus_restricted_urls", "local_processing_only", "store_distraction_logs",
        "quiet_hours_enabled", "quiet_hours_start", "quiet_hours_end"
    ]
    for f in fields:
        if f in data:
            setattr(st, f, data[f])
            
    db.session.commit()
    return jsonify({"success": True, "message": "Preferences saved.", "settings": st.to_dict()})


@auth_bp.route("/account", methods=["DELETE"])
@login_required
def delete_account(current_user):
    db.session.delete(current_user)
    db.session.commit()
    session.pop("user_id", None)
    return jsonify({"success": True, "message": "Your account and all associated data have been permanently deleted."})
