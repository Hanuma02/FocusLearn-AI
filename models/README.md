# FocusLearn AI - Model Repository & Management

This directory stores deep learning model weights and computer vision cascade files used by FocusLearn AI.

## Supported Models

1. **Eye State Classifier (Binary: Open / Closed)**
   - Target format: `models/eye_state_model.keras` or `models/eye_state_model.pt`
   - Architecture: MobileNetV2 with fine-tuned classification head (Linear(64) -> Dropout(0.2) -> Linear(2)).
   - Default heuristic fallback: Scientific Eye Aspect Ratio (EAR) based on 6 landmark points (Soukupová and Cech, 2016). When a custom trained model file is placed in this directory, FocusLearn AI automatically detects and uses it without modifying the web frontend.

2. **Object Detection (YOLOv8)**
   - Pretrained weights: `models/yolov8n.pt`
   - Detects:
     - `cell_phone` (COCO Class 67): Smartphone presence.
     - `person` (COCO Class 0): Multiple persons presence in the study environment.

3. **Facial Feature Extraction**
   - `haarcascade_frontalface_default.xml` & `haarcascade_eye.xml`: Local cascades for offline face bounding and eye crop extraction.
   - MediaPipe FaceMesh / Tasks Vision integration for 3D head pose estimation.
