"""
FocusLearn AI - Head Pose Estimation Architecture
Joint Continuous Regression (Yaw, Pitch, Roll in degrees) + 5-Class Orientation Classifier.
Orientations:
0: facing_forward
1: looking_left
2: looking_right
3: looking_up
4: looking_down
"""
import torch
import torch.nn as nn
from torchvision import models

ORIENTATION_CLASSES = [
    "facing_forward",
    "looking_left",
    "looking_right",
    "looking_up",
    "looking_down"
]

def angles_to_orientation_label(yaw, pitch, yaw_threshold=15.0, pitch_threshold=12.0):
    """
    Deterministically converts continuous angles (degrees) into orientation class index.
    """
    if yaw < -yaw_threshold:
        return 1 # looking_left
    elif yaw > yaw_threshold:
        return 2 # looking_right
    elif pitch > pitch_threshold:
        return 3 # looking_up
    elif pitch < -pitch_threshold:
        return 4 # looking_down
    return 0 # facing_forward

class HeadPoseMobileNet(nn.Module):
    """
    Lightweight, high-speed multi-task network for real-time head pose estimation.
    Backbone: MobileNetV2 with joint continuous regression and orientation classification.
    """
    def __init__(self, pretrained=False, num_classes=5):
        super(HeadPoseMobileNet, self).__init__()
        weights = models.MobileNet_V2_Weights.DEFAULT if pretrained else None
        base = models.mobilenet_v2(weights=weights)
        self.features = base.features
        in_features = base.classifier[1].in_features
        
        self.pool = nn.AdaptiveAvgPool2d((1, 1))
        self.dropout = nn.Dropout(p=0.25)
        
        # Continuous regression head (Yaw, Pitch, Roll in degrees)
        self.regressor = nn.Sequential(
            nn.Linear(in_features, 128),
            nn.ReLU(inplace=True),
            nn.Dropout(p=0.15),
            nn.Linear(128, 3) # [yaw, pitch, roll]
        )
        
        # Categorical orientation head (5 classes)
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
        
        angles = self.regressor(flat)      # [B, 3] continuous yaw, pitch, roll
        logits = self.classifier(flat)    # [B, 5] orientation logits
        return angles, logits

def build_head_pose_model(pretrained=False):
    return HeadPoseMobileNet(pretrained=pretrained, num_classes=5)
