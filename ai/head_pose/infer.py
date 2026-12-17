"""
FocusLearn AI - Head Pose Inference Engine
Estimates Yaw, Pitch, Roll (continuous) and maps to categorical orientation:
- Facing Forward
- Looking Left
- Looking Right
- Looking Up
- Looking Down
"""
import os
import cv2
import numpy as np
import torch
import torch.nn.functional as F
from torchvision import transforms
from PIL import Image
from .model import build_head_pose_model, ORIENTATION_CLASSES, angles_to_orientation_label

ORIENTATION_DISPLAY_MAP = {
    0: "Facing Forward",
    1: "Looking Left",
    2: "Looking Right",
    3: "Looking Up",
    4: "Looking Down"
}

class HeadPoseEstimator:
    def __init__(self, model_path=None):
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model = None
        self.has_model = False
        
        import pathlib
        base_dir = pathlib.Path(__file__).resolve().parent.parent.parent
        self.model_path = model_path or str(base_dir / "models" / "head_pose_model" / "best.pt")
        self.fallback_path = str(base_dir / "models" / "head_pose_model" / "latest.pt")
        
        self.transform = transforms.Compose([
            transforms.Resize((112, 112)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
        ])
        
        self._load_model()

    def _load_model(self):
        target = self.model_path if os.path.exists(self.model_path) else self.fallback_path
        if os.path.exists(target):
            try:
                self.model = build_head_pose_model(pretrained=False)
                state_dict = torch.load(target, map_location=self.device)
                self.model.load_state_dict(state_dict)
                self.model.to(self.device)
                self.model.eval()
                self.has_model = True
                print(f"[FocusLearn AI] Head Pose MobileNet loaded from: {target}")
                return
            except Exception as e:
                print(f"[FocusLearn AI] Note loading Head Pose model: {e}")
        print("[FocusLearn AI] Head Pose model checkpoint not found. Using geometric fallback.")

    def estimate(self, face_crop, fallback_yaw=0.0, fallback_pitch=0.0, fallback_roll=0.0):
        """
        Runs head pose estimation on face crop.
        Returns:
            yaw: float (degrees)
            pitch: float (degrees)
            roll: float (degrees)
            orientation: str
            confidence: float
            method: str
        """
        if self.has_model and face_crop is not None and face_crop.size > 0:
            try:
                rgb_crop = cv2.cvtColor(face_crop, cv2.COLOR_BGR2RGB)
                pil_img = Image.fromarray(rgb_crop)
                tensor_img = self.transform(pil_img).unsqueeze(0).to(self.device)
                
                with torch.no_grad():
                    angles_pred, logits_pred = self.model(tensor_img)
                    angles = angles_pred.cpu().numpy()[0]
                    probs = F.softmax(logits_pred, dim=1).cpu().numpy()[0]
                    
                    yaw = float(angles[0])
                    pitch = float(angles[1])
                    roll = float(angles[2])
                    
                    cls_idx = int(np.argmax(probs))
                    confidence = float(probs[cls_idx])
                    orientation = ORIENTATION_DISPLAY_MAP.get(cls_idx, "Facing Forward")
                    
                    return {
                        "yaw": round(yaw, 1),
                        "pitch": round(pitch, 1),
                        "roll": round(roll, 1),
                        "orientation": orientation,
                        "confidence": round(confidence, 3),
                        "method": "deep_head_pose_mobilenet"
                    }
            except Exception:
                pass

        # Geometric landmark fallback
        cls_idx = angles_to_orientation_label(fallback_yaw, fallback_pitch)
        orientation = ORIENTATION_DISPLAY_MAP.get(cls_idx, "Facing Forward")
        return {
            "yaw": round(float(fallback_yaw), 1),
            "pitch": round(float(fallback_pitch), 1),
            "roll": round(float(fallback_roll), 1),
            "orientation": orientation,
            "confidence": 0.85,
            "method": "geometric_face_pose"
        }
