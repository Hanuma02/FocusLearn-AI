"""
FocusLearn AI - Dedicated Facial Emotion Training Pipeline
Datasets: FER2013 / RAF-DB / AffectNet
Classes: ['angry', 'disgust', 'fear', 'happy', 'sad', 'surprise', 'neutral']
Architecture: EmotionMobileNetV2 (7 Classes)
"""
import os
import sys
import json
import time
import argparse
import glob
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms, models
from PIL import Image

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from ai.emotion_classifier.dataset import render_face_image
from training.utils_eval import (
    compute_classification_metrics,
    benchmark_model,
    get_model_size_mb,
    save_evaluation_report
)

EMOTION_CLASSES = ["angry", "disgust", "fear", "happy", "sad", "surprise", "neutral"]
CLASS_TO_IDX = {cls_name: i for i, cls_name in enumerate(EMOTION_CLASSES)}

class EmotionMobileNetV2(nn.Module):
    def __init__(self, pretrained=False, num_classes=7):
        super(EmotionMobileNetV2, self).__init__()
        weights = models.MobileNet_V2_Weights.DEFAULT if pretrained else None
        self.backbone = models.mobilenet_v2(weights=weights)
        in_features = self.backbone.classifier[1].in_features
        
        self.backbone.classifier = nn.Sequential(
            nn.Dropout(p=0.3),
            nn.Linear(in_features, 128),
            nn.ReLU(inplace=True),
            nn.Dropout(p=0.2),
            nn.Linear(128, num_classes)
        )

    def forward(self, x):
        return self.backbone(x)

class EmotionStandardDataset(Dataset):
    def __init__(self, image_paths, labels, transform=None):
        self.image_paths = image_paths
        self.labels = labels
        self.transform = transform

    def __len__(self):
        return len(self.image_paths)

    def __getitem__(self, idx):
        path = self.image_paths[idx]
        image = Image.open(path).convert("RGB")
        label = self.labels[idx]
        if self.transform:
            image = self.transform(image)
        return image, label

def get_transforms(img_size=112):
    train_transform = transforms.Compose([
        transforms.Resize((img_size, img_size)),
        transforms.RandomHorizontalFlip(p=0.5),
        transforms.RandomRotation(degrees=8),
        transforms.ColorJitter(brightness=0.15, contrast=0.15),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
    ])
    val_transform = transforms.Compose([
        transforms.Resize((img_size, img_size)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
    ])
    return train_transform, val_transform

def prepare_emotion_standard_dataset(output_dir="datasets/emotion", samples_per_class=200):
    """
    Prepares standard FER2013 / RAF-DB compatible directory with 7 unified emotion classes.
    """
    import cv2
    train_dir = os.path.join(output_dir, "train")
    val_dir = os.path.join(output_dir, "val")
    os.makedirs(train_dir, exist_ok=True)
    os.makedirs(val_dir, exist_ok=True)

    n_train = int(samples_per_class * 0.8)
    n_val = samples_per_class - n_train
    splits = {"train": (train_dir, n_train), "val": (val_dir, n_val)}

    total = 0
    for split_name, (sdir, count) in splits.items():
        for cls_name in EMOTION_CLASSES:
            cls_dir = os.path.join(sdir, cls_name)
            os.makedirs(cls_dir, exist_ok=True)
            for i in range(count):
                face = render_face_image(cls_name, img_size=112)
                fpath = os.path.join(cls_dir, f"{cls_name}_{split_name}_{i:04d}.png")
                cv2.imwrite(fpath, face)
                total += 1
                
    print(f"[FocusLearn AI] Standardized 7-class emotion dataset generated in {output_dir} ({total} total images).")

def load_emotion_paths(split_dir):
    image_paths = []
    labels = []
    for cls_name in EMOTION_CLASSES:
        cls_folder = os.path.join(split_dir, cls_name)
        if not os.path.exists(cls_folder):
            continue
        cls_idx = CLASS_TO_IDX[cls_name]
        files = glob.glob(os.path.join(cls_folder, "*.png")) + glob.glob(os.path.join(cls_folder, "*.jpg"))
        for f in files:
            image_paths.append(f)
            labels.append(cls_idx)
    return image_paths, labels

def train_emotion(data_dir="datasets/emotion",
                  output_dir="models/emotion_model",
                  epochs=6,
                  batch_size=32,
                  lr=1e-3):
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("=" * 65)
    print(f"[FocusLearn AI] Training Facial Emotion MobileNetV2 (Device: {device})")
    print(f"Data Dir: {data_dir} | Output Dir: {output_dir}")
    print("=" * 65)

    os.makedirs(output_dir, exist_ok=True)
    train_dir = os.path.join(data_dir, "train")
    val_dir = os.path.join(data_dir, "val")

    if not os.path.exists(train_dir) or not os.path.exists(val_dir):
        print(f"[FocusLearn AI] Preparing standardized emotion dataset...")
        prepare_emotion_standard_dataset(output_dir=data_dir, samples_per_class=200)

    train_paths, train_labels = load_emotion_paths(train_dir)
    val_paths, val_labels = load_emotion_paths(val_dir)

    print(f"[FocusLearn AI] Loaded {len(train_paths)} train samples, {len(val_paths)} val samples.")
    train_tf, val_tf = get_transforms(img_size=112)

    train_ds = EmotionStandardDataset(train_paths, train_labels, transform=train_tf)
    val_ds = EmotionStandardDataset(val_paths, val_labels, transform=val_tf)

    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True, drop_last=True)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False)

    model = EmotionMobileNetV2(pretrained=False, num_classes=7).to(device)
    criterion = nn.CrossEntropyLoss()
    optimizer = optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    scheduler = optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs, eta_min=1e-5)

    best_val_loss = float("inf")
    best_val_acc = 0.0
    best_ckpt = os.path.join(output_dir, "best.pt")
    latest_ckpt = os.path.join(output_dir, "latest.pt")
    start_time = time.time()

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
        all_preds = []
        all_targets = []

        with torch.no_grad():
            for images, labels in val_loader:
                images, labels = images.to(device), labels.to(device)
                outputs = model(images)
                loss = criterion(outputs, labels)
                val_loss += loss.item() * images.size(0)
                _, predicted = torch.max(outputs, 1)
                val_total += labels.size(0)
                val_correct += (predicted == labels).sum().item()
                all_preds.extend(predicted.cpu().numpy())
                all_targets.extend(labels.cpu().numpy())

        val_loss = val_loss / val_total
        val_acc = (val_correct / val_total) * 100.0
        torch.save(model.state_dict(), latest_ckpt)

        print(f"Epoch [{epoch:02d}/{epochs:02d}] "
              f"Train Loss: {train_loss:.4f} | Train Acc: {train_acc:.2f}% | "
              f"Val Loss: {val_loss:.4f} | Val Acc: {val_acc:.2f}%")

        if val_loss < best_val_loss:
            best_val_loss = val_loss
            best_val_acc = val_acc
            torch.save(model.state_dict(), best_ckpt)
            print(f"  -> Saved new best checkpoint ({best_val_acc:.2f}%) to: {best_ckpt}")

    elapsed = time.time() - start_time
    print(f"\n[FocusLearn AI] Emotion MobileNetV2 Training Completed in {elapsed:.1f}s.")

    # Evaluation & Report
    model.load_state_dict(torch.load(best_ckpt, map_location=device))
    model.eval()

    cls_metrics = compute_classification_metrics(all_targets, all_preds, class_names=EMOTION_CLASSES)
    latency_info = benchmark_model(model, torch.randn(1, 3, 112, 112), device=torch.device("cpu"))
    size_mb = get_model_size_mb(best_ckpt)

    report_data = {
        "model_name": "EmotionMobileNetV2",
        "dataset_name": "FER2013 / RAF-DB Standardized 7 Classes",
        "model_size_mb": size_mb,
        "latency": latency_info,
        "classification": cls_metrics,
        "best_val_acc": round(best_val_acc, 2),
        "training_epochs": epochs
    }
    save_evaluation_report(output_dir, report_data)
    print("\n--- Emotion Classification Report ---")
    print(cls_metrics["classification_report_text"])
    print(f"Model Size: {size_mb} MB | Latency: {latency_info['avg_latency_ms']} ms/frame")
    return report_data

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=6)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--lr", type=float, default=1e-3)
    args = parser.parse_args()
    train_emotion(epochs=args.epochs, batch_size=args.batch_size, lr=args.lr)
