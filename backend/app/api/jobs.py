"""Video analysis job creation, status polling, results, video streaming, and CSV export."""

from __future__ import annotations

import csv
import io

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import FileResponse, StreamingResponse

from app.schemas.requests import CreateJobRequest
from app.schemas.responses import (
    CrossingEventResponse,
    DeleteJobResponse,
    EventPosition,
    JobCreatedResponse,
    JobResultsResponse,
    JobStatisticsResponse,
    JobStatusResponse,
)
from app.services.job_manager import JobManager, QueueFullError
from app.services.storage_service import StorageService

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.post("", response_model=JobCreatedResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_job(payload: CreateJobRequest, request: Request) -> JobCreatedResponse:
    """Queue a new background AI video analysis job."""
    job_manager: JobManager = request.app.state.job_manager

    try:
        job = job_manager.create_job(payload)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except QueueFullError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc

    return JobCreatedResponse(
        job_id=job.job_id,
        video_id=job.video_id,
        status=job.status,
        message="Video analysis job queued successfully.",
    )


@router.post("/cancel-active")
async def cancel_active_jobs(request: Request) -> dict:
    """Cancel all currently queued or running jobs so a fresh job can start immediately."""
    job_manager: JobManager = request.app.state.job_manager
    count = job_manager.cancel_active_jobs()
    return {"cancelled_count": count, "message": f"Cancelled {count} active job(s)."}


@router.get("/{job_id}/status", response_model=JobStatusResponse)
async def get_job_status(job_id: str, request: Request) -> JobStatusResponse:
    """Return real-time processing progress for an analysis job."""
    storage: StorageService = request.app.state.storage
    job_manager: JobManager = request.app.state.job_manager

    try:
        safe_id = storage.validate_uuid(job_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid job ID.") from exc

    job = job_manager.get_job(safe_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Processing job not found.")

    return JobStatusResponse(
        job_id=job.job_id,
        status=job.status,
        progress=job.progress,
        processed_frames=job.processed_frames,
        total_frames=job.total_frames,
        stage=job_manager.describe_queue_stage(job),
        elapsed_seconds=job.elapsed_seconds(),
        error=job.error,
    )


@router.get("/{job_id}/results", response_model=JobResultsResponse)
async def get_job_results(job_id: str, request: Request) -> JobResultsResponse:
    """Return final counting statistics and chronological crossing events for a completed job."""
    storage: StorageService = request.app.state.storage
    job_manager: JobManager = request.app.state.job_manager

    try:
        safe_id = storage.validate_uuid(job_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid job ID.") from exc

    job = job_manager.get_job(safe_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Processing job not found.")

    if job.status == "failed":
        raise HTTPException(
            status_code=500,
            detail=job.error or "Video processing failed. Please try again.",
        )

    if job.status != "completed" or job.outcome is None:
        raise HTTPException(
            status_code=409,
            detail=f"Job is currently '{job.status}'. Results are available once processing completes.",
        )

    outcome = job.outcome
    stats = JobStatisticsResponse(
        in_count=outcome.in_count,
        out_count=outcome.out_count,
        total_crossings=outcome.total_crossings,
        processing_time_seconds=outcome.processing_time_seconds,
        inference_time_seconds=outcome.inference_time_seconds,
        average_processing_fps=outcome.average_processing_fps,
        inference_fps=outcome.inference_fps,
        processed_frames=outcome.processed_frames,
        total_frames=outcome.total_frames,
        video_width=outcome.video_width,
        video_height=outcome.video_height,
        video_fps=outcome.video_fps,
        video_duration_seconds=outcome.video_duration_seconds,
        model=outcome.model,
        tracker=outcome.tracker,
        device=outcome.device,
        hardware_name=outcome.hardware_name,
        audio_preserved=outcome.audio_preserved,
        accuracy_mode=outcome.accuracy_mode,
        imgsz=outcome.imgsz,
        iou_threshold=outcome.iou_threshold,
        image_enhancement=outcome.image_enhancement,
        trajectory_smoothing=outcome.trajectory_smoothing,
        debug_mode=outcome.debug_mode,
        raw_detections_total=outcome.raw_detections_total,
        tracked_detections_total=outcome.tracked_detections_total,
        untracked_detections_total=outcome.untracked_detections_total,
        unique_tracks_count=outcome.unique_tracks_count,
        peak_lost_tracks=outcome.peak_lost_tracks,
        peak_memory_mb=outcome.peak_memory_mb,
    )

    events = [
        CrossingEventResponse(
            event_id=ev.event_id,
            track_id=ev.track_id,
            direction=ev.direction,
            frame_index=ev.frame_index,
            timestamp_seconds=round(ev.timestamp_seconds, 4),
            position=EventPosition(
                x=round(ev.position[0], 2),
                y=round(ev.position[1], 2),
            ),
            intersection_timestamp_seconds=(
                round(ev.intersection_timestamp_seconds, 4)
                if ev.intersection_timestamp_seconds is not None
                else None
            ),
        )
        for ev in outcome.events
    ]

    return JobResultsResponse(
        job_id=job.job_id,
        status=job.status,
        video_url=f"/api/jobs/{job.job_id}/video",
        events_csv_url=f"/api/jobs/{job.job_id}/events.csv",
        statistics=stats,
        events=events,
    )


@router.get("/{job_id}/video")
async def get_annotated_video(job_id: str, request: Request) -> FileResponse:
    """Serve the browser-compatible annotated MP4 video with HTTP range support."""
    storage: StorageService = request.app.state.storage
    job_manager: JobManager = request.app.state.job_manager

    try:
        safe_id = storage.validate_uuid(job_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid job ID.") from exc

    job = job_manager.get_job(safe_id)
    if job is None or job.outcome is None or not job.outcome.output_video_path.is_file():
        raise HTTPException(status_code=404, detail="Annotated video not found.")

    return FileResponse(
        path=job.outcome.output_video_path,
        media_type="video/mp4",
        filename=f"flowtrack_{safe_id[:8]}.mp4",
    )


@router.get("/{job_id}/events.csv")
async def download_events_csv(job_id: str, request: Request) -> StreamingResponse:
    """Export actual confirmed crossing events for a completed job as CSV."""
    storage: StorageService = request.app.state.storage
    job_manager: JobManager = request.app.state.job_manager

    try:
        safe_id = storage.validate_uuid(job_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid job ID.") from exc

    job = job_manager.get_job(safe_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Processing job not found.")
    if job.status != "completed" or job.outcome is None:
        raise HTTPException(
            status_code=409,
            detail="CSV export is available only after processing completes.",
        )

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "event_id",
            "track_id",
            "direction",
            "frame_index",
            "timestamp_seconds",
            "position_x",
            "position_y",
            "intersection_timestamp_seconds",
        ]
    )
    for ev in job.outcome.events:
        writer.writerow(
            [
                ev.event_id,
                ev.track_id,
                ev.direction,
                ev.frame_index,
                f"{ev.timestamp_seconds:.4f}",
                f"{ev.position[0]:.2f}",
                f"{ev.position[1]:.2f}",
                (
                    f"{ev.intersection_timestamp_seconds:.4f}"
                    if ev.intersection_timestamp_seconds is not None
                    else ""
                ),
            ]
        )

    csv_bytes = buffer.getvalue().encode("utf-8")
    return StreamingResponse(
        iter([csv_bytes]),
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="flowtrack_events_{safe_id[:8]}.csv"'
        },
    )


@router.delete("/{job_id}", response_model=DeleteJobResponse)
async def delete_job(job_id: str, request: Request) -> DeleteJobResponse:
    """Cancel (if active) and delete a job along with its generated temporary video files."""
    storage: StorageService = request.app.state.storage
    job_manager: JobManager = request.app.state.job_manager

    try:
        safe_id = storage.validate_uuid(job_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid job ID.") from exc

    deleted = job_manager.delete_job(safe_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Processing job not found.")

    return DeleteJobResponse(
        job_id=safe_id,
        deleted=True,
        message="Job and associated temporary outputs cleaned up.",
    )
