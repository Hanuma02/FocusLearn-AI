"""
FocusLearn AI - Eye State Inference Engine
Powered by MobileNetV2 trained on MRL Eye Dataset (84,898 images, 98.32% val acc).
Includes temporal hysteresis debouncing, blink counter, and closure duration tracking.
"""
import time
import cv2
import numpy as np
import torch
import torch.nn.functional as F
from torchvision import transforms
from PIL import Image

from .model_loader import model_loader

class EyeClassifier:
    def __init__(self):
        self.device = model_loader.get_device()
        self.model, self.metadata = model_loader.load_eye_model()
        self.has_model = self.model is not None

        # Exact training preprocessing: RGB, Resize(224, 224), ImageNet Normalize
        self.transform = transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
        ])

        # Per-user temporal state tracking for blinks and hysteresis
        self.user_states = {}

    def _get_user_state(self, user_id):
        if user_id not in self.user_states:
            self.user_states[user_id] = {
                "closed_streak": 0,
                "open_streak": 0,
                "is_eyes_open": True,
                "time_first_closed": None,
                "blink_count": 0,
                "is_blink": False,
                "ema_prob_open": 0.95,
                "closed_duration": 0.0
            }
        return self.user_states[user_id]

    def predict_crop(self, eye_crop):
        """
        Infers a single eye crop (BGR numpy array).
        Returns:
            is_open: bool
            confidence: float
            prob_open: float
            prob_closed: float
        """
        if eye_crop is None or eye_crop.size == 0 or not self.has_model:
            return {
                "is_open": True,
                "confidence": 0.50,
                "prob_open": 0.50,
                "prob_closed": 0.50
            }

        try:
            rgb_crop = cv2.cvtColor(eye_crop, cv2.COLOR_BGR2RGB)
            pil_img = Image.fromarray(rgb_crop)
            tensor_img = self.transform(pil_img).unsqueeze(0).to(self.device)

            with torch.inference_mode():
                logits = self.model(tensor_img)
                probs = F.softmax(logits, dim=1).cpu().numpy()[0]
                # In MRL Eye Dataset: index 0 = Closed (label_0), index 1 = Open (label_1)
                p_closed = float(probs[0])
                p_open = float(probs[1])

            is_open = p_open >= 0.50
            confidence = p_open if is_open else p_closed

            return {
                "is_open": bool(is_open),
                "confidence": round(float(confidence), 3),
                "prob_open": round(float(p_open), 3),
                "prob_closed": round(float(p_closed), 3)
            }
        except Exception as e:
            return {
                "is_open": True,
                "confidence": 0.50,
                "prob_open": 0.50,
                "prob_closed": 0.50,
                "error": str(e)
            }

    def evaluate_both_eyes(self, left_eye_crop, right_eye_crop, user_id=None):
        """
        Synthesizes predictions from both eyes with temporal debouncing & blink detection.
        Prevents rapid flickering during normal involuntary blinks.
        """
        left_res = self.predict_crop(left_eye_crop)
        right_res = self.predict_crop(right_eye_crop)

        left_prob_open = left_res["prob_open"]
        right_prob_open = right_res["prob_open"]
        avg_prob_open = (left_prob_open + right_prob_open) / 2.0

        # Frame-level raw closure determination:
        # Both eyes closed, OR one strongly closed and the other not clearly open
        instant_closed = False
        if not left_res["is_open"] and not right_res["is_open"]:
            instant_closed = True
        elif not left_res["is_open"] and left_prob_open < 0.20 and right_prob_open < 0.45:
            instant_closed = True
        elif not right_res["is_open"] and right_prob_open < 0.20 and left_prob_open < 0.45:
            instant_closed = True

        state = self._get_user_state(user_id or "default")
        now = time.time()
        state["is_blink"] = False

        # EMA of open probability
        state["ema_prob_open"] = 0.60 * state["ema_prob_open"] + 0.40 * avg_prob_open

        if instant_closed:
            state["closed_streak"] += 1
            state["open_streak"] = 0
            if state["time_first_closed"] is None:
                state["time_first_closed"] = now
            state["closed_duration"] = round(now - state["time_first_closed"], 2)

            # Hysteresis rule:
            # 1 closed frame (~333ms): normal physiological blink -> keep is_eyes_open = True
            # >= 2 consecutive closed frames (>= 400ms): genuine closure (resting/drowsy) -> False
            if state["closed_streak"] >= 2:
                state["is_eyes_open"] = False
            else:
                state["is_blink"] = True
        else:
            if state["closed_streak"] == 1:
                # 1-frame blink completed and reopened
                state["blink_count"] += 1
                state["is_blink"] = True

            state["open_streak"] += 1
            state["closed_streak"] = 0
            state["time_first_closed"] = None
            state["closed_duration"] = 0.0

            # Instantaneous recovery to Open on first confident open detection
            if state["open_streak"] >= 1 and (avg_prob_open >= 0.45 or state["open_streak"] >= 2):
                state["is_eyes_open"] = True

        confidence = round(max(state["ema_prob_open"], 1.0 - state["ema_prob_open"]), 3)

        return {
            "eyes_open": state["is_eyes_open"],
            "confidence": confidence,
            "prob_open": round(state["ema_prob_open"], 3),
            "is_blink": state["is_blink"],
            "blink_count": state["blink_count"],
            "closed_streak": state["closed_streak"],
            "closed_duration": state["closed_duration"],
            "left_eye": left_res,
            "right_eye": right_res
        }

eye_classifier = EyeClassifier()
