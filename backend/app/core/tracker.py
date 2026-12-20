"""Isolated single-pass YOLO11 detection + ByteTrack/BoT-SORT multi-object tracking session."""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Literal

import numpy as np
import yaml

from app.core.counter import TrackObservation
from app.core.detector import COCO_PERSON_CLASS_ID, PersonDetector, format_model_name
from app.core.geometry import Point

from ultralytics.trackers.bot_sort import BOTSORT
from ultralytics.trackers.byte_tracker import BYTETracker

AnchorType = Literal["bottom_center", "center"]
TrackerType = Literal["bytetrack", "botsort"]

CORE_DIR = Path(__file__).resolve().parent
BYTETRACK_CUSTOM_CONFIG = CORE_DIR / "bytetrack_custom.yaml"
BOTSORT_CUSTOM_CONFIG = CORE_DIR / "botsort_custom.yaml"


@dataclass(frozen=True)
class RawDetection:
    """Raw YOLO person detection (may or may not have an assigned tracking ID)."""

    bbox: tuple[float, float, float, float]
    confidence: float
    center: Point
    bottom_center: Point
    anchor: Point


@dataclass(frozen=True)
class TrackedPerson:
    """Confirmed per-frame person detection with a persistent tracker identity."""

    track_id: int
    bbox: tuple[float, float, float, float]
    confidence: float
    center: Point
    bottom_center: Point
    anchor: Point
    frame_index: int
    timestamp_seconds: float

    def to_observation(self) -> TrackObservation:
        """Convert to the decoupled TrackObservation consumed by BidirectionalCounter."""
        return TrackObservation(
            track_id=self.track_id,
            anchor=self.anchor,
            bbox=self.bbox,
            confidence=self.confidence,
        )


@dataclass(frozen=True)
class FrameTrackingResult:
    """Combined single-frame output separating confirmed tracks from untracked detections."""

    tracked_people: list[TrackedPerson]
    untracked_detections: list[RawDetection]
    raw_detection_count: int
    lost_track_count: int


def compute_anchors(
    bbox: tuple[float, float, float, float],
    anchor_type: AnchorType = "bottom_center",
) -> tuple[Point, Point, Point]:
    """Compute (center, bottom_center, selected_anchor) from an (x1, y1, x2, y2) bounding box."""
    x1, y1, x2, y2 = bbox
    cx = 0.5 * (x1 + x2)
    cy = 0.5 * (y1 + y2)
    center = (cx, cy)
    bottom_center = (cx, y2)
    selected = bottom_center if anchor_type == "bottom_center" else center
    return center, bottom_center, selected


def _load_tracker_args(tracker_type: TrackerType) -> SimpleNamespace:
    cfg_path = BOTSORT_CUSTOM_CONFIG if tracker_type == "botsort" else BYTETRACK_CUSTOM_CONFIG
    with cfg_path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    return SimpleNamespace(**data)


class PersonTrackerSession:
    """
    Isolated per-video YOLO11 + ByteTrack/BoT-SORT tracking session.

    Executes one YOLO forward pass per frame via `model.predict()` and feeds raw person
    detections directly into a dedicated per-job `BYTETracker` or `BOTSORT` instance.
    This guarantees:
    - Zero cross-job tracker contamination (every job owns a fresh tracker instance).
    - Exact visibility into raw detections, confirmed active tracks, untracked detections,
      and lost tracks at zero extra inference cost.
    """

    def __init__(
        self,
        detector: PersonDetector,
        model_name: str | None = None,
        confidence: float = 0.10,
        iou_threshold: float = 0.70,
        imgsz: int = 960,
        max_det: int = 300,
        anchor_type: AnchorType = "bottom_center",
        tracker_type: TrackerType = "bytetrack",
        frame_rate: float = 30.0,
    ) -> None:
        self.detector = detector
        self.model_name = model_name or detector.model_path
        self.model_display_name = format_model_name(self.model_name)
        self.confidence = confidence
        self.iou_threshold = iou_threshold
        self.imgsz = imgsz
        self.max_det = max_det
        self.anchor_type = anchor_type
        self.tracker_type: TrackerType = tracker_type
        self.tracker_display_name = "BoT-SORT" if tracker_type == "botsort" else "ByteTrack"
        self.use_fp16 = detector.hardware.fp16_supported

        # Diagnostics accumulated across the session
        self.total_inference_seconds: float = 0.0
        self.frames_inferred: int = 0
        self.total_raw_detections: int = 0
        self.total_tracked_detections: int = 0
        self.total_untracked_detections: int = 0
        self.unique_track_ids: set[int] = set()
        self.peak_lost_tracks: int = 0

        self._model = self.detector.load(self.model_name)
        tracker_args = _load_tracker_args(tracker_type)
        fps_int = max(1, int(round(frame_rate or 30.0)))
        if tracker_type == "botsort":
            self._tracker = BOTSORT(tracker_args, frame_rate=fps_int)
        else:
            self._tracker = BYTETracker(tracker_args, frame_rate=fps_int)

    def track_frame_detailed(
        self,
        frame: np.ndarray,
        frame_index: int,
        timestamp_seconds: float,
    ) -> FrameTrackingResult:
        """Run YOLO11 detection + tracker association and return confirmed and untracked boxes."""
        t0 = time.perf_counter()
        results = self._model.predict(
            frame,
            classes=[COCO_PERSON_CLASS_ID],
            conf=self.confidence,
            iou=self.iou_threshold,
            imgsz=self.imgsz,
            max_det=self.max_det,
            half=self.use_fp16,
            verbose=False,
            device=self.detector.hardware.device,
        )

        if not results or results[0].boxes is None or len(results[0].boxes) == 0:
            # Advance tracker cleanly on empty frames using NumPy-backed Boxes
            empty_boxes = (
                results[0].boxes.cpu().numpy()
                if (results and results[0].boxes is not None)
                else None
            )
            if empty_boxes is not None:
                self._tracker.update(empty_boxes, frame)
            self.total_inference_seconds += time.perf_counter() - t0
            self.frames_inferred += 1
            lost_n = len(getattr(self._tracker, "lost_stracks", []))
            self.peak_lost_tracks = max(self.peak_lost_tracks, lost_n)
            return FrameTrackingResult([], [], 0, lost_n)

        # IMPORTANT: Ultralytics BYTETracker/BOTSORT expect NumPy-backed Boxes (.cpu().numpy()),
        # otherwise indexing a 1-row NumPy bbox array with a 1-element torch.BoolTensor raises IndexError.
        boxes_np = results[0].boxes.cpu().numpy()
        raw_xyxy = boxes_np.xyxy
        raw_confs = boxes_np.conf.tolist()
        raw_count = len(raw_xyxy)

        tracks_arr = self._tracker.update(boxes_np, frame)
        self.total_inference_seconds += time.perf_counter() - t0
        self.frames_inferred += 1

        tracked_people: list[TrackedPerson] = []
        matched_det_indices: set[int] = set()

        if tracks_arr is not None and len(tracks_arr) > 0:
            for row in tracks_arr:
                bbox = (float(row[0]), float(row[1]), float(row[2]), float(row[3]))
                track_id = int(row[4])
                conf = float(row[5])
                if len(row) >= 8:
                    matched_det_indices.add(int(row[7]))
                center, bottom_center, anchor = compute_anchors(bbox, self.anchor_type)
                tracked_people.append(
                    TrackedPerson(
                        track_id=track_id,
                        bbox=bbox,
                        confidence=conf,
                        center=center,
                        bottom_center=bottom_center,
                        anchor=anchor,
                        frame_index=frame_index,
                        timestamp_seconds=timestamp_seconds,
                    )
                )
                self.unique_track_ids.add(track_id)

        untracked: list[RawDetection] = []
        for idx, (coords, conf) in enumerate(zip(raw_xyxy, raw_confs)):
            if idx in matched_det_indices:
                continue
            bbox = (float(coords[0]), float(coords[1]), float(coords[2]), float(coords[3]))
            center, bottom_center, anchor = compute_anchors(bbox, self.anchor_type)
            untracked.append(
                RawDetection(
                    bbox=bbox,
                    confidence=float(conf),
                    center=center,
                    bottom_center=bottom_center,
                    anchor=anchor,
                )
            )

        lost_n = len(getattr(self._tracker, "lost_stracks", []))
        self.total_raw_detections += raw_count
        self.total_tracked_detections += len(tracked_people)
        self.total_untracked_detections += len(untracked)
        self.peak_lost_tracks = max(self.peak_lost_tracks, lost_n)

        return FrameTrackingResult(
            tracked_people=tracked_people,
            untracked_detections=untracked,
            raw_detection_count=raw_count,
            lost_track_count=lost_n,
        )

    def track_frame(
        self,
        frame: np.ndarray,
        frame_index: int,
        timestamp_seconds: float,
    ) -> list[TrackedPerson]:
        """Backward-compatible helper returning only confirmed tracked people."""
        return self.track_frame_detailed(frame, frame_index, timestamp_seconds).tracked_people

    def close(self) -> None:
        """Release per-job tracker reference cleanly."""
        self._tracker.reset()
