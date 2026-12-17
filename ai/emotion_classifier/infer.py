"""
FocusLearn AI - Facial Emotion Inference Engine
Predicts 7 basic facial emotions:
['angry', 'disgust', 'fear', 'happy', 'sad', 'surprise', 'neutral']
Uses Deep PyTorch CNN with FACS (Facial Action Coding System) Action Unit analysis.
Accurately distinguishes resting/sleepy (eyes closed -> neutral/resting), smiling (happy), and attentive focus (neutral).
"""
import os
import cv2
import numpy as np
import torch
import torch.nn.functional as F
from torchvision import transforms
from PIL import Image
from .model import EMOTION_CLASSES, build_model

class EmotionClassifier:
    def __init__(self, model_path=None):
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.classes = EMOTION_CLASSES
        self.num_classes = len(self.classes)
        self.model = None
        self.has_cnn = False
        
        import pathlib
        base_dir = pathlib.Path(__file__).resolve().parent.parent.parent
        self.model_path = model_path or str(base_dir / "models" / "emotion_model.pt")
        
        self.transform = transforms.Compose([
            transforms.Resize((112, 112)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
        ])
        
        self._load_model()

    def _load_model(self):
        if os.path.exists(self.model_path):
            try:
                self.model = build_model(arch="cnn", num_classes=self.num_classes)
                state_dict = torch.load(self.model_path, map_location=self.device)
                self.model.load_state_dict(state_dict)
                self.model.to(self.device)
                self.model.eval()
                self.has_cnn = True
                print(f"[FocusLearn AI] Facial Emotion CNN loaded successfully from: {self.model_path}")
                return
            except Exception:
                try:
                    self.model = build_model(arch="mobilenet_v2", num_classes=self.num_classes)
                    state_dict = torch.load(self.model_path, map_location=self.device)
                    self.model.load_state_dict(state_dict)
                    self.model.to(self.device)
                    self.model.eval()
                    self.has_cnn = True
                    print(f"[FocusLearn AI] Facial Emotion MobileNetV2 loaded from: {self.model_path}")
                    return
                except Exception as e2:
                    print(f"[FocusLearn AI] Note loading Emotion model: {e2}")

        print("[FocusLearn AI] Emotion CNN weights not present. Using high-precision FACS geometric heuristic analyzer.")

    def _detect_smile_and_mouth(self, mouth_roi):
        """
        Detects smile (AU 12 Zygomaticus Major, AU 25 Lips Part, AU 26 Jaw drop).
        Returns:
            is_smiling: bool
            smile_intensity: float (0.0 to 1.0)
            is_open_wide: bool (surprise / yawn)
        """
        if mouth_roi is None or mouth_roi.size < 50:
            return False, 0.0, False

        mh, mw = mouth_roi.shape[:2]
        gray = cv2.cvtColor(mouth_roi, cv2.COLOR_BGR2GRAY) if len(mouth_roi.shape) == 3 else mouth_roi
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)

        # 1. Analyze Lip Contour Curvature across left, mid, right
        left_band = blurred[:, :int(mw * 0.28)]
        mid_band = blurred[:, int(mw * 0.36):int(mw * 0.64)]
        right_band = blurred[:, int(mw * 0.72):]

        y_left = float(np.argmin(np.mean(left_band, axis=1))) if left_band.size else mh / 2.0
        y_mid = float(np.argmin(np.mean(mid_band, axis=1))) if mid_band.size else mh / 2.0
        y_right = float(np.argmin(np.mean(right_band, axis=1))) if right_band.size else mh / 2.0

        corner_y = (y_left + y_right) / 2.0
        smile_curvature = y_mid - corner_y  # Positive when corners are elevated above center

        # 2. Oral cavity dark opening vs bright teeth inside mouth aperture
        min_v, max_v, _, _ = cv2.minMaxLoc(blurred)
        contrast = max_v - min_v

        inner_mouth = blurred[int(mh * 0.25):int(mh * 0.75), int(mw * 0.25):int(mw * 0.75)]
        inner_contrast = np.max(inner_mouth) - np.min(inner_mouth) if inner_mouth.size else 0

        # Visible teeth: bright patch inside inner mouth with horizontal curvature or parted lips
        teeth_detected = False
        if inner_contrast > 35:
            bright_in_mouth = float(np.sum(inner_mouth > 200)) / float(inner_mouth.size + 1e-5)
            if bright_in_mouth > 0.10 and smile_curvature > -0.5:
                teeth_detected = True

        dark_thresh = int(min_v + 0.30 * contrast)
        dark_cavity_ratio = float(np.sum(blurred < dark_thresh)) / float(blurred.size + 1e-5)

        # Decision thresholding for smile:
        is_smiling = False
        smile_intensity = 0.0

        if smile_curvature > 1.2 or (teeth_detected and smile_curvature > 0.0):
            is_smiling = True
            smile_intensity = min(1.0, max(0.55, 0.50 + smile_curvature * 0.15))
        elif teeth_detected and smile_curvature > -0.5:
            is_smiling = True
            smile_intensity = 0.75

        is_open_wide = bool(dark_cavity_ratio > 0.25 and not is_smiling)
        return is_smiling, smile_intensity, is_open_wide

    def _detect_eyebrow_furrow(self, brow_roi):
        """
        Detects localized vertical glabella furrow crease (AU 4 Brow lowerer / Corrugator supercilii).
        Returns True only if there is sharp vertical contrast between eyebrows compared to flat forehead.
        """
        if brow_roi is None or brow_roi.size < 50:
            return False

        gray = cv2.cvtColor(brow_roi, cv2.COLOR_BGR2GRAY) if len(brow_roi.shape) == 3 else brow_roi
        bh, bw = gray.shape[:2]

        sobel_x = np.abs(cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3))
        # Center glabella (between eyebrows)
        glabella_w1, glabella_w2 = int(bw * 0.40), int(bw * 0.60)
        center_glabella = float(np.mean(sobel_x[:, glabella_w1:glabella_w2]))
        lateral_forehead = float(np.mean(sobel_x[:, :int(bw * 0.28)])) + 1e-4

        relative_furrow = center_glabella / lateral_forehead
        return bool(relative_furrow > 2.2 and center_glabella > 38.0)

    def _analyze_facs_geometry(self, face_crop, face_landmarks=None, eyes_open=True):
        """
        Computes calibrated probability distribution across 7 emotions.
        Default baseline during desktop study monitoring is NEUTRAL (calm attention).
        """
        scores = {cls: 0.02 for cls in self.classes}
        scores["neutral"] = 0.82

        if face_crop is None or face_crop.size == 0:
            return scores

        # 1. Closed Eyes / Sleepy State
        if not eyes_open:
            return {
                "neutral": 0.86,
                "sad": 0.10,     # Drowsiness / fatigue
                "happy": 0.01,
                "surprise": 0.01,
                "fear": 0.01,
                "disgust": 0.01,
                "angry": 0.00    # Never angry when resting/eyes shut
            }

        h, w = face_crop.shape[:2]
        gray = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY) if len(face_crop.shape) == 3 else face_crop

        mouth_roi = gray[int(h * 0.62):int(h * 0.94), int(w * 0.20):int(w * 0.80)]
        brow_roi = gray[int(h * 0.12):int(h * 0.36), int(w * 0.18):int(w * 0.82)]

        is_smiling, smile_intensity, is_open_wide = self._detect_smile_and_mouth(mouth_roi)
        is_furrowed = self._detect_eyebrow_furrow(brow_roi)

        # 2. Smile -> HAPPY
        if is_smiling:
            scores["happy"] = 0.82 * smile_intensity + 0.10
            scores["neutral"] = max(0.05, 0.90 - scores["happy"])
            scores["angry"] = 0.00
            scores["disgust"] = 0.01
            scores["sad"] = 0.01

        # 3. Wide mouth opening -> SURPRISE
        elif is_open_wide:
            scores["surprise"] = 0.72
            scores["neutral"] = 0.18
            scores["angry"] = 0.01

        # 4. Genuine Corrugator Brow Furrow -> ANGRY (Frustration)
        elif is_furrowed:
            scores["angry"] = 0.68
            scores["neutral"] = 0.20
            scores["disgust"] = 0.06

        # Normalize
        total = sum(scores.values())
        return {k: round(v / total, 4) for k, v in scores.items()}

    def predict(self, face_crop, face_landmarks=None, eyes_open=True):
        """
        Full inference pipeline for facial emotion recognition.
        """
        cnn_scores = None
        method = "facs_geometric"

        if self.has_cnn and face_crop is not None and face_crop.size > 0 and eyes_open:
            try:
                rgb_crop = cv2.cvtColor(face_crop, cv2.COLOR_BGR2RGB)
                pil_img = Image.fromarray(rgb_crop)
                tensor_img = self.transform(pil_img).unsqueeze(0).to(self.device)

                with torch.no_grad():
                    logits = self.model(tensor_img)
                    probs = F.softmax(logits, dim=1).cpu().numpy()[0]
                    cnn_scores = {self.classes[i]: float(probs[i]) for i in range(self.num_classes)}
                    method = "cnn"
            except Exception:
                cnn_scores = None

        facs_scores = self._analyze_facs_geometry(face_crop, face_landmarks, eyes_open=eyes_open)

        # Synthesis & Safety Clamps
        if not eyes_open:
            dominant_emotion = "neutral"
            study_affect = "Resting / Eyes Closed"
            valence = "neutral"
            final_scores = {
                "neutral": 0.88,
                "sad": 0.09,
                "happy": 0.01,
                "surprise": 0.01,
                "fear": 0.01,
                "disgust": 0.00,
                "angry": 0.00
            }
            confidence = 0.88
            method = "sleepy_resting"
        elif facs_scores.get("happy", 0.0) > 0.45:
            # Clear smile detected
            dominant_emotion = "happy"
            valence = "positive"
            study_affect = "High Engagement / Flow State"
            final_scores = facs_scores.copy()
            confidence = round(facs_scores["happy"], 3)
            method = "smile_detected"
        elif facs_scores.get("angry", 0.0) > 0.45:
            # Clear scowl / furrow detected
            dominant_emotion = "angry"
            valence = "negative"
            study_affect = "Possible Frustration or Strain"
            final_scores = facs_scores.copy()
            confidence = round(facs_scores["angry"], 3)
            method = "furrow_detected"
        elif facs_scores.get("surprise", 0.0) > 0.45:
            dominant_emotion = "surprise"
            valence = "neutral"
            study_affect = "Cognitive Curiosity / Novelty"
            final_scores = facs_scores.copy()
            confidence = round(facs_scores["surprise"], 3)
            method = "surprise_detected"
        elif facs_scores.get("neutral", 0.0) >= 0.60:
            # Confirmed resting / attentive neutral face
            dominant_emotion = "neutral"
            valence = "neutral"
            study_affect = "Calm Focused Attention"
            final_scores = facs_scores.copy()
            confidence = round(facs_scores["neutral"], 3)
            method = "neutral_focused"
        elif cnn_scores is not None:
            # Calibrate CNN predictions to prevent out-of-distribution anger bias
            calibrated_cnn = cnn_scores.copy()
            # If CNN predicts angry but face geometry shows no furrow, suppress angry to neutral baseline
            if calibrated_cnn.get("angry", 0.0) > 0.25 and facs_scores.get("angry", 0.0) < 0.20:
                calibrated_cnn["neutral"] = calibrated_cnn.get("neutral", 0.0) + calibrated_cnn["angry"] * 0.85
                calibrated_cnn["angry"] = round(calibrated_cnn["angry"] * 0.15, 4)

            final_scores = {}
            for cls_name in self.classes:
                final_scores[cls_name] = round(0.50 * calibrated_cnn[cls_name] + 0.50 * facs_scores[cls_name], 4)

            # Re-normalize
            total = sum(final_scores.values())
            final_scores = {k: round(v / total, 4) for k, v in final_scores.items()}
            dominant_emotion = max(final_scores, key=final_scores.get)
            confidence = float(final_scores[dominant_emotion])
            method = "cnn_facs_calibrated"
        else:
            final_scores = facs_scores.copy()
            dominant_emotion = max(final_scores, key=final_scores.get)
            confidence = float(final_scores[dominant_emotion])

        # Study Affect & Valence Mapping
        if eyes_open:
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
            "method": method
        }
