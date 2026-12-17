import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "focuslearn-ai-super-secret-key-2026-production")
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL", 
        f"sqlite:///{BASE_DIR / 'backend' / 'database' / 'focuslearn.db'}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # AI Engine Paths
    MODELS_DIR = BASE_DIR / "models"
    DATASETS_DIR = BASE_DIR / "datasets"
    EYE_MODEL_PATH = MODELS_DIR / "eye_state_model.keras"
    YOLO_MODEL_PATH = MODELS_DIR / "yolov8n.pt"
    
    # Monitoring & Calibration Defaults
    DEFAULT_SLIDING_WINDOW_SEC = 30
    DEFAULT_ALERT_COOLDOWN_SEC = 60
    DEFAULT_EAR_THRESHOLD = 0.22 # Eye Aspect Ratio threshold
    DEFAULT_HEAD_POSE_THRESHOLD = 25 # Degrees (pitch/yaw)
    
    # Application rules
    APP_POLL_INTERVAL_SEC = 2.0
