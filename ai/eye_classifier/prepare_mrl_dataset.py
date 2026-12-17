"""
FocusLearn AI - MRL Eye Dataset Preparation
Splits real human eye images into train and validation sets for MobileNetV2 and YOLO.
"""
import os
import glob
import random
import shutil

def prepare_mrl_data(src_root="datasets/mrl_eye_dataset/dataset/train_dataset",
                     dst_root="datasets/mrl_dataset",
                     val_ratio=0.2,
                     seed=42):
    random.seed(seed)
    os.makedirs(dst_root, exist_ok=True)
    
    train_closed = os.path.join(dst_root, "train", "closed")
    train_open = os.path.join(dst_root, "train", "open")
    val_closed = os.path.join(dst_root, "val", "closed")
    val_open = os.path.join(dst_root, "val", "open")
    
    for p in [train_closed, train_open, val_closed, val_open]:
        os.makedirs(p, exist_ok=True)

    # Gather closed eye images
    closed_files = []
    for sub in ["closedLeftEyes", "closedRightEyes"]:
        closed_files.extend(glob.glob(os.path.join(src_root, sub, "*.*")))

    # Gather open eye images
    open_files = []
    for sub in ["openLeftEyes", "openRightEyes"]:
        open_files.extend(glob.glob(os.path.join(src_root, sub, "*.*")))

    print(f"Total raw closed eyes: {len(closed_files)}")
    print(f"Total raw open eyes: {len(open_files)}")

    random.shuffle(closed_files)
    random.shuffle(open_files)

    n_val_closed = int(len(closed_files) * val_ratio)
    n_val_open = int(len(open_files) * val_ratio)

    val_closed_files = closed_files[:n_val_closed]
    train_closed_files = closed_files[n_val_closed:]

    val_open_files = open_files[:n_val_open]
    train_open_files = open_files[n_val_open:]

    for f in train_closed_files:
        shutil.copy2(f, os.path.join(train_closed, os.path.basename(f)))
    for f in val_closed_files:
        shutil.copy2(f, os.path.join(val_closed, os.path.basename(f)))

    for f in train_open_files:
        shutil.copy2(f, os.path.join(train_open, os.path.basename(f)))
    for f in val_open_files:
        shutil.copy2(f, os.path.join(val_open, os.path.basename(f)))

    print(f"Dataset prepared successfully in '{dst_root}':")
    print(f"  Train: {len(train_closed_files)} closed, {len(train_open_files)} open")
    print(f"  Val:   {len(val_closed_files)} closed, {len(val_open_files)} open")

if __name__ == "__main__":
    prepare_mrl_data()
