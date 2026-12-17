"""
FocusLearn AI - Modular Production Inference Package
Exports singleton instances of real trained model evaluators:
- model_loader: Hardware & checkpoint management (RTX 4050 GPU / CPU fallback)
- eye_classifier: MobileNetV2 trained on MRL Eye Dataset (Open/Closed)
- emotion_classifier: MobileNetV2 trained on FER-2013 (7 emotions)
- audio_classifier: AudioNet 5-fold ensemble trained on ESC-50 (50 classes)
- object_detector: YOLOv8n detector (phone, person, laptop, book)
- head_pose_estimator: MediaPipe FaceMesh + SolvePnP continuous 3D head pose
"""
from .model_loader import model_loader, ModelLoader
from .eye_inference import eye_classifier, EyeClassifier
from .emotion_inference import emotion_classifier, EmotionClassifier
from .audio_inference import audio_classifier, AudioClassifier
from .object_inference import object_detector, ObjectDetector
from .head_pose import head_pose_estimator, HeadPoseEstimator

__all__ = [
    "model_loader",
    "ModelLoader",
    "eye_classifier",
    "EyeClassifier",
    "emotion_classifier",
    "EmotionClassifier",
    "audio_classifier",
    "AudioClassifier",
    "object_detector",
    "ObjectDetector",
    "head_pose_estimator",
    "HeadPoseEstimator",
]
