"""
FocusLearn AI - Multimodal Feature Fusion & Distraction Engine
Combines visual signals (eye closure, head orientation, phone, persons) and 
desktop signals (active application category, switching rate) over a 30-second sliding window.
Adheres strictly to scientific explainability without unverified psychological claims.
"""
import time
from collections import deque

class MultimodalFusionEngine:
    def __init__(self, window_size_seconds=30, alert_cooldown_seconds=45):
        self.window_size_seconds = window_size_seconds
        self.alert_cooldown_seconds = alert_cooldown_seconds
        self.sample_history = deque()
        self.last_alert_time = 0
        self.current_alert_level = 0
        
        # Calibration baselines
        self.baseline_ear = 0.22
        self.baseline_yaw = 0.0
        self.baseline_pitch = 0.0

    def calibrate(self, neutral_ear, neutral_yaw, neutral_pitch):
        """
        Calibrate user baseline based on neutral sitting position.
        """
        if neutral_ear and neutral_ear > 0.1:
            self.baseline_ear = neutral_ear
        self.baseline_yaw = neutral_yaw
        self.baseline_pitch = neutral_pitch
        return {
            "calibrated": True,
            "baseline_ear": self.baseline_ear,
            "baseline_yaw": self.baseline_yaw,
            "baseline_pitch": self.baseline_pitch
        }

    def add_sample(self, sample):
        """
        Add a sample to the sliding window.
        """
        now = time.time()
        sample["timestamp"] = now
        self.sample_history.append(sample)
        
        # Purge samples older than sliding window
        while self.sample_history and (now - self.sample_history[0]["timestamp"] > self.window_size_seconds):
            self.sample_history.popleft()

    def evaluate_window(self):
        """
        Evaluates the current sliding window.
        Returns explainable classification:
        - classification_state: 'Likely engaged' | 'Possible distraction' | 'Possible drowsiness' | 'Insufficient evidence'
        - indicator_type: str or None
        - supporting_signals: dict
        - confidence: float
        - alert_required: bool
        - alert_level: int (1: gentle, 2: stronger, 3: record)
        - alert_message: str
        """
        now = time.time()
        n = len(self.sample_history)
        if n < 1:
            return {
                "classification_state": "Insufficient evidence",
                "indicator_type": None,
                "confidence": 0.5,
                "supporting_signals": {"samples_collected": 0},
                "alert_required": False,
                "alert_level": 0,
                "alert_message": ""
            }

        # Check most recent sample for active app
        latest = self.sample_history[-1]

        # 1. Compute summary statistics over the window
        face_count = sum(1 for s in self.sample_history if s.get("face_detected", False))
        face_ratio = face_count / n

        eyes_closed_count = sum(1 for s in self.sample_history if not s.get("eyes_open", True))
        eyes_closed_ratio = eyes_closed_count / n

        looking_away_count = sum(1 for s in self.sample_history if s.get("gaze_direction") in ["looking_left", "looking_right", "looking_down", "looking_up"])
        looking_away_ratio = looking_away_count / n

        phone_detected_count = sum(1 for s in self.sample_history if s.get("phone_detected", False))
        phone_ratio = phone_detected_count / n

        distracting_app_count = sum(1 for s in self.sample_history if s.get("active_app_category") == "POTENTIALLY DISTRACTING" or s.get("is_blacklisted", False))
        distracting_app_ratio = distracting_app_count / n

        switches_count = sum(1 for s in self.sample_history if s.get("is_app_switch", False))

        # Check consecutive sustained eye closure (drowsiness pattern: eyes closed > 3.5s)
        consecutive_closed_sec = 0
        max_consecutive_closed_sec = 0
        last_t = None
        for s in self.sample_history:
            if not s.get("eyes_open", True):
                if last_t is not None:
                    consecutive_closed_sec += (s["timestamp"] - last_t)
                else:
                    consecutive_closed_sec = 0.5
                max_consecutive_closed_sec = max(max_consecutive_closed_sec, consecutive_closed_sec)
            else:
                consecutive_closed_sec = 0
            last_t = s["timestamp"]

        # 2. Decision Logic based on temporal persistence & weighted fusion
        state = "Likely engaged"
        indicator_type = None
        confidence = 0.88
        alert_msg = ""
        is_alert = False

        # Check if user is actively in FocusLearn website or an approved study application
        is_in_study_app = (
            latest.get("is_focuslearn", False) or
            latest.get("active_app_category") == "STUDY" or
            any(k in (latest.get("window_title", "")).lower() for k in ["focuslearn", "127.0.0.1:5000", "localhost:5000"])
        ) and not latest.get("is_blacklisted", False)

        # RULE 1: Immediate Distracting / Blacklisted Application (e.g. WhatsApp, Deadshot, Steam, Discord)
        is_restricted_active = latest.get("is_blacklisted", False) or (latest.get("active_app_category") == "POTENTIALLY DISTRACTING" and not is_in_study_app)
        if is_restricted_active:
            state = "Possible distraction"
            indicator_type = "distracting_application"
            confidence = 0.95
            proc = latest.get("process_name", "Application")
            title = latest.get("window_title", "")
            app_id = proc if not title else f"{proc} ({title[:25]}...)" if len(title) > 25 else f"{proc} ({title})"
            alert_msg = f"Distraction Warning: Restricted application active [{app_id}]. Return to your study session!"
            is_alert = True

        # RULE 2: Possible Drowsiness (Sustained eye closure > 3.5s or eyes closed ratio > 0.40)
        elif face_ratio > 0.4 and (max_consecutive_closed_sec >= 3.5 or eyes_closed_ratio >= 0.45):
            state = "Possible drowsiness"
            indicator_type = "sustained_eye_closure"
            confidence = min(0.95, 0.70 + (max_consecutive_closed_sec / 10.0))
            alert_msg = "Sustained eye closure observed. Would you like to take a 5-minute restorative break?"
            is_alert = True

        # RULE 3: Smartphone Distraction (Phone detected + gaze looking down > 30% of window)
        elif phone_ratio >= 0.30 and looking_away_ratio >= 0.25:
            state = "Possible distraction"
            indicator_type = "phone_distraction"
            confidence = 0.85
            alert_msg = "Smartphone presence and downward gaze detected. Consider moving your phone away."
            is_alert = True

        # RULE 4: Prolonged Looking Away (> 60% of window while face present)
        elif face_ratio > 0.4 and looking_away_ratio >= 0.60:
            state = "Possible distraction"
            indicator_type = "prolonged_looking_away"
            confidence = round(0.70 + (looking_away_ratio * 0.2), 2)
            alert_msg = "Your attention appears to have shifted away from the study screen."
            is_alert = True

        # RULE 5: Frequent Application Switching away from study (> 5 switches in 30 seconds when not in study app)
        elif switches_count >= 5 and not is_in_study_app:
            state = "Possible distraction"
            indicator_type = "frequent_switching"
            confidence = 0.80
            alert_msg = "Frequent window switching detected away from study materials. Try Deep Focus Mode to lock your workspace."
            is_alert = True

        # 3. Alert Cooldown and Escalation Engine
        alert_level = 0
        if is_alert:
            time_since_last = now - self.last_alert_time
            # Fast, immediate alerts for active blacklisted/distracting apps (Deadshot, games, social media)
            effective_cooldown = 8.0 if indicator_type == "distracting_application" else self.alert_cooldown_seconds
            if time_since_last >= effective_cooldown:
                self.current_alert_level = 1
                alert_level = 1
                self.last_alert_time = now
            elif time_since_last >= 10.0 and self.current_alert_level == 1:
                # Persistent distraction -> Level 2 escalation
                self.current_alert_level = 2
                alert_level = 2
                self.last_alert_time = now
            else:
                # Under cooldown; state is still updated, but alert popup is throttled
                alert_level = 0
                is_alert = False

        supporting_signals = {
            "face_ratio": round(face_ratio, 2),
            "eyes_closed_ratio": round(eyes_closed_ratio, 2),
            "looking_away_ratio": round(looking_away_ratio, 2),
            "phone_ratio": round(phone_ratio, 2),
            "distracting_app_ratio": round(distracting_app_ratio, 2),
            "switches_count": switches_count,
            "max_consecutive_closed_sec": round(max_consecutive_closed_sec, 1),
            "active_process": latest.get("process_name", "unknown"),
            "active_title": latest.get("window_title", ""),
            "active_category": latest.get("active_app_category", "UNKNOWN")
        }

        return {
            "classification_state": state,
            "indicator_type": indicator_type,
            "supporting_signals": supporting_signals,
            "confidence": round(confidence, 2),
            "alert_required": is_alert,
            "alert_level": alert_level,
            "alert_message": alert_msg
        }
