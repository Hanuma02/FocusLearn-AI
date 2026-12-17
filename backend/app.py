import os
from pathlib import Path
from flask import Flask, send_from_directory, jsonify
from flask_cors import CORS
from .config import Config, BASE_DIR
from .database.models import db
from .database.init_db import seed_initial_data

# Import blueprints
from .routes.auth import auth_bp
from .routes.dashboard import dashboard_bp
from .routes.sessions import sessions_bp
from .routes.monitoring import monitoring_bp
from .routes.planner import planner_bp
from .routes.coach import coach_bp
from .routes.focus import focus_bp
from .routes.analytics import analytics_bp
from .routes.journal import journal_bp
from .routes.achievements import achievements_bp
from .routes.rag import rag_bp
from .routes.voice import voice_bp
from .routes.admin import admin_bp

def create_app(config_class=Config):
    frontend_dir = BASE_DIR / "frontend"
    app = Flask(
        __name__, 
        static_folder=str(frontend_dir),
        static_url_path=""
    )
    app.config.from_object(config_class)

    # Initialize CORS
    CORS(app, supports_credentials=True)

    # Initialize Database
    db.init_app(app)

    # Register Blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(sessions_bp)
    app.register_blueprint(monitoring_bp)
    app.register_blueprint(planner_bp)
    app.register_blueprint(coach_bp)
    app.register_blueprint(focus_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(journal_bp)
    app.register_blueprint(achievements_bp)
    app.register_blueprint(rag_bp)
    app.register_blueprint(voice_bp)
    app.register_blueprint(admin_bp)

    # Initialize DB tables & seed initial data within app context
    with app.app_context():
        # Ensure database directory exists
        db_path = BASE_DIR / "backend" / "database"
        db_path.mkdir(parents=True, exist_ok=True)
        db.create_all()
        seed_initial_data()

    # Serve Frontend Single Page App / Static pages
    @app.route("/")
    def index():
        return send_from_directory(frontend_dir, "index.html")

    @app.route("/<path:path>")
    def static_proxy(path):
        file_path = frontend_dir / path
        if file_path.exists() and file_path.is_file():
            return send_from_directory(frontend_dir, path)
        return send_from_directory(frontend_dir, "index.html")

    # Error Handlers
    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"success": False, "error": "Resource not found"}), 404

    @app.errorhandler(500)
    def internal_error(e):
        return jsonify({"success": False, "error": "Internal server error"}), 500

    return app

if __name__ == "__main__":
    app = create_app()
    app.run(host="127.0.0.1", port=5000, debug=True)
