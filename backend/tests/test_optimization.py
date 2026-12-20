"""Unit and integration tests for CV optimization features: presets, preprocessing, debug mode, and trackers."""

from __future__ import annotations

import uuid
from pathlib import Path

import cv2
import numpy as np
import pytest

from app.core.annotator import FrameAnnotator
from app.core.detector import PersonDetector
from app.core.preprocessing import enhance_frame_for_detection
from app.core.tracker import PersonTrackerSession, RawDetection, TrackedPerson
from app.schemas.requests import BoundaryConfig, CreateJobRequest

import ultralytics


def test_accuracy_mode_preset_resolution() -> None:
    vid = str(uuid.uuid4())
    boundary = BoundaryConfig(start=(0.1, 0.5), end=(0.9, 0.5))

    fast = CreateJobRequest(video_id=vid, boundary=boundary, accuracy_mode="fast").resolve_effective_params()
    assert fast.model_name == "yolo11n.pt"
    assert fast.imgsz == 640
    assert fast.tracker_type == "bytetrack"

    balanced = CreateJobRequest(video_id=vid, boundary=boundary, accuracy_mode="balanced").resolve_effective_params()
    assert balanced.model_name == "yolo11s.pt"
    assert balanced.imgsz == 960
    assert balanced.iou_threshold == pytest.approx(0.70)

    high = CreateJobRequest(video_id=vid, boundary=boundary, accuracy_mode="high_accuracy").resolve_effective_params()
    assert high.model_name == "yolo11m.pt"
    assert high.imgsz == 1280
    assert high.image_enhancement == "auto"
    assert high.trajectory_smoothing is True

    custom = CreateJobRequest(
        video_id=vid,
        boundary=boundary,
        accuracy_mode="custom",
        model_name="yolo11s.pt",
        imgsz=960,
        confidence=0.15,
        iou_threshold=0.65,
        tracker_type="botsort",
        image_enhancement="clahe",
        trajectory_smoothing=True,
    ).resolve_effective_params()
    assert custom.tracker_type == "botsort"
    assert custom.confidence == pytest.approx(0.15)
    assert custom.iou_threshold == pytest.approx(0.65)
    assert custom.image_enhancement == "clahe"
    assert custom.trajectory_smoothing is True


def test_preprocessing_preserves_shape_and_skips_bright_frames_in_auto_mode() -> None:
    dark_frame = np.full((240, 320, 3), 45, dtype=np.uint8)
    bright_frame = np.full((240, 320, 3), 180, dtype=np.uint8)

    assert enhance_frame_for_detection(dark_frame, "none") is dark_frame

    clahe_out = enhance_frame_for_detection(dark_frame, "clahe")
    assert clahe_out.shape == dark_frame.shape

    auto_dark = enhance_frame_for_detection(dark_frame, "auto")
    assert auto_dark.shape == dark_frame.shape
    assert float(np.mean(auto_dark)) > float(np.mean(dark_frame))

    # Bright daylight frames must pass through untouched
    auto_bright = enhance_frame_for_detection(bright_frame, "auto")
    assert auto_bright is bright_frame


def test_debug_mode_annotator_renders_confirmed_and_untracked_boxes() -> None:
    frame = np.zeros((360, 640, 3), dtype=np.uint8)
    annot = FrameAnnotator(
        p1=(50.0, 180.0),
        p2=(590.0, 180.0),
        entry_side="positive",
        debug_mode=True,
    )
    confirmed = [
        TrackedPerson(
            track_id=1,
            bbox=(100.0, 80.0, 160.0, 220.0),
            confidence=0.88,
            center=(130.0, 150.0),
            bottom_center=(130.0, 220.0),
            anchor=(130.0, 220.0),
            frame_index=0,
            timestamp_seconds=0.0,
        )
    ]
    untracked = [
        RawDetection(
            bbox=(300.0, 90.0, 350.0, 210.0),
            confidence=0.14,
            center=(325.0, 150.0),
            bottom_center=(325.0, 210.0),
            anchor=(325.0, 210.0),
        )
    ]

    rendered = annot.annotate(
        frame,
        tracked_people=confirmed,
        in_count=0,
        out_count=0,
        untracked_detections=untracked,
        lost_tracks=2,
    )
    assert rendered.shape == frame.shape
    # Verify pixels around the untracked amber box (300, 90) were drawn
    assert int(rendered[90, 325].sum()) > 0
    # Verify pixels around the confirmed green box (100, 80) were drawn
    assert int(rendered[80, 130].sum()) > 0


@pytest.mark.parametrize("tracker_type", ["bytetrack", "botsort"])
def test_tracker_sessions_isolate_ids_and_report_diagnostics(tracker_type: str) -> None:
    asset = Path(ultralytics.__file__).parent / "assets" / "bus.jpg"
    img = cv2.resize(cv2.imread(str(asset)), (640, 480))
    det = PersonDetector("yolo11n.pt")

    s1 = PersonTrackerSession(
        detector=det,
        model_name="yolo11n.pt",
        confidence=0.10,
        iou_threshold=0.70,
        imgsz=640,
        tracker_type=tracker_type,  # type: ignore[arg-type]
    )
    res1 = s1.track_frame_detailed(img, 0, 0.0)
    res2 = s1.track_frame_detailed(img, 1, 1 / 30.0)
    ids_run1 = sorted(p.track_id for p in res2.tracked_people)
    assert res1.raw_detection_count >= 1
    assert s1.total_raw_detections >= s1.total_tracked_detections
    s1.close()

    # Fresh session must start with isolated tracker state
    s2 = PersonTrackerSession(
        detector=det,
        model_name="yolo11n.pt",
        confidence=0.10,
        iou_threshold=0.70,
        imgsz=640,
        tracker_type=tracker_type,  # type: ignore[arg-type]
    )
    res_fresh = s2.track_frame_detailed(img, 0, 0.0)
    ids_run2 = sorted(p.track_id for p in res_fresh.tracked_people)
    s2.close()
    assert len(ids_run1) >= 1 and len(ids_run2) >= 1
    assert ids_run2[0] <= ids_run1[-1]


@pytest.mark.parametrize("tracker_type", ["bytetrack", "botsort"])
def test_tracker_handles_zero_and_single_person_frames_without_index_error(tracker_type: str) -> None:
    """Regression test: 0-detection and 1-detection frames must pass NumPy Boxes to BYTETracker/BOTSORT."""
    asset = Path(ultralytics.__file__).parent / "assets" / "zidane.jpg"
    full = cv2.imread(str(asset))
    assert full is not None
    # Crop left half containing a single person (1 detection) + create an empty black frame (0 detections)
    single_person = cv2.resize(full[:, : full.shape[1] // 2], (640, 480))
    empty_frame = np.zeros((480, 640, 3), dtype=np.uint8)

    det = PersonDetector("yolo11n.pt")
    sess = PersonTrackerSession(
        detector=det,
        model_name="yolo11n.pt",
        confidence=0.25,
        iou_threshold=0.70,
        imgsz=640,
        tracker_type=tracker_type,  # type: ignore[arg-type]
    )
    try:
        r0 = sess.track_frame_detailed(empty_frame, 0, 0.0)
        assert r0.raw_detection_count == 0
        r1 = sess.track_frame_detailed(single_person, 1, 1 / 30.0)
        r2 = sess.track_frame_detailed(single_person, 2, 2 / 30.0)
        assert r1.raw_detection_count >= 1
        assert len(r2.tracked_people) >= 1
    finally:
        sess.close()
