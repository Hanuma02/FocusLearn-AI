"""
FocusLearn AI - Integrated Vision & Desktop Monitoring Service
Orchestrates FaceMesh HeadPose, MobileNetV2 Eye Classifier, MobileNetV2 Emotion,
YOLOv8n Object Detection, 5-Fold AudioNet Ensemble, WindowTracker, 
DesktopAppBlocker, and MultimodalFusionEngine.
"""
import base64
import time
import numpy as np
import cv2

from inference import (
    model_loader,
    eye_classifier,
    emotion_classifier,
    audio_classifier,
    object_detector,
    head_pose_estimator
)
from ai.face_analysis.mediapipe_tracker import FaceMeshTracker
from ai.screen_monitoring.window_tracker import WindowTracker
from ai.screen_monitoring.window_blocker import app_blocker
from ai.feature_fusion.multimodal_fusion import MultimodalFusionEngine

class GazeEstimatorStub:
    """Postponed MPIIGaze estimation stub."""
    def __init__(self):
        self.has_model = False
    def estimate(self, eye_crop=None, fallback_direction="forward"):
        return {"gaze_direction": fallback_direction, "confidence": 0.50}

class VisionPipelineService:
    def __init__(self):
        # Dedicated production inference modules
        self.eye_classifier = eye_classifier
        self.emotion_classifier = emotion_classifier
        self.audio_classifier = audio_classifier
        self.yolo_detector = object_detector
        self.head_pose_estimator = head_pose_estimator
        self.gaze_estimator = GazeEstimatorStub()
        
        # Backward compatibility properties
        self.eye_classifier.has_cnn = self.eye_classifier.has_model
        self.emotion_classifier.has_cnn = self.emotion_classifier.has_model
        self.head_pose_estimator.has_model = True

        # Secondary tracking / facial geometry helper
        self.face_tracker = FaceMeshTracker()

        # Desktop activity & application blocking
        self.window_tracker = WindowTracker()
        self.app_blocker = app_blocker

        # Per-user fusion engines
        self.fusion_engines = {}

    def get_fusion_engine(self, user_id):
        if user_id not in self.fusion_engines:
            self.fusion_engines[user_id] = MultimodalFusionEngine()
        return self.fusion_engines[user_id]

    def decode_frame(self, base64_str):
        if not base64_str:
            return None
        if "," in base64_str:
            base64_str = base64_str.split(",")[1]
        try:
            img_bytes = base64.b64decode(base64_str)
            nparr = np.frombuffer(img_bytes, np.uint8)
            frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            return frame
        except Exception:
            return None

    def process_monitoring_frame(self, user_id, base64_frame=None, active_session_id=None, rules=None, is_deep_focus=False):
        """
        Analyzes a single observation event.
        Combines visual signals, desktop active application, and active app blocking during Deep Focus.
        """
        engine = self.get_fusion_engine(user_id)

        # 1. Desktop window activity
        win_info = self.window_tracker.get_active_window()
        category, is_blacklisted = self.window_tracker.categorize(
            win_info["process_name"], win_info["window_title"], rules=rules
        )

        # 2. Hard App Blocking: Strictly active ONLY while a Deep Focus sprint is running
        self.app_blocker.set_deep_focus_active(is_deep_focus)
        block_result = {"was_blocked": False}
        if is_deep_focus:
            block_result = self.app_blocker.block_if_restricted(strict_deep_focus=True)

        # 3. Visual analysis using newly integrated models
        face_detected = False
        gaze_direction = "forward"
        head_pose = {"pitch": 0.0, "yaw": 0.0, "roll": 0.0, "orientation": "No Face"}
        eyes_open = True
        is_blink = False
        blink_count = 0
        closed_duration = 0.0
        ear_avg = None
        phone_detected = False
        phone_conf = 0.0
        multiple_persons = False
        boxes = []
        detected_counts = {}
        face_box = None
        emotion = {
            "dominant_emotion": "neutral",
            "confidence": 0.50,
            "scores": {c: (0.80 if c == "neutral" else 0.033) for c in self.emotion_classifier.classes},
            "valence": "neutral",
            "study_affect": "Searching for face...",
            "model_active": False
        }

        if base64_frame:
            try:
                frame = self.decode_frame(base64_frame)
                if frame is not None and frame.size > 0:
                    # A. Head Pose Estimation (MediaPipe FaceMesh + SolvePnP)
                    pose_res = self.head_pose_estimator.estimate(frame, user_id=user_id)
                    face_detected = pose_res["face_detected"]

                    if face_detected:
                        head_pose = {
                            "pitch": pose_res["pitch"],
                            "yaw": pose_res["yaw"],
                            "roll": pose_res["roll"],
                            "orientation": pose_res["orientation"]
                        }
                        gaze_direction = pose_res["orientation"].lower().replace(" ", "_")
                        face_box = pose_res["face_box"]
                        face_crop = pose_res["face_crop"]
                        left_eye = pose_res["left_eye_crop"]
                        right_eye = pose_res["right_eye_crop"]

                        # Fallback for crops if needed
                        if left_eye is None or right_eye is None:
                            tracker_res = self.face_tracker.process_frame(frame)
                            if left_eye is None: left_eye = tracker_res.get("left_eye_crop")
                            if right_eye is None: right_eye = tracker_res.get("right_eye_crop")
                            if face_crop is None: face_crop = tracker_res.get("face_crop")

                        # B. Eye-State Classification (MobileNetV2 on MRL Dataset)
                        eye_eval = self.eye_classifier.evaluate_both_eyes(left_eye, right_eye, user_id=user_id)
                        eyes_open = eye_eval["eyes_open"]
                        is_blink = eye_eval["is_blink"]
                        blink_count = eye_eval["blink_count"]
                        closed_duration = eye_eval["closed_duration"]

                        # C. Facial Emotion Recognition (MobileNetV2 on FER-2013)
                        emotion = self.emotion_classifier.predict(
                            face_crop,
                            eyes_open=eyes_open,
                            user_id=user_id
                        )
                    else:
                        head_pose = {"pitch": 0.0, "yaw": 0.0, "roll": 0.0, "orientation": "No Face Detected"}
                        gaze_direction = "no_face"
                        emotion["study_affect"] = "No face in view"

                    # D. Object Detection (YOLOv8n COCO Detector)
                    yolo_res = self.yolo_detector.detect(frame)
                    phone_detected = yolo_res.get("phone_detected", False)
                    phone_conf = yolo_res.get("phone_confidence", 0.0)
                    multiple_persons = yolo_res.get("multiple_persons", False)
                    boxes = yolo_res.get("boxes", [])
                    detected_counts = yolo_res.get("detected_counts", {})

            except Exception as e:
                print(f"[FocusLearn AI] Frame processing error: {e}")

        # 4. Add sample to multimodal temporal window
        sample = {
            "face_detected": face_detected,
            "gaze_direction": gaze_direction,
            "head_pose": head_pose,
            "eyes_open": eyes_open,
            "is_blink": is_blink,
            "blink_count": blink_count,
            "closed_duration": closed_duration,
            "ear_value": ear_avg,
            "phone_detected": phone_detected,
            "multiple_persons": multiple_persons,
            "emotion": emotion.get("dominant_emotion", "neutral"),
            "emotion_valence": emotion.get("valence", "neutral"),
            "active_app_category": category,
            "is_blacklisted": is_blacklisted,
            "is_focuslearn": win_info.get("is_focuslearn", False),
            "process_name": win_info["process_name"],
            "window_title": win_info["window_title"],
            "is_app_switch": win_info["is_switch"]
        }
        engine.add_sample(sample)

        # 5. Evaluate sliding window
        evaluation = engine.evaluate_window()

        # If an app was blocked, reflect in evaluation alert
        if block_result.get("was_blocked"):
            evaluation["alert_required"] = True
            evaluation["alert_level"] = 2
            evaluation["alert_message"] = block_result["reason"]

        return {
            "timestamp": time.time(),
            "visual": {
                "face_detected": face_detected,
                "face_box": face_box,
                "gaze_direction": gaze_direction,
                "head_pose": head_pose,
                "eyes_open": eyes_open,
                "is_blink": is_blink,
                "blink_count": blink_count,
                "closed_duration": closed_duration,
                "ear_value": ear_avg,
                "emotion": emotion,
                "phone_detected": phone_detected,
                "phone_confidence": phone_conf,
                "multiple_persons": multiple_persons,
                "detected_counts": detected_counts,
                "boxes": boxes
            },
            "desktop": {
                "process_name": win_info["process_name"],
                "window_title": win_info["window_title"],
                "category": category,
                "is_blacklisted": is_blacklisted,
                "is_switch": win_info["is_switch"],
                "switches_in_30s": win_info["switches_in_30s"],
                "app_blocked": block_result.get("was_blocked", False)
            },
            "evaluation": evaluation
        }

vision_service = VisionPipelineService()
