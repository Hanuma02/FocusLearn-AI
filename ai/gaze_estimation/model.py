"""
FocusLearn AI - Gaze Estimation Architecture
Supports:
- Continuous Gaze Regression (Pitch, Yaw in degrees)
- 5-Zone Gaze Direction Classification:
  0: center
  1: left
  2: right
  3: up
  4: down
Datasets: MPIIGaze / GazeCapture / ETH-XGaze protocol
"""
import torch
import torch.nn as nn
from torchvision import models

GAZE_CLASSES = ["center", "left", "right", "up", "down"]

def angles_to_gaze_zone(pitch, yaw, yaw_threshold=12.0, pitch_threshold=10.0):
    """
    Converts continuous gaze pitch and yaw angles (degrees) into one of 5 categorical zones.
    """
    if yaw < -yaw_threshold:
        return 1 # left
    elif yaw > yaw_threshold:
        return 2 # right
    elif pitch > pitch_threshold:
        return 3 # up
    elif pitch < -pitch_threshold:
        return 4 # down
    return 0 # center

class GazeMobileNet(nn.Module):
    """
    High-speed gaze estimation network with continuous angular regression and 5-zone classification.
    Processes eye or full-face crops with inference latency < 2ms on CPU.
    """
    def __init__(self, pretrained=False, num_classes=5):
        super(GazeMobileNet, self).__init__()
        weights = models.MobileNet_V2_Weights.DEFAULT if pretrained else None
        base = models.mobilenet_v2(weights=weights)
        self.features = base.features
        in_features = base.classifier[1].in_features
        
        self.pool = nn.AdaptiveAvgPool2d((1, 1))
        self.dropout = nn.Dropout(p=0.25)
        
        # Continuous regression head (Pitch, Yaw in degrees)
        self.regressor = nn.Sequential(
            nn.Linear(in_features, 128),
            nn.ReLU(inplace=True),
            nn.Dropout(p=0.15),
            nn.Linear(128, 2) # [pitch, yaw]
        )
        
        # 5-Zone classification head
        self.classifier = nn.Sequential(
            nn.Linear(in_features, 128),
            nn.ReLU(inplace=True),
            nn.Dropout(p=0.15),
            nn.Linear(128, num_classes)
        )

    def forward(self, x):
        feat = self.features(x)
        feat = self.pool(feat)
        flat = torch.flatten(feat, 1)
        flat = self.dropout(flat)
        
        angles = self.regressor(flat)      # [B, 2] continuous pitch, yaw
        logits = self.classifier(flat)    # [B, 5] 5-zone logits
        return angles, logits

def build_gaze_model(pretrained=False):
    return GazeMobileNet(pretrained=pretrained, num_classes=5)
