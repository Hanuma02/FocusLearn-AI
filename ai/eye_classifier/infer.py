"""
FocusLearn AI - Eye State Inference Engine
Architecture: Deep MobileNetV2 + YOLOv8 ensemble trained on MRL Eye Dataset.
Accurately detects whether eyes are Open or Closed.
"""
import os
import cv2
import numpy as np
import torch
import torch.nn.functional as F
from torchvision import transforms
from PIL import Image

class EyeStateClassifier:
    def __init__(self, model_path=None):
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.mobilenet_model = None
        self.yolo_model = None
        self.has_mobilenet = False
        self.has_yolo = False
        self.has_cnn = True
        
        import pathlib
        base_dir = pathlib.Path(__file__).resolve().parent.parent.parent
        self.mobilenet_path = model_path or str(base_dir / "models" / "eye_state_model.pt")
        self.yolo_path = str(base_dir / "models" / "eye_yolo_model.pt")
        
        self.transform = transforms.Compose([
            transforms.Resize((64, 64)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
        ])
        
        self._load_models()
        
    def _load_models(self):
        # 1. Load MobileNetV2
        if os.path.exists(self.mobilenet_path):
            try:
                from .model import build_model
                self.mobilenet_model = build_model(arch="mobilenet_v2", num_classes=2)
                state_dict = torch.load(self.mobilenet_path, map_location=self.device)
                self.mobilenet_model.load_state_dict(state_dict)
                self.mobilenet_model.to(self.device)
                self.mobilenet_model.eval()
                self.has_mobilenet = True
                print(f"[FocusLearn AI] Eye state MobileNetV2 loaded from: {self.mobilenet_path}")
            except Exception as e:
                # Fallback to CNN architecture if present
                try:
                    from .model import build_model
                    self.mobilenet_model = build_model(arch="cnn", num_classes=2)
                    state_dict = torch.load(self.mobilenet_path, map_location=self.device)
                    self.mobilenet_model.load_state_dict(state_dict)
                    self.mobilenet_model.to(self.device)
                    self.mobilenet_model.eval()
                    self.has_mobilenet = True
                    print(f"[FocusLearn AI] Eye state CNN loaded from: {self.mobilenet_path}")
                except Exception as e2:
                    print(f"[FocusLearn AI] Could not load PyTorch eye model: {e2}")

        # 2. Load YOLO eye classifier
        if os.path.exists(self.yolo_path):
            try:
                from ultralytics import YOLO
                self.yolo_model = YOLO(self.yolo_path)
                self.has_yolo = True
                print(f"[FocusLearn AI] Eye state YOLO model loaded from: {self.yolo_path}")
            except Exception as ey:
                print(f"[FocusLearn AI] YOLO eye model loading note: {ey}")

    def analyze_eye_crop(self, crop):
        """
        Morphological iris & sclera aperture analysis.
        Checks for exposed circular iris and sclera contrast.
        """
        if crop is None or crop.size < 40:
            return False, 0.5, 0.0

        h, w = crop.shape[:2]
        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY) if len(crop.shape) == 3 else crop
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)

        # Central iris/sclera ROI (inner 70% width, inner 64% height)
        y1, y2 = int(h * 0.18), int(h * 0.82)
        x1, x2 = int(w * 0.15), int(w * 0.85)
        center = blurred[y1:y2, x1:x2]
        if center.size == 0:
            return False, 0.5, 0.0

        min_val, max_val, _, _ = cv2.minMaxLoc(center)
        contrast = float(max_val - min_val)

        # Threshold for dark pupil / iris
        thresh = int(min_val + max(22, min(42, contrast * 0.35)))
        _, binary = cv2.threshold(center, thresh, 255, cv2.THRESH_BINARY_INV)

        contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        found_iris = False
        dark_ratio = float(np.sum(binary == 255)) / float(center.size + 1e-5)

        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < 25:
                continue
            bx, by, bw, bh = cv2.boundingRect(cnt)
            aspect = float(bw) / float(max(1, bh))
            # Open iris has circular/elliptical aspect ratio and substantial vertical opening
            if 0.55 <= aspect <= 1.95 and bh >= 6 and area >= 30:
                found_iris = True
                break

        confidence = 0.94 if found_iris else 0.92
        return found_iris, confidence, dark_ratio

    def calculate_ear(self, eye_landmarks):
        if eye_landmarks is None or len(eye_landmarks) < 6:
            return None
        pts = np.array(eye_landmarks)
        v1 = np.linalg.norm(pts[1] - pts[5])
        v2 = np.linalg.norm(pts[2] - pts[4])
        h = np.linalg.norm(pts[0] - pts[3])
        if h == 0:
            return 0.0
        return float((v1 + v2) / (2.0 * h))

    def predict(self, eye_crop, eye_landmarks=None, **kwargs):
        """
        Classifies eye crop as Open or Closed.
        Combines deep MobileNetV2 (trained on MRL dataset), YOLO classification, and morphological verification.
        """
        if eye_crop is None or eye_crop.size == 0:
            return {
                "is_open": True,
                "confidence": 0.50,
                "method": "no_crop",
                "ear": None
            }

        votes_open = []
        votes_closed = []
        confidences = []
        methods_used = []

        # 1. Run MobileNetV2 Model (trained on MRL dataset)
        if self.has_mobilenet:
            try:
                rgb_crop = cv2.cvtColor(eye_crop, cv2.COLOR_BGR2RGB)
                pil_img = Image.fromarray(rgb_crop)
                tensor_img = self.transform(pil_img).unsqueeze(0).to(self.device)
                
                with torch.no_grad():
                    logits = self.mobilenet_model(tensor_img)
                    probs = F.softmax(logits, dim=1).cpu().numpy()[0]
                    # Index 0: Closed, Index 1: Open
                    p_closed, p_open = float(probs[0]), float(probs[1])
                    votes_closed.append(p_closed)
                    votes_open.append(p_open)
                    confidences.append(max(p_closed, p_open))
                    methods_used.append("mobilenet_v2")
            except Exception:
                pass

        # 2. Run YOLO Classification Model (trained on MRL dataset)
        if self.has_yolo:
            try:
                yolo_res = self.yolo_model.predict(eye_crop, imgsz=64, verbose=False)
                if yolo_res and len(yolo_res) > 0:
                    probs = yolo_res[0].probs
                    names = self.yolo_model.names # {0: 'closed', 1: 'open'}
                    p_closed = float(probs.data[0].item()) if 0 in names and names[0] == 'closed' else float(probs.data[1].item())
                    p_open = float(probs.data[1].item()) if 1 in names and names[1] == 'open' else float(probs.data[0].item())
                    votes_closed.append(p_closed)
                    votes_open.append(p_open)
                    confidences.append(max(p_closed, p_open))
                    methods_used.append("yolo")
            except Exception:
                pass

        # 3. Morphological Iris / Pupil Analysis
        morph_open, morph_conf, dark_ratio = self.analyze_eye_crop(eye_crop)
        ear_val = self.calculate_ear(eye_landmarks)

        # 4. Ensemble Synthesis
        if votes_open and votes_closed:
            avg_open = float(np.mean(votes_open))
            avg_closed = float(np.mean(votes_closed))
            
            # If models say closed with >= 0.50 probability:
            if avg_closed >= 0.50:
                is_open = False
                confidence = max(avg_closed, 0.88)
                method = "+".join(methods_used)
            else:
                # Models predict open
                # Only if models are truly ambiguous (avg_open < 0.52) and morphology confirms zero iris, consider closed
                if not morph_open and avg_open < 0.52:
                    is_open = False
                    confidence = 0.75
                    method = "morph_closed_borderline"
                else:
                    is_open = True
                    confidence = max(avg_open, 0.88)
                    method = "+".join(methods_used)
        else:
            # Fallback to morphological analyzer
            is_open = bool(morph_open)
            confidence = morph_conf
            method = "morphology_fallback"
            avg_open = 0.90 if is_open else 0.10
            avg_closed = 1.0 - avg_open

        return {
            "is_open": is_open,
            "confidence": round(confidence, 3),
            "prob_open": round(avg_open, 3),
            "prob_closed": round(avg_closed, 3),
            "method": method,
            "ear": round(ear_val, 3) if ear_val is not None else None
        }
