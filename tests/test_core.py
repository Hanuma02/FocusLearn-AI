"""
FocusLearn AI - Comprehensive Test Suite
Tests authentication, database operations, session tracking, planner, coach, and multimodal fusion.
"""
import os
import unittest
import json
import time

# Ensure test database configuration
os.environ["SECRET_KEY"] = "test-secret-key-12345"
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from backend.app import create_app
from backend.database.models import db, User, UserSettings, StudySession, StudySubject, StudyTask, StudyPlan, Achievement
from ai.feature_fusion.multimodal_fusion import MultimodalFusionEngine
from backend.services.planner_service import StudyPlannerService
from backend.services.focus_engine import FocusEngine
from ai.speech_analysis.voice_analyzer import voice_analyzer
from ai.screen_monitoring.window_blocker import DesktopAppBlocker

class FocusLearnTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
        self.client = self.app.test_client()
        
        with self.app.app_context():
            db.create_all()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    def test_user_registration_and_login(self):
        # 1. Register valid user
        res = self.client.post("/api/register", json={
            "full_name": "Test Student",
            "email": "student@test.edu",
            "username": "teststudent",
            "password": "secretpassword"
        })
        self.assertEqual(res.status_code, 201)
        data = res.get_json()
        self.assertTrue(data["success"])
        self.assertIn("token", data)

        # 2. Duplicate registration should fail
        dup = self.client.post("/api/register", json={
            "email": "student@test.edu",
            "username": "teststudent2",
            "password": "secretpassword"
        })
        self.assertEqual(dup.status_code, 409)

        # 3. Login with correct credentials
        login_res = self.client.post("/api/login", json={
            "email_or_username": "student@test.edu",
            "password": "secretpassword"
        })
        self.assertEqual(login_res.status_code, 200)
        self.assertTrue(login_res.get_json()["success"])

        # 4. Login with incorrect password
        bad_login = self.client.post("/api/login", json={
            "email_or_username": "student@test.edu",
            "password": "wrongpassword"
        })
        self.assertEqual(bad_login.status_code, 401)

    def test_study_session_lifecycle(self):
        # Register user
        reg = self.client.post("/api/register", json={
            "full_name": "Study Student",
            "email": "study@test.edu",
            "username": "studystudent",
            "password": "password123"
        })
        token = reg.get_json()["token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Start session
        start_res = self.client.post("/api/sessions/start", json={
            "session_type": "pomodoro",
            "target_duration_minutes": 25
        }, headers=headers)
        self.assertEqual(start_res.status_code, 201)
        sess_id = start_res.get_json()["session"]["id"]

        # Pause session
        pause_res = self.client.post(f"/api/sessions/{sess_id}/pause", json={
            "actual_duration_seconds": 600
        }, headers=headers)
        self.assertEqual(pause_res.status_code, 200)
        self.assertEqual(pause_res.get_json()["session"]["status"], "paused")

        # Record distraction event
        dist_res = self.client.post(f"/api/sessions/{sess_id}/distractions", json={
            "indicator_type": "looking_away",
            "alert_level": 1,
            "duration_seconds": 6,
            "confidence": 0.88
        }, headers=headers)
        self.assertEqual(dist_res.status_code, 201)

        # End session
        end_res = self.client.post(f"/api/sessions/{sess_id}/end", json={
            "actual_duration_seconds": 1500,
            "notes": "Covered dynamic programming base cases",
            "self_reported_focus": 5
        }, headers=headers)
        self.assertEqual(end_res.status_code, 200)
        self.assertEqual(end_res.get_json()["session"]["status"], "completed")

        # History should contain completed session
        hist_res = self.client.get("/api/sessions/history", headers=headers)
        self.assertEqual(len(hist_res.get_json()["sessions"]), 1)

    def test_study_planner_generation(self):
        plan = StudyPlannerService.generate_plan(
            subject_id=None,
            title="Algorithm Analysis",
            chapters_or_topics=["Divide and Conquer", "Greedy Approaches", "Dynamic Programming"],
            difficulty="hard",
            available_hours=3.0,
            include_revision=True
        )
        self.assertIn("generated_tasks", plan)
        tasks = plan["generated_tasks"]
        self.assertTrue(len(tasks) >= 6) # At least learn + practice for each topic + revision

    def test_focus_recovery_coach_guidance(self):
        tired_guidance = FocusEngine.get_coach_recovery_guidance("I feel tired")
        self.assertEqual(tired_guidance["action"], "smart_break")

        think_guidance = FocusEngine.get_coach_recovery_guidance("I was thinking about the problem")
        self.assertEqual(think_guidance["action"], "continue_uninterrupted")

    def test_multimodal_fusion_engine_rules(self):
        engine = MultimodalFusionEngine(window_size_seconds=30, alert_cooldown_seconds=10)

        # Case A: Normal engaged study
        for _ in range(8):
            engine.add_sample({
                "face_detected": True,
                "gaze_direction": "forward",
                "eyes_open": True,
                "phone_detected": False,
                "multiple_persons": False,
                "active_app_category": "STUDY",
                "is_app_switch": False
            })
            time.sleep(0.01)

        eval_res = engine.evaluate_window()
        self.assertEqual(eval_res["classification_state"], "Likely engaged")
        self.assertFalse(eval_res["alert_required"])

        # Case B: Drowsiness (Sustained eye closure)
        engine_drowsy = MultimodalFusionEngine(window_size_seconds=30, alert_cooldown_seconds=0)
        for _ in range(8):
            engine_drowsy.add_sample({
                "face_detected": True,
                "gaze_direction": "forward",
                "eyes_open": False, # Eyes closed
                "phone_detected": False,
                "multiple_persons": False,
                "active_app_category": "STUDY",
                "is_app_switch": False
            })
            time.sleep(0.01)

        drowsy_res = engine_drowsy.evaluate_window()
        self.assertEqual(drowsy_res["classification_state"], "Possible drowsiness")
        self.assertEqual(drowsy_res["indicator_type"], "sustained_eye_closure")
        self.assertTrue(drowsy_res["alert_required"])

    def test_voice_focus_analysis(self):
        # 1. Academic speech analysis
        acad_text = "Let us solve the differential equation and analyze the algorithm complexity."
        acad_res = voice_analyzer.analyze_transcript(acad_text)
        self.assertEqual(acad_res["classification"], "STUDY_RELATED")
        self.assertFalse(acad_res["is_distraction"])
        self.assertTrue(len(acad_res["study_matches"]) > 0)

        # 2. Distraction / gaming speech analysis
        dist_text = "Let's play games on Discord and watch anime movies after dinner"
        dist_res = voice_analyzer.analyze_transcript(dist_text)
        self.assertEqual(dist_res["classification"], "DISTRACTION_CONVERSATION")
        self.assertTrue(dist_res["is_distraction"])
        self.assertTrue(len(dist_res["distraction_matches"]) > 0)

        # 3. Voice API endpoint
        reg = self.client.post("/api/register", json={
            "full_name": "Voice Student",
            "email": "voice@test.edu",
            "username": "voicestudent",
            "password": "password123"
        })
        token = reg.get_json()["token"]
        headers = {"Authorization": f"Bearer {token}"}

        api_res = self.client.post("/api/voice/analyze", json={
            "transcript": dist_text
        }, headers=headers)
        self.assertEqual(api_res.status_code, 200)
        json_data = api_res.get_json()
        self.assertTrue(json_data["success"])
        self.assertTrue(json_data["is_distraction"])

    def test_admin_alerts_and_stats(self):
        reg = self.client.post("/api/register", json={
            "full_name": "Admin Student",
            "email": "adminstudent@test.edu",
            "username": "adminstudent",
            "password": "password123"
        })
        token = reg.get_json()["token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 1. Send test admin alert
        test_res = self.client.post("/api/admin/alerts/test", json={
            "message": "Testing supervisor alert notification",
            "severity": "medium"
        }, headers=headers)
        self.assertEqual(test_res.status_code, 200)
        alert_id = test_res.get_json()["alert"]["id"]

        # 2. Query admin alerts
        alerts_res = self.client.get("/api/admin/alerts", headers=headers)
        self.assertEqual(alerts_res.status_code, 200)
        alerts_list = alerts_res.get_json()["alerts"]
        self.assertTrue(len(alerts_list) >= 1)

        # 3. Acknowledge alert
        ack_res = self.client.post(f"/api/admin/alerts/{alert_id}/acknowledge", headers=headers)
        self.assertEqual(ack_res.status_code, 200)
        self.assertTrue(ack_res.get_json()["alert"]["is_acknowledged"])

        # 4. Check admin stats
        stats_res = self.client.get("/api/admin/stats", headers=headers)
        self.assertEqual(stats_res.status_code, 200)
        self.assertTrue(stats_res.get_json()["stats"]["total_alerts"] >= 1)

    def test_desktop_app_blocker_detection(self):
        # Verify app blocker recognizes blacklisted processes
        is_blocked = DesktopAppBlocker.is_process_restricted(
            process_name="whatsapp.exe",
            window_title="WhatsApp Web - Chats",
            restricted_list=["whatsapp.exe", "discord.exe", "steam.exe"]
        )
        self.assertTrue(is_blocked)

        # Whitelisted or study process should not be blocked
        is_study_blocked = DesktopAppBlocker.is_process_restricted(
            process_name="code.exe",
            window_title="FocusLearn AI - Visual Studio Code",
            restricted_list=["whatsapp.exe", "discord.exe", "steam.exe"]
        )
        self.assertFalse(is_study_blocked)

if __name__ == "__main__":
    unittest.main()
