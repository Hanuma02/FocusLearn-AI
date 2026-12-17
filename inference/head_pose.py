"""
FocusLearn AI - Head Pose Estimation Engine
Calculates continuous 3D Head Pose (Yaw, Pitch, Roll in degrees) using MediaPipe Face Mesh,
OpenCV solvePnP(), and RQDecomp3x3().
Classifies orientation: Forward, Looking Left, Looking Right, Looking Up, Looking Down.
"""
import cv2
import numpy as np

# Six standard facial landmarks matching FocusLearn_Training/training/head_pose/head_pose_detector.py
LANDMARKS = [1, 152, 33, 263, 61, 291]

# Corresponding approximate 3D facial model points (in mm)
MODEL_POINTS = np.array([
    (0.0, 0.0, 0.0),          # 1: Nose tip
    (0.0, -330.0, -65.0),     # 152: Chin
    (-225.0, 170.0, -135.0),  # 33: Left eye outer corner
    (225.0, 170.0, -135.0),   # 263: Right eye outer corner
    (-150.0, -150.0, -125.0), # 61: Left mouth corner
    (150.0, -150.0, -125.0)   # 291: Right mouth corner
], dtype=np.float64)

class HeadPoseEstimator:
    def __init__(self, yaw_threshold=18.0, pitch_threshold=15.0):
        self.yaw_threshold = yaw_threshold
        self.pitch_threshold = pitch_threshold
        self.mp_face_mesh = None
        self.face_mesh = None
        
        # Smoothed pose per user
        self.user_smoothed_angles = {}
        self._init_mediapipe()

    def _init_mediapipe(self):
        # 1. Try mp.solutions.face_mesh
        try:
            import mediapipe as mp
            if hasattr(mp, "solutions") and hasattr(mp.solutions, "face_mesh"):
                self.mp_face_mesh = mp.solutions.face_mesh
                self.face_mesh = self.mp_face_mesh.FaceMesh(
                    max_num_faces=1,
                    refine_landmarks=True,
                    min_detection_confidence=0.5,
                    min_tracking_confidence=0.5
                )
                print("[FocusLearn AI] MediaPipe FaceMesh for Head Pose initialized successfully.")
                return
        except Exception:
            pass

        # 2. High-speed OpenCV Haar Cascade + SolvePnP Engine
        from pathlib import Path
        base_dir = Path(__file__).resolve().parent.parent
        face_cascade_path = base_dir / "models" / "haarcascade_frontalface_default.xml"
        eye_cascade_path = base_dir / "models" / "haarcascade_eye.xml"

        if face_cascade_path.exists():
            self.face_cascade = cv2.CascadeClassifier(str(face_cascade_path))
        else:
            self.face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")

        if eye_cascade_path.exists():
            self.eye_cascade = cv2.CascadeClassifier(str(eye_cascade_path))
        else:
            self.eye_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_eye.xml")

        print("[FocusLearn AI] High-speed OpenCV SolvePnP Head Pose engine initialized.")

    def estimate(self, frame, user_id=None):
        """
        Estimates head pose angles from a full BGR camera frame.
        Returns:
            face_detected: bool
            pitch: float (degrees, negative = looking down, positive = looking up)
            yaw: float (degrees, negative = looking right, positive = looking left)
            roll: float (degrees, tilt)
            orientation: 'Forward' | 'Looking Left' | 'Looking Right' | 'Looking Up' | 'Looking Down'
            face_box: [x, y, w, h] or None
            left_eye_crop: BGR array or None
            right_eye_crop: BGR array or None
            face_crop: BGR array or None
        """
        if frame is None or frame.size == 0:
            return self._fallback_result(user_id)

        h, w = frame.shape[:2]

        if self.face_mesh is not None:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            try:
                results = self.face_mesh.process(rgb)
                if not results.multi_face_landmarks:
                    return self._fallback_result(user_id)

                face = results.multi_face_landmarks[0]
                image_points = np.array([
                    (face.landmark[i].x * w, face.landmark[i].y * h)
                    for i in LANDMARKS
                ], dtype=np.float64)

                # Face box & crops
                xs = [lm.x * w for lm in face.landmark]
                ys = [lm.y * h for lm in face.landmark]
                min_x, max_x = max(0, int(min(xs))), min(w, int(max(xs)))
                min_y, max_y = max(0, int(min(ys))), min(h, int(max(ys)))
                fw, fh = max_x - min_x, max_y - min_y
                face_box = [min_x, min_y, fw, fh]
                face_crop = frame[min_y:max_y, min_x:max_x] if (fw > 10 and fh > 10) else None
                left_eye_crop = self._extract_eye_crop(frame, face.landmark, [33, 133, 159, 145], w, h)
                right_eye_crop = self._extract_eye_crop(frame, face.landmark, [362, 263, 386, 374], w, h)

                return self._solve_and_smooth(image_points, w, h, user_id, face_box, face_crop, left_eye_crop, right_eye_crop)
            except Exception:
                pass

        # OpenCV Haar Cascade + 3D Model SolvePnP Fallback
        if hasattr(self, "face_cascade") and self.face_cascade is not None:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = self.face_cascade.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=4, minSize=(60, 60))
            if len(faces) == 0:
                return self._fallback_result(user_id)

            fx, fy, fw, fh = max(faces, key=lambda f: f[2] * f[3])
            face_box = [int(fx), int(fy), int(fw), int(fh)]
            face_crop = frame[fy:fy + fh, fx:fx + fw]

            # Anatomical landmark anchors matching MODEL_POINTS
            image_points = np.array([
                (fx + 0.50 * fw, fy + 0.55 * fh),  # Nose tip
                (fx + 0.50 * fw, fy + 0.95 * fh),  # Chin
                (fx + 0.28 * fw, fy + 0.38 * fh),  # Left eye corner
                (fx + 0.72 * fw, fy + 0.38 * fh),  # Right eye corner
                (fx + 0.35 * fw, fy + 0.75 * fh),  # Left mouth corner
                (fx + 0.65 * fw, fy + 0.75 * fh)   # Right mouth corner
            ], dtype=np.float64)

            # Extract eye crops
            lew, leh = int(0.28 * fw), int(0.24 * fh)
            lex = max(0, int(fx + 0.16 * fw))
            ley = max(0, int(fy + 0.28 * fh))
            left_eye_crop = frame[ley:ley + leh, lex:lex + lew] if (leh > 8 and lew > 8) else None

            rex = max(0, int(fx + 0.56 * fw))
            rey = max(0, int(fy + 0.28 * fh))
            right_eye_crop = frame[rey:rey + leh, rex:rex + lew] if (leh > 8 and lew > 8) else None

            return self._solve_and_smooth(image_points, w, h, user_id, face_box, face_crop, left_eye_crop, right_eye_crop)

        return self._fallback_result(user_id)

    def _solve_and_smooth(self, image_points, w, h, user_id, face_box, face_crop, left_eye_crop, right_eye_crop):
        try:
            focal_length = float(w)
            center = (w / 2.0, h / 2.0)
            camera_matrix = np.array([
                [focal_length, 0.0, center[0]],
                [0.0, focal_length, center[1]],
                [0.0, 0.0, 1.0]
            ], dtype=np.float64)

            distortion = np.zeros((4, 1), dtype=np.float64)

            success, rotation_vector, translation_vector = cv2.solvePnP(
                MODEL_POINTS,
                image_points,
                camera_matrix,
                distortion,
                flags=cv2.SOLVEPNP_ITERATIVE
            )

            if not success:
                return self._fallback_result(user_id)

            rotation_matrix, _ = cv2.Rodrigues(rotation_vector)
            angles = cv2.RQDecomp3x3(rotation_matrix)[0]

            raw_pitch, raw_yaw, raw_roll = float(angles[0]), float(angles[1]), float(angles[2])

            uid = user_id or "default"
            if uid not in self.user_smoothed_angles:
                self.user_smoothed_angles[uid] = [raw_pitch, raw_yaw, raw_roll]
            else:
                prev = self.user_smoothed_angles[uid]
                self.user_smoothed_angles[uid] = [
                    0.65 * prev[0] + 0.35 * raw_pitch,
                    0.65 * prev[1] + 0.35 * raw_yaw,
                    0.65 * prev[2] + 0.35 * raw_roll
                ]

            pitch, yaw, roll = self.user_smoothed_angles[uid]

            if yaw < -self.yaw_threshold:
                orientation = "Looking Right"
            elif yaw > self.yaw_threshold:
                orientation = "Looking Left"
            elif pitch < -self.pitch_threshold:
                orientation = "Looking Down"
            elif pitch > self.pitch_threshold:
                orientation = "Looking Up"
            else:
                orientation = "Forward"

            return {
                "face_detected": True,
                "pitch": round(pitch, 1),
                "yaw": round(yaw, 1),
                "roll": round(roll, 1),
                "orientation": orientation,
                "face_box": face_box,
                "face_crop": face_crop,
                "left_eye_crop": left_eye_crop,
                "right_eye_crop": right_eye_crop,
                "landmark_points": image_points.tolist()
            }
        except Exception as e:
            return self._fallback_result(user_id, error=str(e))

    def _extract_eye_crop(self, frame, landmarks, indices, w, h):
        """Extracts stabilized eye crop around specified landmark cluster with padding."""
        try:
            xs = [landmarks[i].x * w for i in indices]
            ys = [landmarks[i].y * h for i in indices]
            cx, cy = int(np.mean(xs)), int(np.mean(ys))
            ew = max(24, int(max(xs) - min(xs) + 16))
            eh = max(20, int(max(ys) - min(ys) + 16))
            x1 = max(0, cx - ew // 2)
            y1 = max(0, cy - eh // 2)
            x2 = min(w, x1 + ew)
            y2 = min(h, y1 + eh)
            crop = frame[y1:y2, x1:x2]
            return crop if crop.size > 0 else None
        except Exception:
            return None

    def _fallback_result(self, user_id, error=None):
        return {
            "face_detected": False,
            "pitch": 0.0,
            "yaw": 0.0,
            "roll": 0.0,
            "orientation": "No Face Detected",
            "face_box": None,
            "face_crop": None,
            "left_eye_crop": None,
            "right_eye_crop": None,
            "error": error
        }

head_pose_estimator = HeadPoseEstimator()
