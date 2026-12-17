"""
FocusLearn AI - YOLOv8 Object Detection Pipeline
Detects cell phone and additional person presence.
"""
import os
import cv2

class YOLOv8Detector:
    def __init__(self, model_path="models/yolov8n.pt", conf_threshold=0.45):
        self.model_path = model_path
        self.conf_threshold = conf_threshold
        self.model = None
        self._init_yolo()

    def _init_yolo(self):
        try:
            from ultralytics import YOLO
            custom_path = "models/object_detection/best.pt"
            if os.path.exists(custom_path):
                self.model = YOLO(custom_path)
                print(f"[FocusLearn AI] YOLOv8 Classroom Object model loaded from: {custom_path}")
            elif os.path.exists(self.model_path):
                self.model = YOLO(self.model_path)
                print(f"[FocusLearn AI] YOLOv8 model loaded from: {self.model_path}")
            else:
                self.model = YOLO("yolov8n.pt")
                print("[FocusLearn AI] YOLOv8 model loaded successfully.")
        except Exception as e:
            print(f"[FocusLearn AI] YOLOv8 initialization notice: {e}")

    def detect(self, frame):
        """
        Runs classroom object detection on a BGR image frame.
        Detects: cell_phone (prioritized), person, book, laptop, bottle.
        """
        if frame is None or self.model is None:
            return {
                "phone_detected": False,
                "phone_confidence": 0.0,
                "person_count": 0,
                "multiple_persons": False,
                "boxes": []
            }

        try:
            results = self.model(frame, conf=self.conf_threshold, verbose=False)
            phone_detected = False
            phone_conf = 0.0
            person_count = 0
            detected_boxes = []

            class_map = {
                0: "person",
                39: "bottle",
                63: "laptop",
                67: "cell_phone",
                73: "book"
            }

            for r in results:
                for box in r.boxes:
                    cls_id = int(box.cls[0].item())
                    conf = float(box.conf[0].item())
                    coords = [int(v) for v in box.xyxy[0].tolist()]

                    if cls_id in class_map:
                        cls_name = class_map[cls_id]
                        if cls_id == 0:
                            person_count += 1
                        elif cls_id == 67:
                            phone_detected = True
                            phone_conf = max(phone_conf, conf)
                        detected_boxes.append({"class": cls_name, "conf": round(conf, 2), "box": coords})

            return {
                "phone_detected": phone_detected,
                "phone_confidence": round(phone_conf, 3),
                "person_count": person_count,
                "multiple_persons": person_count > 1,
                "boxes": detected_boxes
            }
        except Exception as e:
            return {
                "phone_detected": False,
                "phone_confidence": 0.0,
                "person_count": 0,
                "multiple_persons": False,
                "boxes": []
            }
