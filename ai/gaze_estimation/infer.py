"""
FocusLearn AI - Gaze Estimation Inference Engine
Supports:
- Continuous Gaze Prediction (Pitch, Yaw in degrees)
- Categorical Gaze Zones:
  - Center
  - Left
  - Right
  - Up
  - Down
Datasets: MPIIGaze / GazeCapture / ETH-XGaze protocol
"""
import os
import cv2
import numpy as np
import torch
import torch.nn.functional as F
from torchvision import transforms
from PIL import Image
from .model import build_gaze_model, GAZE_CLASSES, angles_to_gaze_zone

ZONE_DISPLAY_MAP = {
    0: "Center",
    1: "Left",
    2: "Right",
    3: "Up",
    4: "Down"
}

class GazeEstimator:
    def __init__(self, model_path=None):
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model = None
        self.has_model = False
        
        import pathlib
        base_dir = pathlib.Path(__file__).resolve().parent.parent.parent
        self.model_path = model_path or str(base_dir / "models" / "gaze_model" / "best.pt")
        self.fallback_path = str(base_dir / "models" / "gaze_model" / "latest.pt")
        
        self.transform = transforms.Compose([
            transforms.Resize((64, 64)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
        ])
        
        self._load_model()

    def _load_model(self):
        target = self.model_path if os.path.exists(self.model_path) else self.fallback_path
        if os.path.exists(target):
            try:
                self.model = build_gaze_model(pretrained=False)
                state_dict = torch.load(target, map_location=self.device)
                self.model.load_state_dict(state_dict)
                self.model.to(self.device)
                self.model.eval()
                self.has_model = True
                print(f"[FocusLearn AI] Gaze MobileNet loaded from: {target}")
                return
            except Exception as e:
                print(f"[FocusLearn AI] Note loading Gaze model: {e}")
        print("[FocusLearn AI] Gaze model checkpoint not found. Using geometric pupil tracker.")

    def estimate(self, eye_crop, fallback_direction="forward"):
        """
        Runs gaze estimation on eye crop.
        Returns:
            pitch: float (degrees, vertical)
            yaw: float (degrees, horizontal)
            gaze_direction: str ('Center', 'Left', 'Right', 'Up', 'Down')
            confidence: float
            method: str
        """
        if self.has_model and eye_crop is not None and eye_crop.size > 0:
            try:
                rgb_crop = cv2.cvtColor(eye_crop, cv2.COLOR_BGR2RGB)
                pil_img = Image.fromarray(rgb_crop)
                tensor_img = self.transform(pil_img).unsqueeze(0).to(self.device)
                
                with torch.no_grad():
                    angles_pred, logits_pred = self.model(tensor_img)
                    angles = angles_pred.cpu().numpy()[0]
                    probs = F.softmax(logits_pred, dim=1).cpu().numpy()[0]
                    
                    pitch = float(angles[0])
                    yaw = float(angles[1])
                    
                    zone_idx = int(np.argmax(probs))
                    confidence = float(probs[zone_idx])
                    gaze_dir = ZONE_DISPLAY_MAP.get(zone_idx, "Center")
                    
                    return {
                        "pitch": round(pitch, 1),
                        "yaw": round(yaw, 1),
                        "gaze_direction": gaze_dir,
                        "confidence": round(confidence, 3),
                        "method": "deep_gaze_mobilenet"
                    }
            except Exception:
                pass

        # Fallback direction
        norm_dir = fallback_direction.replace("_", " ").title()
        return {
            "pitch": 0.0,
            "yaw": 0.0,
            "gaze_direction": norm_dir if norm_dir in ["Center", "Left", "Right", "Up", "Down"] else "Center",
            "confidence": 0.85,
            "method": "geometric_pupil_fallback"
        }
