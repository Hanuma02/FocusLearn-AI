# FocusLearn AI
### Intelligent Student Focus, Engagement Monitoring & Productivity System

FocusLearn AI is a commercial-grade student productivity and cognitive focus system combining privacy-conscious computer vision, desktop application monitoring, multimodal feature fusion, adaptive session scheduling, and supportive AI coaching.

Designed with a restrained, functional aesthetic inspired by tools like **Linear**, **Notion**, and **Todoist**, FocusLearn AI replaces generic dashboards and artificial concentration scores with explainable observations and actionable recovery workflows.

---

## Key Features & Modules

1. **Overview Dashboard**: High-density view of daily study duration, weekly study distribution, pending tasks, recent sessions, and active focus recommendations.
2. **Study Sessions & Adaptive Timer**: Configurable Pomodoro and custom sprints, session pause/resume, notes logging, and self-reported focus quality (1–5).
3. **AI Optical Monitoring**: In-memory webcam video analysis using MediaPipe Face Mesh, MobileNetV2 eye-state classifier, and YOLOv8 phone/person presence detection.
4. **Active Desktop Application Monitoring**: Windows background tracking of active executables, categorized into `STUDY`, `POTENTIALLY DISTRACTING`, `COMMUNICATION`, and `UTILITY` with customizable whitelist and blacklist rules.
5. **Multimodal Feature Fusion Engine**: 30-second temporal sliding-window analysis combining gaze orientation, blink dynamics (EAR), phone presence, and application switching into explainable classifications (`Likely engaged`, `Possible distraction`, `Possible drowsiness`, `Insufficient evidence`).
6. **Focus Recovery Coach**: Proactive, non-judgmental intervention dialogue offering cognitive deconstruction, gentle realignment, or restorative pauses upon detected interruptions.
7. **Deep Focus Mode**: Distraction-reduction full-screen mode with emergency exit controls and application restriction enforcement.
8. **Intelligent Study Planner**: Multi-day schedule generator breaking subjects into learn, practice, spaced revision, and assessment tasks.
9. **Personal Analytics & Reports**: Data visualizations built with Chart.js covering study duration trends, subject distribution, and distraction categories.
10. **Focus Journal**: Post-study reflections capturing key takeaways, obstacles faced, and personal growth targets.
11. **Meaningful Achievements & Streaks**: Habit-tracking badges rewarding genuine progress and consistency without punitive mechanics.
12. **Settings & Privacy Controls**: Strict local processing guarantees, detection sensitivity calibration, quiet hours, JSON data export, and complete account deletion.

---

## Technology Stack

- **Frontend**: HTML5, Modern CSS3 (Linear/Notion design system, Light & Dark modes), Vanilla ES6 JavaScript, Chart.js, Lucide Icons.
- **Backend**: Python 3.12, Flask, Flask-CORS, SQLAlchemy ORM, SQLite (PostgreSQL migration-ready).
- **Artificial Intelligence & Computer Vision**:
  - `torch` & `torchvision`: MobileNetV2 eye state classifier architecture.
  - `opencv-python-headless`: Fast face and eye localization via Haar cascades and coordinate geometry.
  - `mediapipe`: Facial mesh analysis and 3D head pose estimation via solvePnP.
  - `ultralytics` (YOLOv8): Real-time smartphone (class 67) and multi-person (class 0) presence detection.
- **Desktop Packaging**: Electron for Windows native window management and deep focus containment.

---

## Directory Structure

```
FocusLearnAI/
├── frontend/
│   ├── css/
│   │   ├── main.css              # Layout, themes, typography
│   │   └── components.css        # Cards, buttons, tables, modals
│   ├── js/
│   │   ├── api.js                # Unified authenticated API client
│   │   ├── app.js                # Core controller, router, theme
│   │   ├── dashboard.js          # Metrics & weekly charts
│   │   ├── session.js            # Timer & session management
│   │   ├── monitoring.js         # Webcam canvas & live indicators
│   │   ├── coach.js              # Recovery coach & guidance
│   │   ├── planner.js            # Study plan generator & checklist
│   │   ├── analytics.js          # Chart.js reports
│   │   ├── journal.js            # Daily study reflections
│   │   ├── achievements.js       # Streaks & habit badges
│   │   └── settings.js           # Preferences & data export
│   └── index.html                # Semantic single-page UI
│
├── backend/
│   ├── app.py                    # Flask application factory
│   ├── config.py                 # Configuration settings
│   ├── database/
│   │   ├── models.py             # 18+ SQLAlchemy normalized models
│   │   └── init_db.py            # Initial seed data & categories
│   ├── routes/
│   │   ├── auth.py               # Authentication & profiles
│   │   ├── dashboard.py          # Dashboard endpoints
│   │   ├── sessions.py           # Session lifecycle & tasks
│   │   ├── monitoring.py         # Frame analysis & app rules
│   │   ├── planner.py            # Study schedules
│   │   ├── coach.py              # Recovery guidance
│   │   ├── focus.py              # Adaptive duration & breaks
│   │   ├── analytics.py          # Trend analytics
│   │   ├── journal.py            # Journal reflections
│   │   ├── achievements.py       # Badges & streaks
│   │   └── rag.py                # Optional study assistant
│   ├── services/
│   │   ├── vision_service.py     # Perception orchestrator
│   │   ├── planner_service.py    # Rule-based scheduler
│   │   └── focus_engine.py       # Fusion & recommendation engine
│   └── utils/
│       └── auth.py               # Authentication decorators
│
├── ai/
│   ├── eye_classifier/           # MobileNetV2 architecture & training
│   ├── face_analysis/            # MediaPipe & head-pose tracker
│   ├── object_detection/         # YOLOv8 phone/person detector
│   ├── screen_monitoring/        # Desktop window & process tracker
│   └── feature_fusion/           # 30-second sliding-window fusion
│
├── desktop/
│   └── electron/                 # Windows desktop container
├── models/                       # Local model weights & cascades
├── datasets/                     # Dataset documentation & guidelines
├── tests/
│   └── test_core.py              # Automated test suite
├── requirements.txt
├── .env.example
├── README.md
└── run.py                        # Entry point runner
```

---

## Installation & Quick Start

### 1. Prerequisites
- Python 3.10+ (tested on Python 3.12)
- Node.js & npm (for Electron desktop packaging)

### 2. Install Python Dependencies
```bash
python -m pip install -r requirements.txt
```

### 3. Run the Web Application
```bash
python run.py
```
Open your browser and navigate to:
```
http://127.0.0.1:5000
```
*Note: A "Quick Demo Account" button is available on the login screen for instant demonstration and testing without typing credentials.*

### 4. Run the Electron Desktop Application (Optional)
```bash
cd desktop/electron
npm install
npm start
```

---

## Running Automated Tests

Run the complete test suite:
```bash
python -m unittest tests/test_core.py
```

---

## Privacy & Ethical Guarantees

- **No Video Storage**: Camera frames are processed strictly in-memory and immediately discarded.
- **Explicit Consent**: Optical monitoring activates only when the user explicitly clicks "Enable Camera". The system remains 100% useful without webcam monitoring.
- **No Mind-Reading**: FocusLearn AI never generates fabricated "concentration percentages" or mental state claims. All feedback is grounded in observable physical indicators (eye closure, gaze orientation, active application).
- **Data Ownership**: Users can export their entire focus history as JSON or permanently wipe their account and records at any time.
