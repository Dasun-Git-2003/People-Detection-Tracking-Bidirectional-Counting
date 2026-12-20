"""Multi-model YOLO11 person detector manager with CUDA / MPS / CPU auto-detection and weight caching."""

from __future__ import annotations

import os
import platform
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Ensure Ultralytics writes config to a writable directory (essential for non-root Docker & sandboxes)
if not os.environ.get("YOLO_CONFIG_DIR"):
    _default_yolo_cfg = Path(tempfile.gettempdir()) / "flowtrack_ultralytics"
    _default_yolo_cfg.mkdir(parents=True, exist_ok=True)
    os.environ["YOLO_CONFIG_DIR"] = str(_default_yolo_cfg)

import torch
from ultralytics import YOLO

from app.utils.logger import get_logger

logger = get_logger("detector")

COCO_PERSON_CLASS_ID = 0

SUPPORTED_MODELS: dict[str, str] = {
    "yolo11n.pt": "YOLO11n",
    "yolo11s.pt": "YOLO11s",
    "yolo11m.pt": "YOLO11m",
    "yolo11l.pt": "YOLO11l",
    "yolo11x.pt": "YOLO11x",
}

BACKEND_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class HardwareInfo:
    """Runtime hardware and inference backend metadata."""

    device: str
    device_label: str
    hardware_name: str
    cpu_count: int
    torch_version: str
    cuda_available: bool
    mps_available: bool
    fp16_supported: bool
    model_name: str


def format_model_name(model_path: str) -> str:
    """Return human-readable display name for a YOLO model filename or path."""
    basename = Path(model_path).name.lower()
    if basename in SUPPORTED_MODELS:
        return SUPPORTED_MODELS[basename]
    return Path(model_path).stem.upper() or "YOLO11s"


def detect_hardware(model_path: str = "yolo11s.pt") -> HardwareInfo:
    """Auto-detect NVIDIA CUDA GPU, Apple MPS, or CPU fallback."""
    cuda_available = bool(torch.cuda.is_available())
    mps_backend = getattr(torch.backends, "mps", None)
    mps_available = bool(mps_backend is not None and mps_backend.is_available())

    if cuda_available:
        device = "cuda:0"
        device_label = "CUDA"
        fp16_supported = True
        try:
            hardware_name = torch.cuda.get_device_name(0)
        except Exception:
            hardware_name = "NVIDIA CUDA GPU"
    elif mps_available:
        device = "mps"
        device_label = "MPS"
        fp16_supported = False
        hardware_name = f"Apple Silicon MPS ({os.cpu_count() or 1} threads)"
    else:
        device = "cpu"
        device_label = "CPU"
        fp16_supported = False
        proc = platform.processor() or platform.machine() or "Generic CPU"
        hardware_name = f"{proc} ({os.cpu_count() or 1} threads)"

    return HardwareInfo(
        device=device,
        device_label=device_label,
        hardware_name=hardware_name,
        cpu_count=os.cpu_count() or 1,
        torch_version=torch.__version__,
        cuda_available=cuda_available,
        mps_available=mps_available,
        fp16_supported=fp16_supported,
        model_name=format_model_name(model_path),
    )


class PersonDetector:
    """
    Thread-safe cache and lifecycle manager for pretrained Ultralytics YOLO11 models.

    Weights are cached by model filename so switching accuracy modes reuses already-loaded
    weights without reloading on every frame or job.
    """

    def __init__(self, model_path: str = "yolo11s.pt") -> None:
        self.model_path = model_path
        self.hardware = detect_hardware(model_path)
        self._models: dict[str, YOLO] = {}
        self._lock = threading.Lock()
        self._threads_configured = False

    def resolve_weights_path(self, model_name: str | None = None) -> str:
        """Resolve a supported YOLO model filename safely into backend/ or an explicit path."""
        target = model_name or self.model_path
        candidate = Path(target)
        if candidate.is_file():
            return str(candidate)

        basename = candidate.name.lower()
        if basename not in SUPPORTED_MODELS:
            raise ValueError(
                f"Unsupported YOLO model '{target}'. Choose one of: {', '.join(SUPPORTED_MODELS)}."
            )

        backend_target = BACKEND_ROOT / basename
        return str(backend_target)

    def load(self, model_name: str | None = None) -> YOLO:
        """Load (or return cached) pretrained YOLO weights in a thread-safe manner."""
        resolved = self.resolve_weights_path(model_name)
        cache_key = Path(resolved).name.lower()

        with self._lock:
            if not self._threads_configured:
                if (
                    not self.hardware.cuda_available
                    and not self.hardware.mps_available
                    and not os.environ.get("TORCH_NUM_THREADS")
                ):
                    optimal_threads = min(4, max(2, (self.hardware.cpu_count // 2) or 1))
                    torch.set_num_threads(optimal_threads)
                self._threads_configured = True

            if cache_key not in self._models:
                logger.info(
                    "Loading %s on %s (%s)",
                    resolved,
                    self.hardware.device_label,
                    self.hardware.hardware_name,
                )
                self._models[cache_key] = YOLO(resolved)
            return self._models[cache_key]

    @property
    def is_loaded(self) -> bool:
        return len(self._models) > 0

    def reset_tracker_state(self, model_name: str | None = None) -> None:
        """Reset any predictor tracker state cached on Ultralytics YOLO instances."""
        with self._lock:
            targets = (
                [self._models[Path(model_name).name.lower()]]
                if model_name and Path(model_name).name.lower() in self._models
                else list(self._models.values())
            )
            for model in targets:
                predictor: Any = getattr(model, "predictor", None)
                if predictor is not None:
                    trackers = getattr(predictor, "trackers", None)
                    if trackers:
                        for trk in trackers:
                            reset_fn = getattr(trk, "reset", None)
                            if callable(reset_fn):
                                reset_fn()
                    model.predictor = None
