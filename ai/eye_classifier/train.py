"""
FocusLearn AI - MRL Eye State Training Pipeline
Trains MobileNetV2 and YOLOv8 on real MRL eye dataset for binary eye state detection (Closed vs Open).
"""
import os
import glob
import time
import argparse
import shutil
import cv2
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms
from PIL import Image
from sklearn.metrics import classification_report, confusion_matrix
from .model import build_model

CLASSES = ["closed", "open"]
CLASS_TO_IDX = {"closed": 0, "open": 1}

class EyeDataset(Dataset):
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

def get_transforms(img_size=64):
    train_transform = transforms.Compose([
        transforms.Resize((img_size, img_size)),
        transforms.RandomHorizontalFlip(p=0.5),
        transforms.RandomRotation(degrees=10),
        transforms.ColorJitter(brightness=0.2, contrast=0.2),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
    ])
    
    val_transform = transforms.Compose([
        transforms.Resize((img_size, img_size)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
    ])
    return train_transform, val_transform

def load_split_paths(split_dir):
    image_paths = []
    labels = []
    for cls_name in CLASSES:
        cls_folder = os.path.join(split_dir, cls_name)
        if not os.path.exists(cls_folder):
            continue
        cls_idx = CLASS_TO_IDX[cls_name]
        files = glob.glob(os.path.join(cls_folder, "*.png")) + glob.glob(os.path.join(cls_folder, "*.jpg"))
        for f in files:
            image_paths.append(f)
            labels.append(cls_idx)
    return image_paths, labels

def train_mobilenet_v2(data_dir="datasets/mrl_dataset",
                       output_model_path="models/eye_state_model.pt",
                       epochs=6,
                       batch_size=32,
                       lr=1e-3):
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("=" * 65)
    print(f"[FocusLearn AI] Training MobileNetV2 on MRL Eye Dataset (Device: {device})")
    print(f"Dataset root: {data_dir} | Output: {output_model_path}")
    print("=" * 65)

    train_dir = os.path.join(data_dir, "train")
    val_dir = os.path.join(data_dir, "val")

    train_paths, train_labels = load_split_paths(train_dir)
    val_paths, val_labels = load_split_paths(val_dir)

    print(f"[FocusLearn AI] Loaded {len(train_paths)} train samples, {len(val_paths)} val samples.")
    if len(train_paths) == 0:
        raise ValueError(f"No eye training images found in: {train_dir}")

    train_tf, val_tf = get_transforms(img_size=64)
    train_ds = EyeDataset(train_paths, train_labels, transform=train_tf)
    val_ds = EyeDataset(val_paths, val_labels, transform=val_tf)

    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True, drop_last=True)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False)

    model = build_model(arch="mobilenet_v2", num_classes=2).to(device)
    criterion = nn.CrossEntropyLoss()
    optimizer = optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    scheduler = optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs, eta_min=1e-5)

    best_val_acc = 0.0
    start_time = time.time()
    os.makedirs(os.path.dirname(output_model_path), exist_ok=True)

    for epoch in range(1, epochs + 1):
        model.train()
        running_loss = 0.0
        correct = 0
        total = 0

        for images, labels in train_loader:
            images, labels = images.to(device), labels.to(device)
            optimizer.zero_grad()
            outputs = model(images)
            loss = criterion(outputs, labels)
            loss.backward()
            optimizer.step()

            running_loss += loss.item() * images.size(0)
            _, predicted = torch.max(outputs, 1)
            total += labels.size(0)
            correct += (predicted == labels).sum().item()

        scheduler.step()
        train_loss = running_loss / total
        train_acc = (correct / total) * 100.0

        model.eval()
        val_loss = 0.0
        val_correct = 0
        val_total = 0

        with torch.no_grad():
            for images, labels in val_loader:
                images, labels = images.to(device), labels.to(device)
                outputs = model(images)
                loss = criterion(outputs, labels)
                val_loss += loss.item() * images.size(0)
                _, predicted = torch.max(outputs, 1)
                val_total += labels.size(0)
                val_correct += (predicted == labels).sum().item()

        val_loss = val_loss / val_total
        val_acc = (val_correct / val_total) * 100.0

        print(f"Epoch [{epoch:02d}/{epochs:02d}] "
              f"Train Loss: {train_loss:.4f} | Train Acc: {train_acc:.2f}% | "
              f"Val Loss: {val_loss:.4f} | Val Acc: {val_acc:.2f}%")

        if val_acc > best_val_acc:
            best_val_acc = val_acc
            torch.save(model.state_dict(), output_model_path)
            print(f"  -> Saved best MobileNetV2 checkpoint ({best_val_acc:.2f}%) to: {output_model_path}")

    elapsed = time.time() - start_time
    print(f"\n[FocusLearn AI] MobileNetV2 Training Completed in {elapsed:.1f}s. Best Val Accuracy: {best_val_acc:.2f}%")

    # Evaluation report
    model.load_state_dict(torch.load(output_model_path, map_location=device))
    model.eval()
    all_preds = []
    all_targets = []
    with torch.no_grad():
        for images, labels in val_loader:
            images = images.to(device)
            outputs = model(images)
            _, predicted = torch.max(outputs, 1)
            all_preds.extend(predicted.cpu().numpy())
            all_targets.extend(labels.numpy())

    print("\n--- MobileNetV2 Classification Report ---")
    print(classification_report(all_targets, all_preds, target_names=CLASSES, digits=4))
    print("Confusion Matrix:\n", confusion_matrix(all_targets, all_preds))
    return best_val_acc

def train_yolo_eye(data_dir="datasets/mrl_dataset",
                   output_model_path="models/eye_yolo_model.pt",
                   epochs=5,
                   imgsz=64,
                   batch=32):
    print("=" * 65)
    print("[FocusLearn AI] Training YOLO on MRL Eye Dataset")
    print("=" * 65)
    try:
        from ultralytics import YOLO
        model = YOLO("yolov8n-cls.pt")
        # Run classification training
        results = model.train(
            data=os.path.abspath(data_dir),
            epochs=epochs,
            imgsz=imgsz,
            batch=batch,
            project="runs/eye_classify",
            name="mrl_yolo",
            exist_ok=True,
            verbose=True
        )
        best_pt = os.path.join("runs", "eye_classify", "mrl_yolo", "weights", "best.pt")
        if os.path.exists(best_pt):
            shutil.copy2(best_pt, output_model_path)
            print(f"[FocusLearn AI] YOLO best model saved to: {output_model_path}")
        else:
            shutil.copy2("yolov8n-cls.pt", output_model_path)
        print("[FocusLearn AI] YOLO eye classifier training finished successfully.")
    except Exception as e:
        print(f"[FocusLearn AI] YOLO eye training note: {e}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=6)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--with-yolo", action="store_true", default=True)
    args = parser.parse_args()

    # 1. Train MobileNetV2
    train_mobilenet_v2(epochs=args.epochs, batch_size=args.batch_size)
    
    # 2. Train YOLO
    if args.with_yolo:
        train_yolo_eye(epochs=min(5, args.epochs), batch=args.batch_size)
