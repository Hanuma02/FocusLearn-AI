from .models import db, User, UserSettings, ApplicationCategory, ApplicationRule, Achievement

def migrate_schema():
    """
    Safely adds newly defined model columns to an existing SQLite database
    without needing manual migration scripts or dropping tables.
    """
    try:
        with db.engine.connect() as conn:
            # 1. users table migrations
            result = conn.execute(db.text("PRAGMA table_info(users)")).fetchall()
            user_cols = [r[1] for r in result]
            if "is_admin" not in user_cols:
                conn.execute(db.text("ALTER TABLE users ADD COLUMN is_admin BOOLEAN DEFAULT 0"))
                conn.commit()

            # 2. user_settings table migrations
            result = conn.execute(db.text("PRAGMA table_info(user_settings)")).fetchall()
            settings_cols = [r[1] for r in result]
            additions = [
                ("voice_monitoring_enabled", "BOOLEAN DEFAULT 0"),
                ("hard_app_blocking_enabled", "BOOLEAN DEFAULT 1"),
                ("admin_alerts_enabled", "BOOLEAN DEFAULT 1"),
                ("admin_email", "VARCHAR(255)"),
                ("admin_webhook_url", "VARCHAR(512)")
            ]
            for col_name, col_type in additions:
                if col_name not in settings_cols:
                    conn.execute(db.text(f"ALTER TABLE user_settings ADD COLUMN {col_name} {col_type}"))
                    conn.commit()

            # 3. focus_metrics table migrations
            result = conn.execute(db.text("PRAGMA table_info(focus_metrics)")).fetchall()
            metrics_cols = [r[1] for r in result]
            if "dominant_emotion" not in metrics_cols:
                conn.execute(db.text("ALTER TABLE focus_metrics ADD COLUMN dominant_emotion VARCHAR(50) DEFAULT 'neutral'"))
                conn.commit()
            if "emotion_confidence" not in metrics_cols:
                conn.execute(db.text("ALTER TABLE focus_metrics ADD COLUMN emotion_confidence FLOAT DEFAULT 0.0"))
                conn.commit()
    except Exception as e:
        # If in-memory or already up to date, silently continue
        pass

def seed_initial_data():
    migrate_schema()
    # 1. Seed Application Categories
    categories_data = [
        ("STUDY", "#10b981", "Educational tools, IDEs, PDF readers, and learning platforms"),
        ("POTENTIALLY DISTRACTING", "#f59e0b", "Social media, streaming, games, messaging"),
        ("COMMUNICATION", "#3b82f6", "Chat and conferencing tools"),
        ("UTILITY", "#6b7280", "System tools, file managers, calculators"),
        ("UNKNOWN", "#9ca3af", "Unclassified applications")
    ]
    
    cat_map = {}
    for name, color, desc in categories_data:
        cat = ApplicationCategory.query.filter_by(name=name).first()
        if not cat:
            cat = ApplicationCategory(name=name, color=color, description=desc)
            db.session.add(cat)
            db.session.flush()
        cat_map[name] = cat
        
    # 2. Seed Default Application Rules
    default_rules = [
        # Study applications
        ("STUDY", "code.exe", "*Visual Studio Code*", True, False),
        ("STUDY", "devenv.exe", "*Visual Studio*", True, False),
        ("STUDY", "pycharm64.exe", "*PyCharm*", True, False),
        ("STUDY", "idea64.exe", "*IntelliJ*", True, False),
        ("STUDY", "AcroRd32.exe", "*Acrobat Reader*", True, False),
        ("STUDY", "chrome.exe", "*Notion*", True, False),
        ("STUDY", "chrome.exe", "*Coursera*", True, False),
        ("STUDY", "chrome.exe", "*edX*", True, False),
        ("STUDY", "chrome.exe", "*arXiv*", True, False),
        ("STUDY", "chrome.exe", "*Google Scholar*", True, False),
        ("STUDY", "Notion.exe", "*Notion*", True, False),
        ("STUDY", "Obsidian.exe", "*Obsidian*", True, False),
        
        # Potentially Distracting
        ("POTENTIALLY DISTRACTING", "Discord.exe", "*Discord*", False, True),
        ("POTENTIALLY DISTRACTING", "Steam.exe", "*Steam*", False, True),
        ("POTENTIALLY DISTRACTING", "Spotify.exe", "*Spotify*", False, False),
        ("POTENTIALLY DISTRACTING", "Telegram.exe", "*Telegram*", False, True),
        ("POTENTIALLY DISTRACTING", "WhatsApp.exe", "*WhatsApp*", False, True),
        ("POTENTIALLY DISTRACTING", "chrome.exe", "*YouTube*", False, True),
        ("POTENTIALLY DISTRACTING", "chrome.exe", "*Twitter*", False, True),
        ("POTENTIALLY DISTRACTING", "chrome.exe", "*Reddit*", False, True),
        ("POTENTIALLY DISTRACTING", "chrome.exe", "*Instagram*", False, True),
        ("POTENTIALLY DISTRACTING", "chrome.exe", "*Netflix*", False, True),
    ]
    
    for cat_name, proc, title_pattern, is_white, is_black in default_rules:
        existing = ApplicationRule.query.filter_by(process_pattern=proc, window_title_pattern=title_pattern).first()
        if not existing and cat_name in cat_map:
            rule = ApplicationRule(
                category_id=cat_map[cat_name].id,
                process_pattern=proc,
                window_title_pattern=title_pattern,
                is_whitelisted=is_white,
                is_blacklisted=is_black
            )
            db.session.add(rule)
            
    # 3. Seed Achievements
    achievements_data = [
        ("FIRST_SESSION", "First Step", "Completed your very first focus study session.", "milestone", "flag", 10),
        ("FIVE_SESSIONS", "Momentum Builder", "Completed 5 focused study sessions.", "milestone", "zap", 25),
        ("DEEP_DIVE", "Deep Diver", "Completed a session of 45+ minutes with minimal distractions.", "focus", "compass", 30),
        ("CONSISTENT_3", "Habit Former", "Maintained study sessions for 3 consecutive days.", "consistency", "calendar", 40),
        ("WEEKLY_GOAL", "Goal Crusher", "Achieved your weekly study target hours.", "milestone", "trophy", 50),
        ("MINDFUL_REFLECT", "Reflective Scholar", "Recorded 5 entries in the Focus Journal.", "consistency", "book-open", 25),
        ("DISTRACTION_DEFENDER", "Focus Guardian", "Recovered from an interruption and continued studying.", "focus", "shield-check", 20),
    ]
    
    for code, title, desc, cat, icon, pts in achievements_data:
        ach = Achievement.query.filter_by(code=code).first()
        if not ach:
            ach = Achievement(code=code, title=title, description=desc, category=cat, icon=icon, points=pts)
            db.session.add(ach)
            
    db.session.commit()
