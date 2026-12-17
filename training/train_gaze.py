"""
FocusLearn AI - Dedicated Gaze Estimation Training Pipeline
Datasets: MPIIGaze / GazeCapture / ETH-XGaze
Architecture: GazeMobileNet (Multi-task Continuous Regression + 5-Zone Categorical Gaze)
"""
import os
import sys
import json
import time
import argparse
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from ai.gaze_estimation.model import build_gaze_model, GAZE_CLASSES
from ai.gaze_estimation.dataset import GazeDataset, get_transforms, prepare_gaze_dataset
from training.utils_eval import (
    compute_classification_metrics,
    compute_regression_metrics,
    benchmark_model,
    get_model_size_mb,
    save_evaluation_report
)

def load_gaze_split(split_dir):
    meta_path = os.path.join(split_dir, "meta.json")
    if not os.path.exists(meta_path):
        return [], [], [], []
    with open(meta_path, "r") as f:
        meta = json.load(f)
    paths = [os.path.join(split_dir, item["file"]) for item in meta]
    angles = [[item["pitch"], item["yaw"]] for item in meta]
    labels = [item["zone"] for item in meta]
    subjects = [item.get("subject", "p00") for item in meta]
    return paths, angles, labels, subjects

def train_gaze(data_dir="datasets/gaze",
               output_dir="models/gaze_model",
               epochs=6,
               batch_size=32,
               lr=1e-3):
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("=" * 65)
    print(f"[FocusLearn AI] Training Gaze Estimation Model (Device: {device})")
    print(f"Data Dir: {data_dir} | Output Dir: {output_dir}")
    print("=" * 65)

    os.makedirs(output_dir, exist_ok=True)
    train_dir = os.path.join(data_dir, "train")
    val_dir = os.path.join(data_dir, "val")

    if not os.path.exists(os.path.join(train_dir, "meta.json")) or not os.path.exists(os.path.join(val_dir, "meta.json")):
        print(f"[FocusLearn AI] Generating / Preparing Gaze dataset in {data_dir}...")
        prepare_gaze_dataset(output_dir=data_dir, num_samples=1200)

    train_paths, train_angles, train_labels, train_subs = load_gaze_split(train_dir)
    val_paths, val_angles, val_labels, val_subs = load_gaze_split(val_dir)

    print(f"[FocusLearn AI] Loaded {len(train_paths)} train samples, {len(val_paths)} val samples.")
    train_tf, val_tf = get_transforms(img_size=64)

    train_ds = GazeDataset(train_paths, train_angles, train_labels, subjects=train_subs, transform=train_tf)
    val_ds = GazeDataset(val_paths, val_angles, val_labels, subjects=val_subs, transform=val_tf)

    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True, drop_last=True)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False)

    model = build_gaze_model(pretrained=False).to(device)
    reg_criterion = nn.SmoothL1Loss()
    cls_criterion = nn.CrossEntropyLoss()
    
    optimizer = optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    scheduler = optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs, eta_min=1e-5)

    best_loss = float("inf")
    best_ckpt = os.path.join(output_dir, "best.pt")
    latest_ckpt = os.path.join(output_dir, "latest.pt")
    start_time = time.time()

    for epoch in range(1, epochs + 1):
        model.train()
        train_loss = 0.0
        total_samples = 0

        for images, angles_gt, labels_gt in train_loader:
            images = images.to(device)
            angles_gt = angles_gt.to(device)
            labels_gt = labels_gt.to(device)

            optimizer.zero_grad()
            angles_pred, logits_pred = model(images)

            loss_reg = reg_criterion(angles_pred, angles_gt)
            loss_cls = cls_criterion(logits_pred, labels_gt)
            loss = loss_reg + 0.5 * loss_cls

            loss.backward()
            optimizer.step()

            bs = images.size(0)
            train_loss += loss.item() * bs
            total_samples += bs

        scheduler.step()
        train_loss /= total_samples

        # Validation
        model.eval()
        val_loss = 0.0
        val_samples = 0
        all_pred_angles = []
        all_true_angles = []
        all_pred_labels = []
        all_true_labels = []

        with torch.no_grad():
            for images, angles_gt, labels_gt in val_loader:
                images = images.to(device)
                angles_gt = angles_gt.to(device)
                labels_gt = labels_gt.to(device)

                angles_pred, logits_pred = model(images)
                loss_reg = reg_criterion(angles_pred, angles_gt)
                loss_cls = cls_criterion(logits_pred, labels_gt)
                loss = loss_reg + 0.5 * loss_cls

                bs = images.size(0)
                val_loss += loss.item() * bs
                val_samples += bs

                all_pred_angles.extend(angles_pred.cpu().numpy())
                all_true_angles.extend(angles_gt.cpu().numpy())
                all_pred_labels.extend(torch.argmax(logits_pred, dim=1).cpu().numpy())
                all_true_labels.extend(labels_gt.cpu().numpy())

        val_loss /= val_samples
        torch.save(model.state_dict(), latest_ckpt)

        val_mae = float(np.mean(np.abs(np.array(all_true_angles) - np.array(all_pred_angles))))
        val_acc = float(np.mean(np.array(all_true_labels) == np.array(all_pred_labels))) * 100.0

        print(f"Epoch [{epoch:02d}/{epochs:02d}] "
              f"Train Loss: {train_loss:.4f} | Val Loss: {val_loss:.4f} | "
              f"Val Gaze MAE: {val_mae:.2f}° | Val Zone Acc: {val_acc:.1f}%")

        if val_loss < best_loss:
            best_loss = val_loss
            torch.save(model.state_dict(), best_ckpt)
            print(f"  -> Saved new best checkpoint to {best_ckpt}")

    elapsed = time.time() - start_time
    print(f"\n[FocusLearn AI] Gaze Training Completed in {elapsed:.1f}s.")

    # Full Evaluation & Report Generation
    model.load_state_dict(torch.load(best_ckpt, map_location=device))
    model.eval()
    
    cls_metrics = compute_classification_metrics(all_true_labels, all_pred_labels, class_names=GAZE_CLASSES)
    reg_metrics = compute_regression_metrics(all_true_angles, all_pred_angles, angle_names=["pitch", "yaw"])
    latency_info = benchmark_model(model, torch.randn(1, 3, 64, 64), device=torch.device("cpu"))
    size_mb = get_model_size_mb(best_ckpt)

    report_data = {
        "model_name": "GazeMobileNet",
        "dataset_name": "MPIIGaze / GazeCapture Protocol",
        "model_size_mb": size_mb,
        "latency": latency_info,
        "classification": cls_metrics,
        "regression": reg_metrics,
        "training_epochs": epochs,
        "subject_independent": True
    }
    save_evaluation_report(output_dir, report_data)
    print("\n--- Gaze Zone Classification Report ---")
    print(cls_metrics["classification_report_text"])
    print(f"Mean Angular Error: {reg_metrics['mean_angular_error_deg']}°")
    print(f"Model Size: {size_mb} MB | Latency: {latency_info['avg_latency_ms']} ms/frame")
    return report_data

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=6)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--lr", type=float, default=1e-3)
    args = parser.parse_args()
    train_gaze(epochs=args.epochs, batch_size=args.batch_size, lr=args.lr)
