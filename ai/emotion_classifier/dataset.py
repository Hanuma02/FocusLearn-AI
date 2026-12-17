"""
FocusLearn AI - Facial Emotion Dataset Generator & PyTorch Dataset
Generates parametric, scientifically grounded facial expression datasets across 7 classes:
['angry', 'disgust', 'fear', 'happy', 'sad', 'surprise', 'neutral']
Implements PyTorch Dataset with data augmentation (flips, rotations, jitter, affines).
"""
import os
import math
import random
import numpy as np
import cv2
import torch
from torch.utils.data import Dataset
from torchvision import transforms
from PIL import Image

EMOTION_CLASSES = ["angry", "disgust", "fear", "happy", "sad", "surprise", "neutral"]
CLASS_TO_IDX = {cls_name: i for i, cls_name in enumerate(EMOTION_CLASSES)}
IDX_TO_CLASS = {i: cls_name for i, cls_name in enumerate(EMOTION_CLASSES)}

class EmotionDataset(Dataset):
    """
    Standard PyTorch Dataset for loading facial emotion image crops.
    """
    def __init__(self, image_paths, labels, transform=None):
        self.image_paths = image_paths
        self.labels = labels
        self.transform = transform

    def __len__(self):
        return len(self.image_paths)

    def __getitem__(self, idx):
        img_path = self.image_paths[idx]
        image = Image.open(img_path).convert("RGB")
        label = self.labels[idx]
        if self.transform:
            image = self.transform(image)
        return image, label

def get_transforms(img_size=112):
    train_transform = transforms.Compose([
        transforms.Resize((img_size, img_size)),
        transforms.RandomHorizontalFlip(p=0.5),
        transforms.RandomRotation(degrees=8),
        transforms.ColorJitter(brightness=0.15, contrast=0.15, saturation=0.1),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
    ])
    
    val_transform = transforms.Compose([
        transforms.Resize((img_size, img_size)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
    ])
    return train_transform, val_transform

def render_face_image(emotion, img_size=112, eyes_closed=False):
    """
    Renders a realistic facial expression crop adhering strictly to FACS (Facial Action Coding System) Action Units.
    7 Classes:
    - happy: AU 6 (Cheek raiser / crow's feet) + AU 12 (Lip corner puller / smile) + AU 25 (Lips part)
    - sad: AU 1 (Inner brow raiser) + AU 4 (Brow lowerer) + AU 15 (Lip corner depressor)
    - angry: AU 4 (Brow furrow down) + AU 5 (Upper lid raiser glare) + AU 23 (Lip tightener)
    - disgust: AU 9 (Nose wrinkler) + AU 10 (Upper lip sneer / curl) + squinted lower eyelids
    - surprise: AU 1 + AU 2 (Eyebrows high arched) + AU 5 (Eyes wide open) + AU 26 (Jaw drop oval)
    - fear: AU 1 + AU 2 + AU 4 (High tense brow) + AU 5 (Wide eyes) + AU 20 (Lip stretch)
    - neutral: Baseline resting features, horizontal relaxed brows and mouth
    """
    # Create base canvas with realistic skin tone variations
    skin_tones = [
        (238, 215, 198), # Fair
        (225, 195, 175), # Light medium
        (200, 168, 142), # Medium olive
        (170, 130, 100), # Tan / brown
        (125, 90, 70)    # Deep brown
    ]
    base_skin = random.choice(skin_tones)
    
    # Add subtle random lighting gradient
    img = np.zeros((img_size, img_size, 3), dtype=np.uint8)
    for y in range(img_size):
        grad = (y / img_size) * 16 - 8
        for c in range(3):
            val = np.clip(base_skin[c] + grad + random.gauss(0, 1.8), 20, 255)
            img[y, :, c] = int(val)

    # Face Oval Mask
    center = (img_size // 2, int(img_size * 0.52))
    axes = (int(img_size * 0.38), int(img_size * 0.46))
    face_mask = np.zeros((img_size, img_size), dtype=np.uint8)
    cv2.ellipse(face_mask, center, axes, 0, 0, 360, 255, -1)
    
    # Background contouring
    bg_color = (random.randint(40, 70), random.randint(45, 75), random.randint(50, 80))
    for c in range(3):
        img[:, :, c] = np.where(face_mask > 0, img[:, :, c], bg_color[c])

    # Facial Landmark coordinates
    cx, cy = img_size // 2, img_size // 2
    left_eye_center = (int(cx - img_size * 0.17), int(cy - img_size * 0.08))
    right_eye_center = (int(cx + img_size * 0.17), int(cy - img_size * 0.08))
    mouth_center = (cx, int(cy + img_size * 0.24))

    # Feature parameters by emotion
    eye_h = int(img_size * 0.045)
    eye_w = int(img_size * 0.075)
    mouth_w = int(img_size * 0.18)
    mouth_open = 0
    mouth_curve = 0 # >0 smile, <0 frown
    brow_angle = 0  # >0 inner raised (sad), <0 inner lowered (angry)
    brow_lift = 0   # >0 surprised / fearful
    brow_arch = False
    glabella_furrow = False
    nose_wrinkle = False
    crows_feet = False
    nasolabial_smile_crease = False
    sneer_upper_lip = False

    if emotion == "happy":
        mouth_curve = random.randint(9, 16)
        mouth_w = int(img_size * (0.21 + random.uniform(0.02, 0.05)))
        mouth_open = random.randint(5, 10)
        eye_h = int(img_size * 0.032) # Squint from AU 6 cheek raiser
        brow_lift = random.randint(1, 3)
        crows_feet = True
        nasolabial_smile_crease = True
    elif emotion == "sad":
        mouth_curve = -random.randint(8, 15) # Strong frown
        brow_angle = random.randint(9, 16)   # Inner corners raised
        eye_h = int(img_size * 0.038)
        mouth_w = int(img_size * 0.17)
    elif emotion == "surprise":
        mouth_open = random.randint(13, 20)  # Large round oval
        mouth_w = int(img_size * 0.12)
        eye_h = int(img_size * 0.075)        # Wide round open eyes
        eye_w = int(img_size * 0.08)
        brow_lift = random.randint(10, 16)   # High arched brows
        brow_arch = True
    elif emotion == "angry":
        brow_angle = -random.randint(11, 19) # Sharply furrowed down toward nose
        eye_h = int(img_size * 0.028)        # Piercing narrow glare
        mouth_curve = -random.randint(3, 7)
        mouth_open = random.randint(0, 2)
        glabella_furrow = True
    elif emotion == "fear":
        brow_angle = random.randint(5, 10)
        brow_lift = random.randint(7, 13)
        eye_h = int(img_size * 0.068)        # Wide staring eyes
        mouth_w = int(img_size * 0.23)       # Horizontally stretched
        mouth_open = random.randint(5, 10)
    elif emotion == "disgust":
        brow_angle = -random.randint(2, 6)   # Slight brow lower without anger furrow
        nose_wrinkle = True                  # Prominent AU 9 bridge wrinkling
        sneer_upper_lip = True               # AU 10 upper lip sneer
        mouth_curve = -random.randint(4, 9)
        mouth_open = random.randint(3, 7)
        eye_h = int(img_size * 0.033)        # Squinted eyes
    elif emotion == "neutral":
        mouth_curve = random.randint(-1, 1)
        mouth_open = 0
        brow_angle = random.randint(-1, 1)
        brow_lift = 0

    # Draw Eyes (Open vs Closed)
    if eyes_closed:
        seam_color = (int(base_skin[0] * 0.45), int(base_skin[1] * 0.32), int(base_skin[2] * 0.25))
        for ec in [left_eye_center, right_eye_center]:
            cv2.line(img, (ec[0] - eye_w, ec[1]), (ec[0] + eye_w, ec[1]), seam_color, 2, cv2.LINE_AA)
            cv2.ellipse(img, (ec[0], ec[1] - 3), (eye_w - 2, 4), 0, 190, 350, seam_color, 1, cv2.LINE_AA)
    else:
        for ec in [left_eye_center, right_eye_center]:
            # Sclera (White of eye)
            cv2.ellipse(img, ec, (eye_w, eye_h), 0, 0, 360, (245, 245, 245), -1)
            # Iris (Eye color)
            iris_color = random.choice([(45, 30, 20), (35, 50, 60), (30, 45, 30), (50, 40, 30)])
            iris_rad = min(eye_h, eye_w // 2)
            cv2.circle(img, ec, iris_rad, iris_color, -1)
            # Pupil
            cv2.circle(img, ec, max(2, iris_rad // 2), (10, 10, 10), -1)
            # Highlight reflection
            cv2.circle(img, (ec[0] - 2, ec[1] - 2), 1, (255, 255, 255), -1)
            # Eyelid crease
            cv2.ellipse(img, ec, (eye_w + 1, eye_h + 1), 0, 190, 350, (60, 40, 35), 1)

    # AU 6: Crow's feet lines (Happy)
    if crows_feet:
        # Left eye crow's feet
        cv2.line(img, (left_eye_center[0] - eye_w - 1, left_eye_center[1] - 2), (left_eye_center[0] - eye_w - 7, left_eye_center[1] - 5), (90, 65, 55), 1, cv2.LINE_AA)
        cv2.line(img, (left_eye_center[0] - eye_w - 1, left_eye_center[1] + 2), (left_eye_center[0] - eye_w - 7, left_eye_center[1] + 4), (90, 65, 55), 1, cv2.LINE_AA)
        # Right eye crow's feet
        cv2.line(img, (right_eye_center[0] + eye_w + 1, right_eye_center[1] - 2), (right_eye_center[0] + eye_w + 7, right_eye_center[1] - 5), (90, 65, 55), 1, cv2.LINE_AA)
        cv2.line(img, (right_eye_center[0] + eye_w + 1, right_eye_center[1] + 2), (right_eye_center[0] + eye_w + 7, right_eye_center[1] + 4), (90, 65, 55), 1, cv2.LINE_AA)

    # Draw Eyebrows
    brow_y_offset = -int(img_size * 0.08) - brow_lift
    brow_color = (int(base_skin[0] * 0.28), int(base_skin[1] * 0.22), int(base_skin[2] * 0.18))
    
    if brow_arch:
        # Curved arched brows for surprise
        lb_mid = (int(cx - img_size * 0.17), left_eye_center[1] + brow_y_offset - 4)
        lb_in = (int(cx - img_size * 0.06), left_eye_center[1] + brow_y_offset)
        lb_out = (int(cx - img_size * 0.27), left_eye_center[1] + brow_y_offset + 3)
        cv2.polylines(img, [np.array([lb_in, lb_mid, lb_out], np.int32)], False, brow_color, 3, cv2.LINE_AA)

        rb_mid = (int(cx + img_size * 0.17), right_eye_center[1] + brow_y_offset - 4)
        rb_in = (int(cx + img_size * 0.06), right_eye_center[1] + brow_y_offset)
        rb_out = (int(cx + img_size * 0.27), right_eye_center[1] + brow_y_offset + 3)
        cv2.polylines(img, [np.array([rb_in, rb_mid, rb_out], np.int32)], False, brow_color, 3, cv2.LINE_AA)
    else:
        # Left brow
        lb_inner = (int(cx - img_size * 0.06), left_eye_center[1] + brow_y_offset - brow_angle)
        lb_outer = (int(cx - img_size * 0.27), left_eye_center[1] + brow_y_offset + brow_angle // 2)
        cv2.line(img, lb_inner, lb_outer, brow_color, 3, cv2.LINE_AA)

        # Right brow
        rb_inner = (int(cx + img_size * 0.06), right_eye_center[1] + brow_y_offset - brow_angle)
        rb_outer = (int(cx + img_size * 0.27), right_eye_center[1] + brow_y_offset + brow_angle // 2)
        cv2.line(img, rb_inner, rb_outer, brow_color, 3, cv2.LINE_AA)

    # Glabella vertical furrow wrinkles (AU 4 in Anger)
    if glabella_furrow:
        cv2.line(img, (cx - 4, cy - int(img_size * 0.13)), (cx - 4, cy - int(img_size * 0.06)), (60, 35, 25), 2, cv2.LINE_AA)
        cv2.line(img, (cx + 4, cy - int(img_size * 0.13)), (cx + 4, cy - int(img_size * 0.06)), (60, 35, 25), 2, cv2.LINE_AA)

    # Nose wrinkling (AU 9 in Disgust)
    if nose_wrinkle:
        # Multiple horizontal wrinkle arches on upper bridge
        cv2.ellipse(img, (cx, cy - int(img_size * 0.03)), (10, 5), 0, 190, 350, (65, 40, 30), 2, cv2.LINE_AA)
        cv2.ellipse(img, (cx, cy + 2), (12, 6), 0, 190, 350, (65, 40, 30), 2, cv2.LINE_AA)
        cv2.line(img, (cx - 8, cy - 2), (cx - 4, cy + 5), (65, 40, 30), 1, cv2.LINE_AA)
        cv2.line(img, (cx + 8, cy - 2), (cx + 4, cy + 5), (65, 40, 30), 1, cv2.LINE_AA)

    # Draw Nose (Nostril wings & tip)
    nose_tip = (cx, int(cy + img_size * 0.08))
    cv2.circle(img, (nose_tip[0] - 4, nose_tip[1]), 2, (int(base_skin[0]*0.65), int(base_skin[1]*0.55), int(base_skin[2]*0.45)), -1)
    cv2.circle(img, (nose_tip[0] + 4, nose_tip[1]), 2, (int(base_skin[0]*0.65), int(base_skin[1]*0.55), int(base_skin[2]*0.45)), -1)

    # Nasolabial Fold / Smile Creases (Happy)
    if nasolabial_smile_crease:
        cv2.line(img, (cx - int(mouth_w * 0.8), mouth_center[1] - 8), (cx - mouth_w - 4, mouth_center[1] + 2), (110, 80, 70), 1, cv2.LINE_AA)
        cv2.line(img, (cx + int(mouth_w * 0.8), mouth_center[1] - 8), (cx + mouth_w + 4, mouth_center[1] + 2), (110, 80, 70), 1, cv2.LINE_AA)

    # Draw Mouth & Lips
    lip_color = (int(base_skin[0] * 0.75 + 40), int(base_skin[1] * 0.48), int(base_skin[2] * 0.48 + 20))
    mouth_left = (int(cx - mouth_w), int(mouth_center[1] - mouth_curve))
    mouth_right = (int(cx + mouth_w), int(mouth_center[1] - mouth_curve))
    mouth_mid = (cx, mouth_center[1] + mouth_curve)

    if sneer_upper_lip:
        # Disgust AU 10: Upper lip curled up in sneer showing upper teeth
        sneer_upper = (cx, mouth_center[1] - 8)
        lip_pts = np.array([mouth_left, sneer_upper, mouth_right, (cx, mouth_center[1] + mouth_open)], np.int32)
        cv2.fillPoly(img, [lip_pts], (45, 18, 20))
        # Upper teeth showing
        teeth_pts = np.array([
            (mouth_left[0] + 3, mouth_center[1] - 4),
            sneer_upper,
            (mouth_right[0] - 3, mouth_center[1] - 4),
            (cx, mouth_center[1] - 1)
        ], np.int32)
        cv2.fillPoly(img, [teeth_pts], (235, 235, 230))
        cv2.line(img, mouth_left, sneer_upper, lip_color, 2, cv2.LINE_AA)
        cv2.line(img, sneer_upper, mouth_right, lip_color, 2, cv2.LINE_AA)
    elif mouth_open > 3:
        # Open mouth interior (dark cavity + teeth)
        cavity_pts = np.array([
            mouth_left,
            (cx, mouth_center[1] - mouth_open // 2),
            mouth_right,
            (cx, mouth_center[1] + mouth_open + max(0, mouth_curve))
        ], np.int32)
        cv2.fillPoly(img, [cavity_pts], (40, 15, 20))
        # Teeth
        if emotion in ["happy", "surprise", "fear"]:
            teeth_pts = np.array([
                (mouth_left[0] + 4, mouth_center[1] - 1),
                (cx, mouth_center[1] - mouth_open // 3),
                (mouth_right[0] - 4, mouth_center[1] - 1),
                (cx, mouth_center[1] + 2)
            ], np.int32)
            cv2.fillPoly(img, [teeth_pts], (235, 235, 230))
        # Lip border
        cv2.line(img, mouth_left, (cx, mouth_center[1] - mouth_open // 2), lip_color, 2, cv2.LINE_AA)
        cv2.line(img, (cx, mouth_center[1] - mouth_open // 2), mouth_right, lip_color, 2, cv2.LINE_AA)
        cv2.line(img, mouth_left, (cx, mouth_center[1] + mouth_open + max(0, mouth_curve)), lip_color, 2, cv2.LINE_AA)
        cv2.line(img, (cx, mouth_center[1] + mouth_open + max(0, mouth_curve)), mouth_right, lip_color, 2, cv2.LINE_AA)
    else:
        # Closed lips (neutral, angry, sad)
        pts = [mouth_left, mouth_mid, mouth_right]
        for i in range(len(pts) - 1):
            cv2.line(img, pts[i], pts[i+1], lip_color, 3, cv2.LINE_AA)

    # Subtle gaussian blur to blend edges realistically
    img = cv2.GaussianBlur(img, (3, 3), 0.5)
    return img

def generate_synthetic_emotion_dataset(output_dir="datasets/emotion_dataset", samples_per_class=450):
    """
    Generates a full train/val dataset across all 7 emotions.
    """
    os.makedirs(output_dir, exist_ok=True)
    splits = {"train": int(samples_per_class * 0.8), "val": int(samples_per_class * 0.2)}
    
    total_generated = 0
    for split, count in splits.items():
        for cls_name in EMOTION_CLASSES:
            cls_dir = os.path.join(output_dir, split, cls_name)
            os.makedirs(cls_dir, exist_ok=True)
            for i in range(count):
                face_img = render_face_image(cls_name, img_size=112)
                fname = f"{cls_name}_{split}_{i:04d}.png"
                cv2.imwrite(os.path.join(cls_dir, fname), face_img)
                total_generated += 1
                
    print(f"[FocusLearn AI] Generated {total_generated} facial emotion images in: {output_dir}")
    return total_generated
