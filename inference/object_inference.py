"""
FocusLearn AI - Object Detection Inference Engine
Powered by YOLOv8n detector.
Detects classroom & study objects, prioritizing mobile phones, laptops, books, and multiple persons.
"""
from pathlib import Path
import numpy as np

from .model_loader import model_loader

# COCO Class mapping for relevant study environment objects
STUDY_OBJECTS_MAP = {
    67: "cell_phone",
    0:  "person",
    63: "laptop",
    73: "book",
    39: "bottle"
}

class ObjectDetector:
    def __init__(self, confidence_threshold=0.35, phone_priority_threshold=0.30):
        self.model = model_loader.load_yolo_model()
        self.has_model = self.model is not None
        self.conf_threshold = confidence_threshold
        self.phone_threshold = phone_priority_threshold

    def detect(self, frame):
        """
        Runs object detection on a BGR webcam frame.
        Returns:
            phone_detected: bool
            phone_confidence: float
            multiple_persons: bool
            person_count: int
            detected_counts: dict
            boxes: list of dicts {box, class, confidence}
        """
        if not self.has_model or frame is None or frame.size == 0:
            return {
                "phone_detected": False,
                "phone_confidence": 0.0,
                "multiple_persons": False,
                "person_count": 0,
                "detected_counts": {},
                "boxes": [],
                "model_active": False
            }

        try:
            # Predict with Ultralytics YOLO
            results = self.model.predict(
                frame,
                conf=min(self.conf_threshold, self.phone_threshold),
                verbose=False,
                device=model_loader.get_device()
            )

            phone_detected = False
            phone_confidence = 0.0
            person_count = 0
            detected_counts = {}
            filtered_boxes = []

            if results and len(results) > 0:
                boxes_obj = results[0].boxes
                for box in boxes_obj:
                    cls_id = int(box.cls[0].item())
                    conf = float(box.conf[0].item())

                    # Check for phone
                    if cls_id == 67: # cell phone
                        if conf >= self.phone_threshold:
                            phone_detected = True
                            phone_confidence = max(phone_confidence, conf)
                            detected_counts["cell_phone"] = detected_counts.get("cell_phone", 0) + 1
                            x1, y1, x2, y2 = [int(v) for v in box.xyxy[0].tolist()]
                            filtered_boxes.append({
                                "class": "cell_phone",
                                "confidence": round(conf, 2),
                                "box": [x1, y1, x2 - x1, y2 - y1]
                            })
                    elif cls_id == 0: # person
                        if conf >= self.conf_threshold:
                            person_count += 1
                            detected_counts["person"] = person_count
                            x1, y1, x2, y2 = [int(v) for v in box.xyxy[0].tolist()]
                            filtered_boxes.append({
                                "class": "person",
                                "confidence": round(conf, 2),
                                "box": [x1, y1, x2 - x1, y2 - y1]
                            })
                    elif cls_id in STUDY_OBJECTS_MAP:
                        if conf >= self.conf_threshold:
                            name = STUDY_OBJECTS_MAP[cls_id]
                            detected_counts[name] = detected_counts.get(name, 0) + 1
                            x1, y1, x2, y2 = [int(v) for v in box.xyxy[0].tolist()]
                            filtered_boxes.append({
                                "class": name,
                                "confidence": round(conf, 2),
                                "box": [x1, y1, x2 - x1, y2 - y1]
                            })

            multiple_persons = person_count > 1

            return {
                "phone_detected": phone_detected,
                "phone_confidence": round(phone_confidence, 2),
                "multiple_persons": multiple_persons,
                "person_count": person_count,
                "detected_counts": detected_counts,
                "boxes": filtered_boxes,
                "model_active": True
            }

        except Exception as e:
            return {
                "phone_detected": False,
                "phone_confidence": 0.0,
                "multiple_persons": False,
                "person_count": 0,
                "detected_counts": {},
                "boxes": [],
                "error": str(e),
                "model_active": False
            }

object_detector = ObjectDetector()
