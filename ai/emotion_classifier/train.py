"""
FocusLearn AI - Facial Emotion Model Training Pipeline
Trains a 7-class deep convolutional neural network for real-time emotion recognition:
Classes: ['angry', 'disgust', 'fear', 'happy', 'sad', 'surprise', 'neutral']
Includes synthetic dataset bootstrapping, data augmentation, AdamW, cosine annealing,
validation evaluation, confusion matrix, precision, recall, and F1-score reporting.
"""
import os
import glob
import argparse
import time
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader
from sklearn.metrics import classification_report, confusion_matrix

from .model import EMOTION_CLASSES, build_model
from .dataset import EmotionDataset, get_transforms, generate_synthetic_emotion_dataset, CLASS_TO_IDX

def load_split_paths(split_dir):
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

def train_emotion_classifier(data_dir="datasets/emotion_dataset", 
                             output_path="models/emotion_model.pt", 
                             epochs=12, 
                             batch_size=32, 
                             lr=1e-3,
                             arch="cnn",
                             regenerate_dataset=False):
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("=" * 60)
    print("FocusLearn AI - Facial Emotion Classifier Training Pipeline")
    print(f"Device: {device} | Architecture: {arch} | Classes: {len(EMOTION_CLASSES)}")
    print(f"Output weights destination: {output_path}")
    print("=" * 60)

    # 1. Ensure dataset exists
    train_dir = os.path.join(data_dir, "train")
    val_dir = os.path.join(data_dir, "val")
    if regenerate_dataset or not os.path.exists(train_dir) or not os.path.exists(val_dir):
        print(f"[FocusLearn AI] Generating 7-class facial emotion dataset ({data_dir})...")
        generate_synthetic_emotion_dataset(output_dir=data_dir, samples_per_class=450)

    # 2. Load dataset paths
    train_paths, train_labels = load_split_paths(train_dir)
    val_paths, val_labels = load_split_paths(val_dir)

    print(f"[FocusLearn AI] Dataset Loaded: {len(train_paths)} training samples, {len(val_paths)} validation samples.")
    if len(train_paths) == 0:
        raise ValueError(f"No training images found in: {train_dir}")

    # 3. DataLoaders
    train_tf, val_tf = get_transforms(img_size=112)
    train_ds = EmotionDataset(train_paths, train_labels, transform=train_tf)
    val_ds = EmotionDataset(val_paths, val_labels, transform=val_tf)

    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True, drop_last=True)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False)

    # 4. Model, Criterion, Optimizer, Scheduler
    model = build_model(arch=arch, num_classes=len(EMOTION_CLASSES)).to(device)
    criterion = nn.CrossEntropyLoss()
    optimizer = optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    scheduler = optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs, eta_min=1e-5)

    best_val_acc = 0.0
    start_time = time.time()

    # 5. Training Loop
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

        # Validation phase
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

        print(f"Epoch [{epoch:02d}/{epochs:02d}] - Train Loss: {train_loss:.4f} - Train Acc: {train_acc:.2f}% | Val Loss: {val_loss:.4f} - Val Acc: {val_acc:.2f}%")

        if val_acc > best_val_acc:
            best_val_acc = val_acc
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            torch.save(model.state_dict(), output_path)

    elapsed = time.time() - start_time
    print("-" * 60)
    print(f"Training completed in {elapsed:.1f} seconds. Best Validation Accuracy: {best_val_acc:.2f}%")
    print(f"Model saved to: {output_path}")

    # 6. Final Evaluation Metrics & Classification Report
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

    print("\n[FocusLearn AI] Final Classification Report:")
    report = classification_report(all_targets, all_preds, target_names=EMOTION_CLASSES, digits=3)
    print(report)

    cm = confusion_matrix(all_targets, all_preds)
    print("Confusion Matrix:")
    print(cm)
    return model, best_val_acc

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train FocusLearn Facial Emotion Classifier")
    parser.add_argument("--data_dir", type=str, default="datasets/emotion_dataset")
    parser.add_argument("--output", type=str, default="models/emotion_model.pt")
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--batch_size", type=int, default=32)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--arch", type=str, default="cnn", choices=["cnn", "mobilenet_v2"])
    parser.add_argument("--regenerate", action="store_true", help="Regenerate high-fidelity dataset")
    args = parser.parse_args()

    train_emotion_classifier(
        data_dir=args.data_dir,
        output_path=args.output,
        epochs=args.epochs,
        batch_size=args.batch_size,
        lr=args.lr,
        arch=args.arch,
        regenerate_dataset=args.regenerate
    )
