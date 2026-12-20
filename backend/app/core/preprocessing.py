"""Optional gentle frame preprocessing for backlit or low-light footage.

Always preserves original (width, height) dimensions and pixel coordinate space.
"""

from __future__ import annotations

from typing import Literal

import cv2
import numpy as np

ImageEnhancementMode = Literal["none", "clahe", "auto"]


def apply_lab_clahe(frame: np.ndarray, clip_limit: float = 2.0) -> np.ndarray:
    """Apply Contrast Limited Adaptive Histogram Equalization on the LAB luminance channel."""
    lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
    l_ch, a_ch, b_ch = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=(8, 8))
    l_enhanced = clahe.apply(l_ch)
    merged = cv2.merge((l_enhanced, a_ch, b_ch))
    return cv2.cvtColor(merged, cv2.COLOR_LAB2BGR)


def apply_auto_lowlight_enhancement(
    frame: np.ndarray,
    dark_luma_threshold: float = 115.0,
) -> np.ndarray:
    """
    Conditionally lift dark or heavily backlit frames using mild gamma correction + LAB CLAHE.

    Well-lit daylight frames (mean luma >= threshold) are returned untouched to avoid
    degrading pretrained YOLO detection accuracy.
    """
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    mean_luma = float(np.mean(gray))
    if mean_luma >= dark_luma_threshold:
        return frame

    gamma = max(0.68, min(0.92, mean_luma / 125.0))
    lut = np.array([((i / 255.0) ** gamma) * 255.0 for i in range(256)], dtype=np.uint8)
    lifted = cv2.LUT(frame, lut)
    return apply_lab_clahe(lifted, clip_limit=1.8)


def enhance_frame_for_detection(
    frame: np.ndarray,
    mode: ImageEnhancementMode = "none",
) -> np.ndarray:
    """Return a detection-ready BGR frame without changing spatial resolution."""
    if mode == "none":
        return frame
    if mode == "clahe":
        return apply_lab_clahe(frame, clip_limit=2.0)
    if mode == "auto":
        return apply_auto_lowlight_enhancement(frame)
    raise ValueError(f"Unsupported image enhancement mode: {mode}")
