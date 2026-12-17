import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = "users"
    
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(120), nullable=True)
    avatar_url = db.Column(db.String(255), nullable=True)
    is_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    last_login = db.Column(db.DateTime, nullable=True)
    is_active = db.Column(db.Boolean, default=True)

    # Relationships
    settings = db.relationship("UserSettings", backref="user", uselist=False, cascade="all, delete-orphan")
    subjects = db.relationship("StudySubject", backref="user", cascade="all, delete-orphan")
    tasks = db.relationship("StudyTask", backref="user", cascade="all, delete-orphan")
    sessions = db.relationship("StudySession", backref="user", cascade="all, delete-orphan")
    study_plans = db.relationship("StudyPlan", backref="user", cascade="all, delete-orphan")
    journal_entries = db.relationship("FocusJournal", backref="user", cascade="all, delete-orphan")
    achievements = db.relationship("UserAchievement", backref="user", cascade="all, delete-orphan")
    notifications = db.relationship("NotificationHistory", backref="user", cascade="all, delete-orphan")
    feedback = db.relationship("UserFeedback", backref="user", cascade="all, delete-orphan")
    recommendations = db.relationship("CoachRecommendation", backref="user", cascade="all, delete-orphan")
    admin_alerts = db.relationship("AdminAlertLog", backref="user", cascade="all, delete-orphan")
    voice_logs = db.relationship("VoiceAnalysisLog", backref="user", cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            "id": self.id,
            "email": self.email,
            "username": self.username,
            "full_name": self.full_name or self.username,
            "is_admin": self.is_admin,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "last_login": self.last_login.isoformat() if self.last_login else None
        }


class UserSettings(db.Model):
    __tablename__ = "user_settings"
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    
    # Appearance & Locale
    theme = db.Column(db.String(20), default="light")
    language = db.Column(db.String(10), default="en")
    timezone = db.Column(db.String(50), default="UTC")
    
    # Monitoring controls
    webcam_enabled = db.Column(db.Boolean, default=True)
    active_window_monitoring = db.Column(db.Boolean, default=True)
    alert_sound_enabled = db.Column(db.Boolean, default=True)
    alert_cooldown_seconds = db.Column(db.Integer, default=60)
    detection_sensitivity = db.Column(db.String(20), default="medium")
    
    # Advanced features (Mic monitoring, Hard app blocking, Admin alerts)
    voice_monitoring_enabled = db.Column(db.Boolean, default=True)
    hard_app_blocking_enabled = db.Column(db.Boolean, default=True)
    admin_alerts_enabled = db.Column(db.Boolean, default=True)
    admin_email = db.Column(db.String(120), default="mentor@university.edu")
    admin_webhook_url = db.Column(db.String(255), nullable=True)
    
    # Study defaults
    default_session_duration = db.Column(db.Integer, default=25)
    default_break_duration = db.Column(db.Integer, default=5)
    deep_focus_restricted_apps = db.Column(db.Text, default="Discord,Steam,Spotify,Telegram,WhatsApp,Netflix,deadshot.io,play.io")
    deep_focus_restricted_urls = db.Column(db.Text, default="youtube.com,twitter.com,x.com,instagram.com,reddit.com,deadshot.io,play.io")
    
    # Privacy
    local_processing_only = db.Column(db.Boolean, default=True)
    store_distraction_logs = db.Column(db.Boolean, default=True)
    quiet_hours_enabled = db.Column(db.Boolean, default=False)
    quiet_hours_start = db.Column(db.String(10), default="22:00")
    quiet_hours_end = db.Column(db.String(10), default="07:00")
    
    updated_at = db.Column(db.DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    def to_dict(self):
        return {
            "theme": self.theme,
            "language": self.language,
            "timezone": self.timezone,
            "webcam_enabled": self.webcam_enabled,
            "active_window_monitoring": self.active_window_monitoring,
            "alert_sound_enabled": self.alert_sound_enabled,
            "alert_cooldown_seconds": self.alert_cooldown_seconds,
            "detection_sensitivity": self.detection_sensitivity,
            "voice_monitoring_enabled": self.voice_monitoring_enabled,
            "hard_app_blocking_enabled": self.hard_app_blocking_enabled,
            "admin_alerts_enabled": self.admin_alerts_enabled,
            "admin_email": self.admin_email or "",
            "admin_webhook_url": self.admin_webhook_url or "",
            "default_session_duration": self.default_session_duration,
            "default_break_duration": self.default_break_duration,
            "deep_focus_restricted_apps": self.deep_focus_restricted_apps,
            "deep_focus_restricted_urls": self.deep_focus_restricted_urls,
            "local_processing_only": self.local_processing_only,
            "store_distraction_logs": self.store_distraction_logs,
            "quiet_hours_enabled": self.quiet_hours_enabled,
            "quiet_hours_start": self.quiet_hours_start,
            "quiet_hours_end": self.quiet_hours_end,
        }


class StudySubject(db.Model):
    __tablename__ = "study_subjects"
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    color = db.Column(db.String(20), default="#4f46e5")
    description = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    
    tasks = db.relationship("StudyTask", backref="subject", cascade="all, delete-orphan")
    sessions = db.relationship("StudySession", backref="subject", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "name": self.name,
            "color": self.color,
            "description": self.description or ""
        }


class StudyTask(db.Model):
    __tablename__ = "study_tasks"
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("study_subjects.id"), nullable=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    priority = db.Column(db.String(20), default="medium")
    estimated_minutes = db.Column(db.Integer, default=30)
    is_completed = db.Column(db.Boolean, default=False)
    due_date = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "subject_id": self.subject_id,
            "subject_name": self.subject.name if self.subject else None,
            "subject_color": self.subject.color if self.subject else None,
            "title": self.title,
            "description": self.description or "",
            "priority": self.priority,
            "estimated_minutes": self.estimated_minutes,
            "is_completed": self.is_completed,
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


class StudySession(db.Model):
    __tablename__ = "study_sessions"
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("study_subjects.id"), nullable=True)
    task_id = db.Column(db.Integer, db.ForeignKey("study_tasks.id"), nullable=True)
    
    session_type = db.Column(db.String(50), default="pomodoro")
    target_duration_minutes = db.Column(db.Integer, default=25)
    actual_duration_seconds = db.Column(db.Integer, default=0)
    break_duration_seconds = db.Column(db.Integer, default=0)
    status = db.Column(db.String(20), default="active")
    
    started_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    ended_at = db.Column(db.DateTime, nullable=True)
    notes = db.Column(db.Text, nullable=True)
    self_reported_focus = db.Column(db.Integer, nullable=True)
    
    # Relationships
    distraction_events = db.relationship("DistractionEvent", backref="session", cascade="all, delete-orphan")
    focus_metrics = db.relationship("FocusMetric", backref="session", cascade="all, delete-orphan")
    breaks = db.relationship("BreakRecord", backref="session", cascade="all, delete-orphan")
    journal_entry = db.relationship("FocusJournal", backref="session", uselist=False)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "subject_id": self.subject_id,
            "subject_name": self.subject.name if self.subject else "General Study",
            "subject_color": self.subject.color if self.subject else "#4f46e5",
            "task_id": self.task_id,
            "session_type": self.session_type,
            "target_duration_minutes": self.target_duration_minutes,
            "actual_duration_seconds": self.actual_duration_seconds,
            "break_duration_seconds": self.break_duration_seconds,
            "status": self.status,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "ended_at": self.ended_at.isoformat() if self.ended_at else None,
            "notes": self.notes or "",
            "self_reported_focus": self.self_reported_focus,
            "distraction_count": len(self.distraction_events) if self.distraction_events else 0
        }


class DistractionEvent(db.Model):
    __tablename__ = "distraction_events"
    
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey("study_sessions.id"), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    duration_seconds = db.Column(db.Integer, default=0)
    indicator_type = db.Column(db.String(80), nullable=False)
    alert_level = db.Column(db.Integer, default=1)
    supporting_signals = db.Column(db.Text, nullable=True)
    confidence = db.Column(db.Float, default=1.0)
    user_acknowledged = db.Column(db.Boolean, default=False)
    user_reason = db.Column(db.String(100), nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "session_id": self.session_id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "duration_seconds": self.duration_seconds,
            "indicator_type": self.indicator_type,
            "alert_level": self.alert_level,
            "supporting_signals": self.supporting_signals or "{}",
            "confidence": self.confidence,
            "user_acknowledged": self.user_acknowledged,
            "user_reason": self.user_reason
        }


class FocusMetric(db.Model):
    __tablename__ = "focus_metrics"
    
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey("study_sessions.id"), nullable=False)
    recorded_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    window_duration_seconds = db.Column(db.Integer, default=30)
    
    face_detected_ratio = db.Column(db.Float, default=1.0)
    gaze_forward_ratio = db.Column(db.Float, default=1.0)
    eyes_open_ratio = db.Column(db.Float, default=1.0)
    dominant_emotion = db.Column(db.String(50), default="neutral")
    emotion_confidence = db.Column(db.Float, default=0.0)
    phone_detected = db.Column(db.Boolean, default=False)
    multiple_people_detected = db.Column(db.Boolean, default=False)
    active_app_category = db.Column(db.String(50), default="STUDY")
    app_switches_count = db.Column(db.Integer, default=0)
    classification_state = db.Column(db.String(50), default="Likely engaged")

    def to_dict(self):
        return {
            "id": self.id,
            "session_id": self.session_id,
            "recorded_at": self.recorded_at.isoformat() if self.recorded_at else None,
            "window_duration_seconds": self.window_duration_seconds,
            "face_detected_ratio": self.face_detected_ratio,
            "gaze_forward_ratio": self.gaze_forward_ratio,
            "eyes_open_ratio": self.eyes_open_ratio,
            "dominant_emotion": self.dominant_emotion,
            "emotion_confidence": self.emotion_confidence,
            "phone_detected": self.phone_detected,
            "multiple_people_detected": self.multiple_people_detected,
            "active_app_category": self.active_app_category,
            "app_switches_count": self.app_switches_count,
            "classification_state": self.classification_state
        }


class ApplicationCategory(db.Model):
    __tablename__ = "application_categories"
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    color = db.Column(db.String(20), default="#6b7280")
    description = db.Column(db.Text, nullable=True)

    rules = db.relationship("ApplicationRule", backref="category", cascade="all, delete-orphan")


class ApplicationRule(db.Model):
    __tablename__ = "application_rules"
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    category_id = db.Column(db.Integer, db.ForeignKey("application_categories.id"), nullable=False)
    process_pattern = db.Column(db.String(120), nullable=False)
    window_title_pattern = db.Column(db.String(255), nullable=True)
    is_whitelisted = db.Column(db.Boolean, default=False)
    is_blacklisted = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "category_name": self.category.name if self.category else "UNKNOWN",
            "process_pattern": self.process_pattern,
            "window_title_pattern": self.window_title_pattern or "",
            "is_whitelisted": self.is_whitelisted,
            "is_blacklisted": self.is_blacklisted
        }


class StudyPlan(db.Model):
    __tablename__ = "study_plans"
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("study_subjects.id"), nullable=True)
    title = db.Column(db.String(200), nullable=False)
    target_date = db.Column(db.DateTime, nullable=True)
    difficulty = db.Column(db.String(20), default="medium")
    available_hours_per_day = db.Column(db.Float, default=2.0)
    status = db.Column(db.String(20), default="active")
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    tasks = db.relationship("StudyPlanTask", backref="plan", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "subject_id": self.subject_id,
            "title": self.title,
            "target_date": self.target_date.isoformat() if self.target_date else None,
            "difficulty": self.difficulty,
            "available_hours_per_day": self.available_hours_per_day,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "tasks": [t.to_dict() for t in self.tasks]
        }


class StudyPlanTask(db.Model):
    __tablename__ = "study_plan_tasks"
    
    id = db.Column(db.Integer, primary_key=True)
    plan_id = db.Column(db.Integer, db.ForeignKey("study_plans.id"), nullable=False)
    chapter_or_topic = db.Column(db.String(200), nullable=False)
    task_type = db.Column(db.String(50), default="learn")
    scheduled_date = db.Column(db.Date, nullable=False)
    duration_minutes = db.Column(db.Integer, default=45)
    order_index = db.Column(db.Integer, default=0)
    is_completed = db.Column(db.Boolean, default=False)
    completed_at = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "plan_id": self.plan_id,
            "chapter_or_topic": self.chapter_or_topic,
            "task_type": self.task_type,
            "scheduled_date": self.scheduled_date.isoformat() if self.scheduled_date else None,
            "duration_minutes": self.duration_minutes,
            "order_index": self.order_index,
            "is_completed": self.is_completed,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None
        }


class BreakRecord(db.Model):
    __tablename__ = "break_records"
    
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey("study_sessions.id"), nullable=False)
    break_type = db.Column(db.String(50), default="short")
    started_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    ended_at = db.Column(db.DateTime, nullable=True)
    duration_seconds = db.Column(db.Integer, default=0)
    completed_activity = db.Column(db.String(100), nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "session_id": self.session_id,
            "break_type": self.break_type,
            "duration_seconds": self.duration_seconds,
            "completed_activity": self.completed_activity or ""
        }


class Achievement(db.Model):
    __tablename__ = "achievements"
    
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), unique=True, nullable=False)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50), default="milestone")
    icon = db.Column(db.String(50), default="award")
    points = db.Column(db.Integer, default=10)

    def to_dict(self):
        return {
            "id": self.id,
            "code": self.code,
            "title": self.title,
            "description": self.description,
            "category": self.category,
            "icon": self.icon,
            "points": self.points
        }


class UserAchievement(db.Model):
    __tablename__ = "user_achievements"
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    achievement_id = db.Column(db.Integer, db.ForeignKey("achievements.id"), nullable=False)
    earned_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    achievement = db.relationship("Achievement")

    def to_dict(self):
        return {
            "id": self.id,
            "achievement_id": self.achievement_id,
            "code": self.achievement.code,
            "title": self.achievement.title,
            "description": self.achievement.description,
            "category": self.achievement.category,
            "icon": self.achievement.icon,
            "earned_at": self.earned_at.isoformat() if self.earned_at else None
        }


class FocusJournal(db.Model):
    __tablename__ = "focus_journals"
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    session_id = db.Column(db.Integer, db.ForeignKey("study_sessions.id"), nullable=True)
    
    entry_date = db.Column(db.Date, default=datetime.date.today)
    what_studied = db.Column(db.Text, nullable=False)
    what_completed = db.Column(db.Text, nullable=True)
    interruptions_faced = db.Column(db.Text, nullable=True)
    focus_rating = db.Column(db.Integer, default=4)
    key_learnings = db.Column(db.Text, nullable=True)
    improvement_goal = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "session_id": self.session_id,
            "entry_date": self.entry_date.isoformat() if self.entry_date else None,
            "what_studied": self.what_studied,
            "what_completed": self.what_completed or "",
            "interruptions_faced": self.interruptions_faced or "",
            "focus_rating": self.focus_rating,
            "key_learnings": self.key_learnings or "",
            "improvement_goal": self.improvement_goal or "",
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


class CoachRecommendation(db.Model):
    __tablename__ = "coach_recommendations"
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    recommendation_type = db.Column(db.String(50), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    action_type = db.Column(db.String(50), nullable=True)
    supporting_evidence = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    is_dismissed = db.Column(db.Boolean, default=False)
    user_accepted = db.Column(db.Boolean, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "recommendation_type": self.recommendation_type,
            "title": self.title,
            "message": self.message,
            "action_type": self.action_type,
            "supporting_evidence": self.supporting_evidence or "",
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "is_dismissed": self.is_dismissed,
            "user_accepted": self.user_accepted
        }


class UserFeedback(db.Model):
    __tablename__ = "user_feedback"
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    recommendation_id = db.Column(db.Integer, db.ForeignKey("coach_recommendations.id"), nullable=True)
    feedback_text = db.Column(db.Text, nullable=False)
    rating = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)


class NotificationHistory(db.Model):
    __tablename__ = "notification_history"
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    notification_type = db.Column(db.String(50), nullable=False)
    title = db.Column(db.String(120), nullable=False)
    body = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "notification_type": self.notification_type,
            "title": self.title,
            "body": self.body,
            "is_read": self.is_read,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


# =========================================================
# NEW MODELS: ADMIN ALERTS & SPEECH / VOICE ANALYSIS
# =========================================================

class AdminAlertLog(db.Model):
    __tablename__ = "admin_alert_logs"
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    session_id = db.Column(db.Integer, db.ForeignKey("study_sessions.id"), nullable=True)
    timestamp = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    alert_type = db.Column(db.String(80), nullable=False) # 'distracting_application', 'voice_distraction', 'prolonged_absence'
    severity = db.Column(db.String(20), default="warning") # 'info', 'warning', 'critical'
    message = db.Column(db.Text, nullable=False)
    admin_notified = db.Column(db.Boolean, default=False)
    is_acknowledged = db.Column(db.Boolean, default=False)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "user_name": self.user.full_name or self.user.username if self.user else "Student",
            "session_id": self.session_id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "alert_type": self.alert_type,
            "severity": self.severity,
            "message": self.message,
            "admin_notified": self.admin_notified,
            "is_acknowledged": self.is_acknowledged
        }


class VoiceAnalysisLog(db.Model):
    __tablename__ = "voice_analysis_logs"
    
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey("study_sessions.id"), nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    transcript = db.Column(db.Text, nullable=False)
    classification = db.Column(db.String(50), default="STUDY_RELATED") # 'STUDY_RELATED', 'DISTRACTION_CONVERSATION', 'CASUAL_CHAT'
    confidence = db.Column(db.Float, default=0.85)
    matched_keywords = db.Column(db.Text, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "session_id": self.session_id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "transcript": self.transcript,
            "classification": self.classification,
            "confidence": self.confidence,
            "matched_keywords": self.matched_keywords or ""
        }
