"""Pydantic request schemas with strict coordinate validation and Accuracy Mode presets."""

from __future__ import annotations

import math
import uuid
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

AccuracyMode = Literal["fast", "balanced", "high_accuracy", "custom"]
ModelChoice = Literal["yolo11n.pt", "yolo11s.pt", "yolo11m.pt", "yolo11l.pt", "yolo11x.pt"]
TrackerChoice = Literal["bytetrack", "botsort"]
EnhancementChoice = Literal["none", "clahe", "auto"]


@dataclass(frozen=True)
class EffectiveInferenceParams:
    """Resolved inference and tracking configuration used by VideoProcessor."""

    accuracy_mode: AccuracyMode
    model_name: ModelChoice
    imgsz: int
    confidence: float
    iou_threshold: float
    tracker_type: TrackerChoice
    image_enhancement: EnhancementChoice
    trajectory_smoothing: bool


ACCURACY_MODE_PRESETS: dict[str, dict] = {
    "fast": {
        "model_name": "yolo11n.pt",
        "imgsz": 640,
        "confidence": 0.10,
        "iou_threshold": 0.70,
        "tracker_type": "bytetrack",
        "image_enhancement": "none",
        "trajectory_smoothing": False,
    },
    "balanced": {
        "model_name": "yolo11s.pt",
        "imgsz": 960,
        "confidence": 0.10,
        "iou_threshold": 0.70,
        "tracker_type": "bytetrack",
        "image_enhancement": "none",
        "trajectory_smoothing": False,
    },
    "high_accuracy": {
        "model_name": "yolo11m.pt",
        "imgsz": 1280,
        "confidence": 0.10,
        "iou_threshold": 0.70,
        "tracker_type": "bytetrack",
        "image_enhancement": "auto",
        "trajectory_smoothing": True,
    },
}


class BoundaryConfig(BaseModel):
    """Normalized [0..1] start and end points defining a finite counting line."""

    start: tuple[float, float] = Field(..., description="Normalized [x1, y1] start point in [0, 1].")
    end: tuple[float, float] = Field(..., description="Normalized [x2, y2] end point in [0, 1].")

    @field_validator("start", "end")
    @classmethod
    def _validate_point(cls, value: tuple[float, float]) -> tuple[float, float]:
        x, y = value
        if not (math.isfinite(x) and math.isfinite(y)):
            raise ValueError("Invalid counting boundary: coordinates must be finite numbers.")
        if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
            raise ValueError("Invalid counting boundary: normalized coordinates must be in [0, 1].")
        return (float(x), float(y))

    @model_validator(mode="after")
    def _validate_non_zero_length(self) -> "BoundaryConfig":
        dist = math.hypot(self.end[0] - self.start[0], self.end[1] - self.start[1])
        if dist <= 1e-4:
            raise ValueError("Invalid counting boundary: start and end points must be distinct.")
        return self


class CreateJobRequest(BaseModel):
    """Parameters for launching a video analysis job with Accuracy Mode or Custom tuning."""

    video_id: str = Field(..., description="UUID of a previously uploaded video.")
    boundary: BoundaryConfig
    entry_side: Literal["positive", "negative"] = Field(
        default="positive",
        description="Which side of the directed boundary represents IN.",
    )
    accuracy_mode: AccuracyMode = Field(
        default="balanced",
        description="Preset profile: fast (YOLO11n@640), balanced (YOLO11s@960), high_accuracy (YOLO11m@1280), or custom.",
    )
    model_name: ModelChoice = Field(default="yolo11s.pt")
    imgsz: int = Field(default=960, ge=320, le=1280)
    confidence: float = Field(default=0.10, ge=0.05, le=0.95)
    iou_threshold: float = Field(default=0.70, ge=0.30, le=0.90)
    tracker_type: TrackerChoice = Field(default="bytetrack")
    tolerance_pixels: int | None = Field(default=None, ge=0, le=150)
    anchor_type: Literal["bottom_center", "center"] = Field(default="bottom_center")
    trajectory_smoothing: bool = Field(default=False)
    image_enhancement: EnhancementChoice = Field(default="none")
    debug_mode: bool = Field(default=False)
    show_trajectories: bool = Field(default=False)
    show_confidence: bool = Field(default=False)
    show_tolerance_zone: bool = Field(default=True)
    min_stable_frames: int = Field(default=1, ge=1, le=10)

    @field_validator("video_id")
    @classmethod
    def _validate_uuid(cls, value: str) -> str:
        try:
            uuid.UUID(value)
        except ValueError as exc:
            raise ValueError("Invalid video_id format.") from exc
        return value

    def resolve_effective_params(self) -> EffectiveInferenceParams:
        """Resolve preset defaults for named modes or return explicit custom settings."""
        if self.accuracy_mode != "custom":
            preset = ACCURACY_MODE_PRESETS[self.accuracy_mode]
            return EffectiveInferenceParams(
                accuracy_mode=self.accuracy_mode,
                model_name=preset["model_name"],
                imgsz=preset["imgsz"],
                confidence=preset["confidence"],
                iou_threshold=preset["iou_threshold"],
                tracker_type=preset["tracker_type"],
                image_enhancement=preset["image_enhancement"],
                trajectory_smoothing=preset["trajectory_smoothing"],
            )
        return EffectiveInferenceParams(
            accuracy_mode="custom",
            model_name=self.model_name,
            imgsz=self.imgsz,
            confidence=self.confidence,
            iou_threshold=self.iou_threshold,
            tracker_type=self.tracker_type,
            image_enhancement=self.image_enhancement,
            trajectory_smoothing=self.trajectory_smoothing,
        )
