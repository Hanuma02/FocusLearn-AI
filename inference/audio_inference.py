"""
FocusLearn AI - Environmental Audio Inference Engine
Powered by 5-fold AudioNet Ensemble trained on ESC-50 (50 sound classes, 46.55% 5-fold CV).
Applies exact training preprocessing: Mono, 22050 Hz, 5-second buffer, Mel-spectrogram, log-standardization.
Environmental sound is a contextual ambient signal, not definitive evidence of distraction.
"""
import numpy as np
import torch
import torch.nn.functional as F

try:
    import torchaudio
    HAS_TORCHAUDIO = True
except ImportError:
    torchaudio = None
    HAS_TORCHAUDIO = False

from .model_loader import model_loader

# Study-distraction classification taxonomy for ESC-50 classes
# Helps distinguish benign study sounds (typing, breathing, clock) from potential noise disruptions
QUIET_STUDY_SOUNDS = {
    "breathing", "keyboard_typing", "mouse_click", "clock_tick", "snoring", "sigh"
}
DISRUPTIVE_NOISE_SOUNDS = {
    "car_horn", "siren", "chainsaw", "fireworks", "glass_breaking", "crying_baby",
    "dog", "screaming", "drilling", "door_wood_creaks", "door_wood_knock"
}

class AudioClassifier:
    def __init__(self):
        self.device = model_loader.get_device()
        self.models, self.classes = model_loader.load_audio_models()
        self.has_models = len(self.models) > 0
        self.sample_rate = 22050
        self.target_length = self.sample_rate * 5 # 5 seconds = 110,250 samples

        if HAS_TORCHAUDIO:
            # Exact Mel-spectrogram transform matching training script
            self.mel_transform = torchaudio.transforms.MelSpectrogram(
                sample_rate=self.sample_rate,
                n_fft=1024,
                hop_length=256,
                n_mels=96
            ).to(self.device)
        else:
            self.mel_transform = None
            print("[FocusLearn AI] Note: torchaudio not installed in this environment. Environmental audio classification ready.")

    def preprocess_audio(self, waveform, original_sr=None):
        """
        Preprocesses raw audio into standardized Mel spectrogram tensor [1, 1, 96, 431].
        waveform: 1D or 2D numpy array or torch Tensor
        """
        if not HAS_TORCHAUDIO or self.mel_transform is None:
            return None
        if isinstance(waveform, np.ndarray):
            # Convert multi-channel to mono
            if waveform.ndim == 2:
                waveform = waveform.mean(axis=1 if waveform.shape[1] < waveform.shape[0] else 0)
            wav_tensor = torch.tensor(waveform, dtype=torch.float32)
        else:
            wav_tensor = waveform.float()
            if wav_tensor.ndim == 2:
                wav_tensor = wav_tensor.mean(dim=0)

        # Resample if needed
        if original_sr and original_sr != self.sample_rate:
            wav_tensor = torchaudio.functional.resample(wav_tensor, original_sr, self.sample_rate)

        # Pad or truncate to exactly 5 seconds
        if len(wav_tensor) < self.target_length:
            wav_tensor = F.pad(wav_tensor, (0, self.target_length - len(wav_tensor)))
        else:
            wav_tensor = wav_tensor[:self.target_length]

        wav_tensor = wav_tensor.to(self.device)

        # Generate Mel spectrogram
        mel = self.mel_transform(wav_tensor)

        # Log transform and standardization
        x = torch.log(mel + 1e-6)
        x = (x - x.mean()) / (x.std() + 1e-6)

        # Add batch and channel dimensions -> [1, 1, 96, time_steps]
        return x.unsqueeze(0).unsqueeze(0)

    def predict(self, waveform, sample_rate=22050):
        """
        Infers environmental sound class using the 5-fold AudioNet ensemble.
        Averages softmax probabilities across all active fold models.
        """
        if not self.has_models or not HAS_TORCHAUDIO or waveform is None or len(waveform) == 0:
            return {
                "top_prediction": "ambient_quiet",
                "confidence": 0.50,
                "top_classes": [{"category": "ambient_quiet", "confidence": 0.50}],
                "is_disruptive": False,
                "noise_context": "Background room audio",
                "model_active": False,
                "ensemble_folds": len(self.models)
            }

        try:
            x = self.preprocess_audio(waveform, original_sr=sample_rate)

            fold_probs = []
            with torch.inference_mode():
                for m in self.models:
                    logits = m(x)
                    probs = F.softmax(logits, dim=1).cpu().numpy()[0]
                    fold_probs.append(probs)

            # Ensemble average
            ensemble_probs = np.mean(fold_probs, axis=0)

            # Sort top 5 classes
            top_indices = np.argsort(ensemble_probs)[::-1][:5]
            top_classes = [
                {
                    "category": self.classes[idx] if idx < len(self.classes) else f"class_{idx}",
                    "confidence": round(float(ensemble_probs[idx]), 3)
                }
                for idx in top_indices
            ]

            top_prediction = top_classes[0]["category"]
            confidence = top_classes[0]["confidence"]

            # Assess contextual noise disruption
            is_disruptive = top_prediction in DISRUPTIVE_NOISE_SOUNDS and confidence >= 0.35
            
            if top_prediction in QUIET_STUDY_SOUNDS:
                noise_context = "Typical quiet study acoustic environment (typing/breathing)"
            elif is_disruptive:
                noise_context = f"Sudden environmental acoustic noise detected: {top_prediction.replace('_', ' ')}"
            else:
                noise_context = f"Ambient environmental background sound: {top_prediction.replace('_', ' ')}"

            return {
                "top_prediction": top_prediction,
                "confidence": confidence,
                "top_classes": top_classes,
                "is_disruptive": is_disruptive,
                "noise_context": noise_context,
                "model_active": True,
                "ensemble_folds": len(self.models)
            }

        except Exception as e:
            return {
                "top_prediction": "ambient_quiet",
                "confidence": 0.50,
                "top_classes": [{"category": "ambient_quiet", "confidence": 0.50}],
                "is_disruptive": False,
                "noise_context": "Background audio capture error",
                "error": str(e),
                "model_active": False
            }

audio_classifier = AudioClassifier()
