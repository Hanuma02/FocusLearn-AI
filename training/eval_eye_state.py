"""
FocusLearn AI - Evaluate Eye State Model (224x224)
Computes metrics and generates models/eye_state_model/eval_report.json
"""
import os
import sys
import torch
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from training.train_eye_state import MobileNetV2Eye224, EyeState224Dataset, load_split_paths, get_transforms_224, CLASSES
from training.utils_eval import compute_classification_metrics, benchmark_model, get_model_size_mb, save_evaluation_report

def evaluate():
    output_dir = "models/eye_state_model"
    best_ckpt = os.path.join(output_dir, "best.pt")
    if not os.path.exists(best_ckpt):
        print("Checkpoint not found:", best_ckpt)
        return

    device = torch.device("cpu")
    val_paths, val_labels = load_split_paths("datasets/mrl_dataset/val")
    _, val_tf = get_transforms_224()
    val_ds = EyeState224Dataset(val_paths, val_labels, transform=val_tf)
    loader = torch.utils.data.DataLoader(val_ds, batch_size=32, shuffle=False)

    model = MobileNetV2Eye224(pretrained=False, num_classes=2).to(device)
    model.load_state_dict(torch.load(best_ckpt, map_location=device))
    model.eval()

    all_preds = []
    all_targets = []
    with torch.no_grad():
        for images, labels in loader:
            outputs = model(images)
            _, predicted = torch.max(outputs, 1)
            all_preds.extend(predicted.numpy())
            all_targets.extend(labels.numpy())

    cls_metrics = compute_classification_metrics(all_targets, all_preds, class_names=CLASSES)
    latency_info = benchmark_model(model, torch.randn(1, 3, 224, 224), device=device)
    size_mb = get_model_size_mb(best_ckpt)

    report_data = {
        "model_name": "MobileNetV2Eye224",
        "dataset_name": "MRL Eye Dataset + CEW Protocol",
        "input_resolution": "224x224",
        "optimizer": "Adam (lr=1e-4)",
        "model_size_mb": size_mb,
        "latency": latency_info,
        "classification": cls_metrics,
        "best_val_acc": round(cls_metrics["accuracy"] * 100.0, 2)
    }
    save_evaluation_report(output_dir, report_data)
    print("--- 224x224 Eye State Model Evaluation ---")
    print(cls_metrics["classification_report_text"])
    print(f"Model Size: {size_mb} MB | Latency: {latency_info['avg_latency_ms']} ms/frame")

if __name__ == "__main__":
    evaluate()
