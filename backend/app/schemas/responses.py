"""Pydantic response schemas for FlowTrack AI REST API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

JobStatusType = Literal[
    "queued",
    "processing",
    "encoding",
    "completed",
    "failed",
    "cancelled",
]


class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    model: str
    tracker: str
    device: str
    hardware_name: str
    cuda_available: bool
    ffmpeg_available: bool
    max_file_size_mb: int
    max_video_duration_seconds: float
    github_repo_url: str


class VideoUploadResponse(BaseModel):
    video_id: str
    filename: str
    width: int
    height: int
    fps: float
    duration_seconds: float
    frame_count: int
    file_size_bytes: int
    preview_url: str


class JobCreatedResponse(BaseModel):
    job_id: str
    video_id: str
    status: JobStatusType
    message: str


class JobStatusResponse(BaseModel):
    job_id: str
    status: JobStatusType
    progress: int
    processed_frames: int
    total_frames: int
    stage: str
    elapsed_seconds: float
    error: str | None = None


class EventPosition(BaseModel):
    x: float
    y: float


class CrossingEventResponse(BaseModel):
    event_id: str
    track_id: int
    direction: Literal["IN", "OUT"]
    frame_index: int
    timestamp_seconds: float
    position: EventPosition
    intersection_timestamp_seconds: float | None = None


class JobStatisticsResponse(BaseModel):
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
    audio_preserved: bool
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


class JobResultsResponse(BaseModel):
    job_id: str
    status: JobStatusType
    video_url: str
    events_csv_url: str
    statistics: JobStatisticsResponse
    events: list[CrossingEventResponse]


class DeleteJobResponse(BaseModel):
    job_id: str
    deleted: bool
    message: str
