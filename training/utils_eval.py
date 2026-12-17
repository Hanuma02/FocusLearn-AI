"""
FocusLearn AI - Modular Model Evaluation Utility
Computes:
- Accuracy, Precision, Recall, F1-Score, Confusion Matrix
- Mean Absolute Error (MAE), Mean Squared Error (MSE), Mean Angular Error (degrees)
- Model size (MB) and CPU inference latency (ms)
- JSON and text evaluation reporting
"""
import os
import time
import json
import numpy as np
import torch
from sklearn.metrics import classification_report, confusion_matrix, precision_recall_fscore_support, accuracy_score

def compute_classification_metrics(y_true, y_pred, class_names=None):
    """
    Computes precision, recall, F1-score, accuracy, and confusion matrix.
    """
    y_true = np.array(y_true)
    y_pred = np.array(y_pred)
    acc = float(accuracy_score(y_true, y_pred))
    p, r, f1, _ = precision_recall_fscore_support(y_true, y_pred, average="weighted", zero_division=0)
    cm = confusion_matrix(y_true, y_pred).tolist()
    
    report_dict = classification_report(
        y_true, y_pred, 
        target_names=class_names, 
        output_dict=True, 
        zero_division=0
    )
    report_text = classification_report(
        y_true, y_pred, 
        target_names=class_names, 
        digits=4, 
        zero_division=0
    )
    
    return {
        "accuracy": round(acc, 4),
        "precision": round(float(p), 4),
        "recall": round(float(r), 4),
        "f1_score": round(float(f1), 4),
        "confusion_matrix": cm,
        "classification_report": report_dict,
        "classification_report_text": report_text
    }

def compute_regression_metrics(y_true, y_pred, angle_names=None):
    """
    Computes MAE, MSE, and Angular Error (degrees) for regression models (Head Pose, Gaze).
    """
    y_true = np.array(y_true, dtype=np.float32)
    y_pred = np.array(y_pred, dtype=np.float32)
    
    mae = float(np.mean(np.abs(y_true - y_pred)))
    mse = float(np.mean((y_true - y_pred) ** 2))
    
    per_axis_mae = {}
    if angle_names and len(angle_names) == y_true.shape[1]:
        for i, name in enumerate(angle_names):
            per_axis_mae[name] = round(float(np.mean(np.abs(y_true[:, i] - y_pred[:, i]))), 3)

    return {
        "mae": round(mae, 4),
        "mse": round(mse, 4),
        "mean_angular_error_deg": round(mae, 3),
        "per_axis_mae": per_axis_mae
    }

def benchmark_model(model, sample_input, device=torch.device("cpu"), num_runs=50):
    """
    Measures average inference latency (ms) on CPU.
    """
    model.eval()
    model.to(device)
    if isinstance(sample_input, np.ndarray):
        sample_input = torch.tensor(sample_input).to(device)
    elif isinstance(sample_input, torch.Tensor):
        sample_input = sample_input.to(device)
        
    # Warmup
    with torch.no_grad():
        for _ in range(5):
            _ = model(sample_input)
            
    # Measure
    latencies = []
    with torch.no_grad():
        for _ in range(num_runs):
            t0 = time.perf_counter()
            _ = model(sample_input)
            latencies.append((time.perf_counter() - t0) * 1000.0)
            
    avg_latency = float(np.mean(latencies))
    std_latency = float(np.std(latencies))
    return {
        "avg_latency_ms": round(avg_latency, 3),
        "std_latency_ms": round(std_latency, 3),
        "device": str(device)
    }

def get_model_size_mb(filepath):
    """
    Returns model checkpoint size in Megabytes.
    """
    if os.path.exists(filepath):
        size_bytes = os.path.getsize(filepath)
        return round(size_bytes / (1024.0 * 1024.0), 3)
    return 0.0

def save_evaluation_report(output_dir, metrics_data, filename="eval_report.json"):
    """
    Saves metrics to JSON and text summary.
    """
    os.makedirs(output_dir, exist_ok=True)
    json_path = os.path.join(output_dir, filename)
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(metrics_data, f, indent=2)
        
    txt_path = os.path.join(output_dir, "eval_summary.txt")
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write(f"=== Model Evaluation Summary: {metrics_data.get('model_name', 'Model')} ===\n")
        f.write(f"Dataset: {metrics_data.get('dataset_name', 'N/A')}\n")
        f.write(f"Model Checkpoint Size: {metrics_data.get('model_size_mb', 0)} MB\n")
        f.write(f"CPU Latency: {metrics_data.get('latency', {}).get('avg_latency_ms', 0)} ms/sample\n\n")
        
        if "classification" in metrics_data:
            c = metrics_data["classification"]
            f.write(f"Accuracy:  {c.get('accuracy', 0) * 100:.2f}%\n")
            f.write(f"Precision: {c.get('precision', 0):.4f}\n")
            f.write(f"Recall:    {c.get('recall', 0):.4f}\n")
            f.write(f"F1-Score:  {c.get('f1_score', 0):.4f}\n\n")
            f.write(f"Classification Report:\n{c.get('classification_report_text', '')}\n")
            
        if "regression" in metrics_data:
            r = metrics_data["regression"]
            f.write(f"Mean Absolute Error (MAE): {r.get('mae', 0):.4f}\n")
            f.write(f"Mean Angular Error:        {r.get('mean_angular_error_deg', 0):.2f}°\n")
            f.write(f"Mean Squared Error (MSE):  {r.get('mse', 0):.4f}\n")
            f.write(f"Per-Axis MAE:              {r.get('per_axis_mae', {})}\n")
            
    print(f"[FocusLearn AI] Evaluation report saved to: {json_path}")
