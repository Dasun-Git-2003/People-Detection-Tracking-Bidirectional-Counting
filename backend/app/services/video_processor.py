"""End-to-end video processing service orchestrating enhancement, detection, tracking, counting, and encoding."""

from __future__ import annotations

import math
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import cv2

try:
    import psutil
except ImportError:  # pragma: no cover
    psutil = None  # type: ignore[assignment]

from app.config import Settings
from app.core.annotator import FrameAnnotator
from app.core.counter import BidirectionalCounter, CrossingEvent
from app.core.detector import PersonDetector, format_model_name
from app.core.geometry import normalized_to_pixel, scale_tolerance
from app.core.preprocessing import enhance_frame_for_detection
from app.core.tracker import FrameTrackingResult, PersonTrackerSession
from app.schemas.requests import CreateJobRequest
from app.services.storage_service import StorageService
from app.utils.logger import get_logger
from app.utils.video_utils import (
    VideoMetadata,
    encode_browser_mp4,
    normalize_to_cfr_mp4,
    probe_video_metadata,
)

logger = get_logger("video_processor")

ProgressCallback = Callable[[str, int, int, int, str], None]
CancelCheck = Callable[[], bool]


class JobCancelledError(Exception):
    """Raised internally when a processing job is cancelled mid-flight."""


@dataclass
class ProcessingOutcome:
    """Complete measured output and diagnostics of a finished video processing job."""

    output_video_path: Path
    events: list[CrossingEvent]
    in_count: int
    out_count: int
    total_crossings: int
    processing_time_seconds: float
    inference_time_seconds: float
    average_processing_fps: float
    inference_fps: float
    processed_frames: int
    total_frames: int
    video_width: int
    video_height: int
    video_fps: float
    video_duration_seconds: float
    model: str
    tracker: str
    device: str
    hardware_name: str
    audio_preserved: bool = False
    accuracy_mode: str = "balanced"
    imgsz: int = 960
    iou_threshold: float = 0.70
    image_enhancement: str = "none"
    trajectory_smoothing: bool = False
    debug_mode: bool = False
    raw_detections_total: int = 0
    tracked_detections_total: int = 0
    untracked_detections_total: int = 0
    unique_tracks_count: int = 0
    peak_lost_tracks: int = 0
    peak_memory_mb: float | None = None


def _current_rss_mb() -> float | None:
    if psutil is None:
        return None
    try:
        return round(psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024), 1)
    except Exception:
        return None


def process_video_job(
    job_id: str,
    video_path: Path,
    metadata: VideoMetadata,
    request: CreateJobRequest,
    detector: PersonDetector,
    storage: StorageService,
    settings: Settings,
    on_progress: ProgressCallback,
    is_cancelled: CancelCheck,
) -> ProcessingOutcome:
    """
    Execute the complete computer vision and bidirectional counting pipeline on an uploaded video.

    All OpenCV handles and temporary files are released safely even if errors or cancellations occur.
    """
    start_wall = time.perf_counter()
    effective = request.resolve_effective_params()

    raw_output_path = storage.raw_output_path(job_id)
    cfr_temp_path = storage.cfr_temp_path(job_id)
    final_output_path = storage.final_output_path(job_id)

    working_input = video_path
    effective_meta = metadata
    tracker_session: PersonTrackerSession | None = None
    cap: cv2.VideoCapture | None = None
    writer: cv2.VideoWriter | None = None
    peak_rss_mb = _current_rss_mb()

    try:
        # 1. Normalize variable-frame-rate inputs to CFR so frame timestamps match playback
        if metadata.is_vfr:
            on_progress("processing", 2, 0, metadata.frame_count, "Normalizing variable frame rate")
            normalized = normalize_to_cfr_mp4(video_path, cfr_temp_path, metadata.fps)
            if normalized != video_path:
                working_input = normalized
                effective_meta = probe_video_metadata(working_input)

        if is_cancelled():
            raise JobCancelledError()

        width = effective_meta.width
        height = effective_meta.height
        fps = effective_meta.fps if effective_meta.fps > 0 else 30.0
        total_frames = max(1, effective_meta.frame_count)

        # 2. Convert normalized boundary coordinates into exact pixel coordinates
        p1 = normalized_to_pixel(request.boundary.start, width, height)
        p2 = normalized_to_pixel(request.boundary.end, width, height)

        frame_diagonal = math.hypot(width, height)
        max_jump_distance = max(80.0, settings.default_max_jump_ratio * frame_diagonal)
        effective_tolerance = (
            float(request.tolerance_pixels)
            if request.tolerance_pixels is not None
            else scale_tolerance(float(settings.default_tolerance_pixels), width, height)
        )

        # 3. Initialize isolated tracker session, counting engine, and frame annotator
        model_label = format_model_name(effective.model_name)
        tracker_label = "BoT-SORT" if effective.tracker_type == "botsort" else "ByteTrack"
        on_progress(
            "processing",
            4,
            0,
            total_frames,
            f"Initializing {model_label} ({effective.imgsz}px) and {tracker_label}",
        )
        tracker_session = PersonTrackerSession(
            detector=detector,
            model_name=effective.model_name,
            confidence=effective.confidence,
            iou_threshold=effective.iou_threshold,
            imgsz=effective.imgsz,
            max_det=settings.default_max_det,
            anchor_type=request.anchor_type,
            tracker_type=effective.tracker_type,
            frame_rate=fps,
        )

        counter = BidirectionalCounter(
            p1=p1,
            p2=p2,
            entry_side=request.entry_side,
            tolerance_pixels=effective_tolerance,
            min_stable_frames=request.min_stable_frames,
            max_track_age_frames=settings.default_max_track_age_frames,
            max_jump_distance=max_jump_distance,
            smoothing_alpha=0.65 if effective.trajectory_smoothing else None,
        )

        annotator = FrameAnnotator(
            p1=p1,
            p2=p2,
            entry_side=request.entry_side,
            tolerance_pixels=effective_tolerance,
            show_trajectories=request.show_trajectories,
            show_confidence=request.show_confidence,
            show_tolerance_zone=request.show_tolerance_zone,
            debug_mode=request.debug_mode,
        )

        # 4. Open video stream and temporary writer
        cap = cv2.VideoCapture(str(working_input))
        if not cap.isOpened():
            raise RuntimeError("Unable to open video for processing.")

        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(str(raw_output_path), fourcc, fps, (width, height))
        if not writer.isOpened():
            raise RuntimeError("Unable to initialize temporary video writer.")

        processed_frames = 0
        on_progress(
            "processing",
            5,
            0,
            total_frames,
            f"Detecting and tracking people ({model_label} @ {effective.imgsz}px)",
        )

        while True:
            if is_cancelled():
                raise JobCancelledError()

            ok, frame = cap.read()
            if not ok or frame is None:
                break

            timestamp_seconds = processed_frames / fps

            # Optional gentle preprocessing strictly for detection; annotations draw on clean original frame
            detection_frame = enhance_frame_for_detection(frame, effective.image_enhancement)

            if hasattr(tracker_session, "track_frame_detailed"):
                frame_result: FrameTrackingResult = tracker_session.track_frame_detailed(
                    frame=detection_frame,
                    frame_index=processed_frames,
                    timestamp_seconds=timestamp_seconds,
                )
                tracked_people = frame_result.tracked_people
                untracked_detections = frame_result.untracked_detections
                lost_tracks = frame_result.lost_track_count
            else:
                tracked_people = tracker_session.track_frame(
                    frame=detection_frame,
                    frame_index=processed_frames,
                    timestamp_seconds=timestamp_seconds,
                )
                untracked_detections = []
                lost_tracks = 0

            # Only confirmed tracked identities feed the bidirectional counting engine
            observations = [person.to_observation() for person in tracked_people]
            counter.update(
                frame_index=processed_frames,
                timestamp_seconds=timestamp_seconds,
                observations=observations,
            )

            annotated = annotator.annotate(
                frame=frame,
                tracked_people=tracked_people,
                in_count=counter.in_count,
                out_count=counter.out_count,
                untracked_detections=untracked_detections,
                lost_tracks=lost_tracks,
            )
            writer.write(annotated)

            processed_frames += 1
            if processed_frames % 10 == 0 or processed_frames == 1 or processed_frames == total_frames:
                cur_rss = _current_rss_mb()
                if cur_rss is not None and (peak_rss_mb is None or cur_rss > peak_rss_mb):
                    peak_rss_mb = cur_rss
            ratio = min(1.0, processed_frames / max(total_frames, processed_frames))
            pct = min(88, 5 + int(round(ratio * 83)))
            on_progress(
                "processing",
                pct,
                processed_frames,
                max(total_frames, processed_frames),
                f"Detecting and tracking people ({model_label} @ {effective.imgsz}px)",
            )

        if processed_frames == 0:
            raise RuntimeError("Video contains no readable frames.")

        writer.release()
        writer = None
        cap.release()
        cap = None

        if is_cancelled():
            raise JobCancelledError()

        # 5. Encode browser-compatible H.264 MP4 with faststart metadata
        on_progress(
            "encoding",
            90,
            processed_frames,
            processed_frames,
            "Encoding browser-compatible H.264 video",
        )
        encode_browser_mp4(raw_output_path, final_output_path)

        total_wall = max(1e-6, time.perf_counter() - start_wall)
        inference_time = max(1e-6, tracker_session.total_inference_seconds)
        avg_processing_fps = processed_frames / total_wall
        inference_fps = tracker_session.frames_inferred / inference_time
        actual_duration = processed_frames / fps

        on_progress("completed", 100, processed_frames, processed_frames, "Analysis completed")

        return ProcessingOutcome(
            output_video_path=final_output_path,
            events=counter.events,
            in_count=counter.in_count,
            out_count=counter.out_count,
            total_crossings=counter.total_crossings,
            processing_time_seconds=round(total_wall, 3),
            inference_time_seconds=round(inference_time, 3),
            average_processing_fps=round(avg_processing_fps, 2),
            inference_fps=round(inference_fps, 2),
            processed_frames=processed_frames,
            total_frames=processed_frames,
            video_width=width,
            video_height=height,
            video_fps=round(fps, 4),
            video_duration_seconds=round(actual_duration, 3),
            model=getattr(tracker_session, "model_display_name", model_label),
            tracker=getattr(tracker_session, "tracker_display_name", tracker_label),
            device=detector.hardware.device_label,
            hardware_name=detector.hardware.hardware_name,
            audio_preserved=False,
            accuracy_mode=effective.accuracy_mode,
            imgsz=effective.imgsz,
            iou_threshold=effective.iou_threshold,
            image_enhancement=effective.image_enhancement,
            trajectory_smoothing=effective.trajectory_smoothing,
            debug_mode=request.debug_mode,
            raw_detections_total=getattr(tracker_session, "total_raw_detections", 0),
            tracked_detections_total=getattr(tracker_session, "total_tracked_detections", 0),
            untracked_detections_total=getattr(tracker_session, "total_untracked_detections", 0),
            unique_tracks_count=len(getattr(tracker_session, "unique_track_ids", set())),
            peak_lost_tracks=getattr(tracker_session, "peak_lost_tracks", 0),
            peak_memory_mb=peak_rss_mb,
        )
    except JobCancelledError:
        storage.cleanup_job_outputs(job_id)
        raise
    except Exception:
        storage.cleanup_job_outputs(job_id)
        raise
    finally:
        if writer is not None:
            writer.release()
        if cap is not None:
            cap.release()
        if tracker_session is not None:
            tracker_session.close()
        storage.delete_file_quietly(raw_output_path)
        storage.delete_file_quietly(cfr_temp_path)
