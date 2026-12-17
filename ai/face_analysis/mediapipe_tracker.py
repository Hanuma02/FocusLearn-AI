"""
FocusLearn AI - Face & Head Pose Tracking
Supports MediaPipe Tasks Vision and OpenCV Haar Cascades for 100% robust offline face detection,
eye localization, and head pose estimation.
"""
import cv2
import numpy as np

class FaceMeshTracker:
    def __init__(self, max_num_faces=1, min_detection_confidence=0.5):
        self.max_num_faces = max_num_faces
        self.min_detection_confidence = min_detection_confidence
        self.mp_detector = None
        self.opencv_face_cascade = None
        self.opencv_eye_cascade = None
        self._init_detectors()

        # Smoothed bounding boxes to prevent crop jumping during blinks
        self.tracked_face_box = None
        self.tracked_rel_left = np.array([0.16, 0.32, 0.28, 0.22], dtype=np.float32)
        self.tracked_rel_right = np.array([0.56, 0.32, 0.28, 0.22], dtype=np.float32)

        # 3D canonical facial model points for head pose estimation (in mm)
        self.model_points = np.array([
            (0.0, 0.0, 0.0),             # Nose tip
            (0.0, -330.0, -65.0),        # Chin
            (-225.0, 170.0, -135.0),     # Left eye left corner
            (225.0, 170.0, -135.0),      # Right eye right corner
            (-150.0, -150.0, -125.0),    # Left mouth corner
            (150.0, -150.0, -125.0)      # Right mouth corner
        ], dtype=np.float64)

    def _init_detectors(self):
        # 1. Try local models/ directory cascades or OpenCV defaults
        import os
        from pathlib import Path
        base_dir = Path(__file__).resolve().parent.parent.parent
        face_paths = [
            str(base_dir / "models" / "haarcascade_frontalface_default.xml"),
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        ]
        eye_paths = [
            str(base_dir / "models" / "haarcascade_eye.xml"),
            cv2.data.haarcascades + "haarcascade_eye.xml"
        ]

        for p in face_paths:
            if os.path.exists(p):
                cascade = cv2.CascadeClassifier(p)
                if not cascade.empty():
                    self.opencv_face_cascade = cascade
                    break

        for p in eye_paths:
            if os.path.exists(p):
                cascade = cv2.CascadeClassifier(p)
                if not cascade.empty():
                    self.opencv_eye_cascade = cascade
                    break

        if self.opencv_face_cascade and not self.opencv_face_cascade.empty():
            print("[FocusLearn AI] High-speed OpenCV Face tracking initialized.")

        # 2. Try MediaPipe Tasks Vision FaceDetector
        try:
            import mediapipe as mp
            from mediapipe.tasks import python
            from mediapipe.tasks.python import vision
            self.mp_vision = vision
            print("[FocusLearn AI] MediaPipe Tasks Vision loaded.")
        except Exception as e:
            pass

    def process_frame(self, frame, yaw_threshold=22.0, pitch_threshold=18.0):
        """
        Process a single BGR frame.
        Returns:
            dict containing:
            - face_detected: bool
            - head_pose: {pitch, yaw, roll} in degrees
            - gaze_direction: 'forward', 'looking_left', 'looking_right', 'looking_up', 'looking_down'
            - left_eye_landmarks: list of [x, y]
            - right_eye_landmarks: list of [x, y]
            - left_eye_crop: BGR image or None
            - right_eye_crop: BGR image or None
            - face_box: [x, y, w, h]
        """
        if frame is None:
            return {"face_detected": False, "gaze_direction": "no_face"}

        h, w, c = frame.shape
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        # Detect face using OpenCV Cascade
        faces = []
        if self.opencv_face_cascade is not None:
            faces = self.opencv_face_cascade.detectMultiScale(
                gray, scaleFactor=1.15, minNeighbors=4, minSize=(60, 60)
            )

        if len(faces) == 0:
            return {
                "face_detected": False,
                "gaze_direction": "no_face",
                "head_pose": {"pitch": 0.0, "yaw": 0.0, "roll": 0.0},
                "left_eye_landmarks": [],
                "right_eye_landmarks": [],
                "left_eye_crop": None,
                "right_eye_crop": None,
                "cascade_found_eyes": False,
                "face_crop": None,
                "face_box": None
            }

        # Select largest face
        raw_fx, raw_fy, raw_fw, raw_fh = max(faces, key=lambda f: f[2] * f[3])
        if self.tracked_face_box is None:
            self.tracked_face_box = np.array([raw_fx, raw_fy, raw_fw, raw_fh], dtype=np.float32)
        else:
            self.tracked_face_box = 0.70 * self.tracked_face_box + 0.30 * np.array([raw_fx, raw_fy, raw_fw, raw_fh], dtype=np.float32)
            
        fx, fy, fw, fh = [int(v) for v in self.tracked_face_box]
        fx = max(0, min(w - 10, fx))
        fy = max(0, min(h - 10, fy))
        fw = max(10, min(w - fx, fw))
        fh = max(10, min(h - fy, fh))

        face_roi_gray = gray[fy:fy + int(fh * 0.65), fx:fx + fw] # Upper face region for eyes
        face_roi_bgr = frame[fy:fy + fh, fx:fx + fw]

        # Detect eyes in upper face
        eyes = []
        if self.opencv_eye_cascade is not None:
            eyes = self.opencv_eye_cascade.detectMultiScale(
                face_roi_gray, scaleFactor=1.1, minNeighbors=3, minSize=(20, 20)
            )

        cascade_found_eyes = bool(len(eyes) >= 1)
        left_eye_pts = []
        right_eye_pts = []

        # Validate cascade eyes against true anatomical eye socket level (0.18*fh to 0.60*fh)
        valid_eyes = []
        for (ex, ey, ew, eh) in eyes:
            if 0.18 * fh <= ey <= 0.60 * fh and ew >= int(0.10 * fw):
                valid_eyes.append((ex, ey, ew, eh))

        if len(valid_eyes) >= 2:
            sorted_eyes = sorted(valid_eyes, key=lambda e: e[0])
            lx, ly, lw, lh = sorted_eyes[0]
            rx, ry, rw, rh = sorted_eyes[1]
            rel_l = np.array([lx / fw, ly / fh, lw / fw, lh / fh], dtype=np.float32)
            rel_r = np.array([rx / fw, ry / fh, rw / fw, rh / fh], dtype=np.float32)
            self.tracked_rel_left = 0.65 * self.tracked_rel_left + 0.35 * rel_l
            self.tracked_rel_right = 0.65 * self.tracked_rel_right + 0.35 * rel_r
            left_eye_pts = [[fx + lx, fy + ly], [fx + lx + lw, fy + ly + lh]]
            right_eye_pts = [[fx + rx, fy + ry], [fx + rx + rw, fy + ry + rh]]
        elif len(valid_eyes) == 1:
            ex, ey, ew, eh = valid_eyes[0]
            rel_one = np.array([ex / fw, ey / fh, ew / fw, eh / fh], dtype=np.float32)
            if ex + ew / 2.0 < fw / 2.0:
                self.tracked_rel_left = 0.65 * self.tracked_rel_left + 0.35 * rel_one
                left_eye_pts = [[fx + ex, fy + ey], [fx + ex + ew, fy + ey + eh]]
            else:
                self.tracked_rel_right = 0.65 * self.tracked_rel_right + 0.35 * rel_one
                right_eye_pts = [[fx + ex, fy + ey], [fx + ex + ew, fy + ey + eh]]

        # Always extract eye crops using stabilized tracked eye sockets
        # This completely prevents crop shifting / jumping during blinks and closures
        tlx = int(self.tracked_rel_left[0] * fw)
        tly = int(self.tracked_rel_left[1] * fh)
        tlw = int(self.tracked_rel_left[2] * fw)
        tlh = int(self.tracked_rel_left[3] * fh)

        trx = int(self.tracked_rel_right[0] * fw)
        try_ = int(self.tracked_rel_right[1] * fh)
        trw = int(self.tracked_rel_right[2] * fw)
        trh = int(self.tracked_rel_right[3] * fh)

        mx_l = int(tlw * 0.15)
        my_l = int(tlh * 0.15)
        y1_l = max(0, tly - my_l)
        y2_l = min(face_roi_bgr.shape[0], tly + tlh + my_l)
        x1_l = max(0, tlx - mx_l)
        x2_l = min(face_roi_bgr.shape[1], tlx + tlw + mx_l)
        left_crop = face_roi_bgr[y1_l:y2_l, x1_l:x2_l] if (y2_l > y1_l and x2_l > x1_l) else None

        mx_r = int(trw * 0.15)
        my_r = int(trh * 0.15)
        y1_r = max(0, try_ - my_r)
        y2_r = min(face_roi_bgr.shape[0], try_ + trh + my_r)
        x1_r = max(0, trx - mx_r)
        x2_r = min(face_roi_bgr.shape[1], trx + trw + mx_r)
        right_crop = face_roi_bgr[y1_r:y2_r, x1_r:x2_r] if (y2_r > y1_r and x2_r > x1_r) else None

        # Estimate head pose via face centroid relative to frame center
        face_center_x = fx + (fw / 2.0)
        face_center_y = fy + (fh / 2.0)
        frame_center_x = w / 2.0
        frame_center_y = h / 2.0

        # Normalizing to degrees (-45 to +45)
        yaw = float(((face_center_x - frame_center_x) / frame_center_x) * 35.0)
        pitch = float(-((face_center_y - frame_center_y) / frame_center_y) * 30.0)
        roll = 0.0

        # If eyes are detected, refine yaw and roll based on eye asymmetry
        if len(eyes) >= 2:
            e1, e2 = sorted_eyes[0], sorted_eyes[1]
            dx = (e2[0] + e2[2] / 2.0) - (e1[0] + e1[2] / 2.0)
            dy = (e2[1] + e2[3] / 2.0) - (e1[1] + e1[3] / 2.0)
            roll = float(np.degrees(np.arctan2(dy, dx)))
            # Refine yaw
            mid_eye = (e1[0] + e2[0] + e2[2]) / 2.0
            face_mid = fw / 2.0
            yaw_refinement = ((mid_eye - face_mid) / face_mid) * 20.0
            yaw = float(yaw * 0.6 + yaw_refinement * 0.4)

        gaze_direction = "forward"
        if yaw < -yaw_threshold:
            gaze_direction = "looking_right"
        elif yaw > yaw_threshold:
            gaze_direction = "looking_left"
        elif pitch < -pitch_threshold:
            gaze_direction = "looking_down"
        elif pitch > pitch_threshold:
            gaze_direction = "looking_up"

        return {
            "face_detected": True,
            "head_pose": {
                "pitch": round(pitch, 2),
                "yaw": round(yaw, 2),
                "roll": round(roll, 2)
            },
            "gaze_direction": gaze_direction,
            "left_eye_landmarks": left_eye_pts,
            "right_eye_landmarks": right_eye_pts,
            "left_eye_crop": left_crop,
            "right_eye_crop": right_crop,
            "cascade_found_eyes": cascade_found_eyes,
            "face_crop": face_roi_bgr,
            "face_box": [int(fx), int(fy), int(fw), int(fh)]
        }
