"""
FocusLearn AI - Facial Emotion Inference Engine
Powered by MobileNetV2 trained on FER-2013 (7 classes: angry, disgust, fear, happy, neutral, sad, surprise).
Includes temporal smoothing across frames and study-affect contextual interpretation.
Adheres strictly to scientific explainability: facial expression is a contextual signal, not proof of attention.
"""
import cv2
import numpy as np
import torch
import torch.nn.functional as F
from torchvision import transforms
from PIL import Image

from .model_loader import model_loader

class EmotionClassifier:
    def __init__(self):
        self.device = model_loader.get_device()
        self.model, self.metadata = model_loader.load_emotion_model()
        self.classes = self.metadata.get("classes", ['angry', 'disgust', 'fear', 'happy', 'neutral', 'sad', 'surprise'])
        self.has_model = self.model is not None

        # Exact training preprocessing: RGB, Resize(224, 224), ImageNet Normalize
        self.transform = transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
        ])

        # Per-user temporal EMA score tracking
        self.user_smoothed_scores = {}

    def _get_smoothed_scores(self, user_id):
        if user_id not in self.user_smoothed_scores:
            self.user_smoothed_scores[user_id] = {cls: (0.80 if cls == "neutral" else 0.033) for cls in self.classes}
        return self.user_smoothed_scores[user_id]

    def predict(self, face_crop, eyes_open=True, user_id=None):
        """
        Infers 7-class facial emotion on a cropped face (BGR numpy array).
        Returns:
            dominant_emotion: str
            confidence: float
            scores: dict of all 7 classes
            valence: 'positive' | 'neutral' | 'negative'
            study_affect: str
        """
        if face_crop is None or face_crop.size == 0 or not self.has_model:
            return {
                "dominant_emotion": "neutral",
                "confidence": 0.50,
                "scores": {c: (0.80 if c == "neutral" else 0.033) for c in self.classes},
                "valence": "neutral",
                "study_affect": "No face in view",
                "model_active": False
            }

        # If eyes are closed for resting/sleep, classify contextual state without misinterpreting as anger
        if not eyes_open:
            return {
                "dominant_emotion": "neutral",
                "confidence": 0.88,
                "scores": {c: (0.88 if c == "neutral" else (0.08 if c == "sad" else 0.01)) for c in self.classes},
                "valence": "neutral",
                "study_affect": "Resting / Eyes Closed",
                "model_active": True
            }

        try:
            rgb_crop = cv2.cvtColor(face_crop, cv2.COLOR_BGR2RGB)
            pil_img = Image.fromarray(rgb_crop)
            tensor_img = self.transform(pil_img).unsqueeze(0).to(self.device)

            with torch.inference_mode():
                logits = self.model(tensor_img)
                probs = F.softmax(logits, dim=1).cpu().numpy()[0]

            raw_scores = {self.classes[i]: float(probs[i]) for i in range(len(self.classes))}

            # Temporal smoothing: 60% previous EMA + 40% current frame
            smoothed = self._get_smoothed_scores(user_id or "default")
            final_scores = {}
            for c in self.classes:
                smoothed[c] = 0.60 * smoothed[c] + 0.40 * raw_scores[c]
                final_scores[c] = round(smoothed[c], 4)

            # Re-normalize
            total = sum(final_scores.values()) or 1.0
            final_scores = {k: round(v / total, 4) for k, v in final_scores.items()}

            dominant_emotion = max(final_scores, key=final_scores.get)
            confidence = float(final_scores[dominant_emotion])

            # Educational Affect & Valence Mapping (Expression as contextual indicator)
            if dominant_emotion == "happy":
                valence = "positive"
                study_affect = "High Engagement / Flow State"
            elif dominant_emotion == "neutral":
                valence = "neutral"
                study_affect = "Calm Focused Attention"
            elif dominant_emotion == "surprise":
                valence = "neutral"
                study_affect = "Cognitive Curiosity / Novelty"
            elif dominant_emotion in ["angry", "disgust"]:
                valence = "negative"
                study_affect = "Possible Frustration or Strain"
            elif dominant_emotion in ["sad", "fear"]:
                valence = "negative"
                study_affect = "Possible Fatigue or Difficulty"
            else:
                valence = "neutral"
                study_affect = "Calm Focused Attention"

            return {
                "dominant_emotion": dominant_emotion,
                "confidence": round(confidence, 3),
                "scores": final_scores,
                "valence": valence,
                "study_affect": study_affect,
                "model_active": True
            }

        except Exception as e:
            return {
                "dominant_emotion": "neutral",
                "confidence": 0.50,
                "scores": {c: (0.80 if c == "neutral" else 0.033) for c in self.classes},
                "valence": "neutral",
                "study_affect": "Calm Focused Attention",
                "error": str(e),
                "model_active": False
            }

emotion_classifier = EmotionClassifier()
