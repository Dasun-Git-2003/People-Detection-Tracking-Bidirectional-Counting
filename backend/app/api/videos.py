"""Video upload and first-frame preview API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse

from app.schemas.responses import VideoUploadResponse
from app.services.job_manager import JobManager, UploadedVideoRecord
from app.services.storage_service import StorageService
from app.services.video_validator import (
    VideoValidationError,
    validate_filename,
    validate_uploaded_video,
)
from app.utils.logger import get_logger
from app.utils.video_utils import extract_first_frame_jpeg

logger = get_logger("api.videos")

router = APIRouter(prefix="/api/videos", tags=["videos"])

UPLOAD_CHUNK_SIZE = 1024 * 1024  # 1 MB streaming chunks


@router.post("/upload", response_model=VideoUploadResponse)
async def upload_video(request: Request, file: UploadFile = File(...)) -> VideoUploadResponse:
    """Validate and store an uploaded MP4 video and generate its first-frame preview."""
    settings = request.app.state.settings
    storage: StorageService = request.app.state.storage
    job_manager: JobManager = request.app.state.job_manager

    try:
        safe_filename = validate_filename(file.filename)
    except VideoValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    video_id = storage.generate_id()
    video_path = storage.upload_video_path(video_id)
    preview_path = storage.preview_image_path(video_id)

    total_written = 0
    try:
        with video_path.open("wb") as out_file:
            while True:
                chunk = await file.read(UPLOAD_CHUNK_SIZE)
                if not chunk:
                    break
                total_written += len(chunk)
                if total_written > settings.max_file_size_bytes:
                    raise VideoValidationError(
                        f"Video exceeds the supported file size limit of {settings.max_file_size_mb} MB.",
                        status_code=413,
                    )
                out_file.write(chunk)

        metadata = validate_uploaded_video(video_path, settings)
        extract_first_frame_jpeg(video_path, preview_path)
    except VideoValidationError as exc:
        storage.cleanup_video(video_id)
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    except Exception as exc:
        logger.exception("Unexpected error during video upload: %s", exc)
        storage.cleanup_video(video_id)
        raise HTTPException(
            status_code=400,
            detail="Unable to decode the uploaded video.",
        ) from exc
    finally:
        await file.close()

    record = UploadedVideoRecord(
        video_id=video_id,
        filename=safe_filename,
        file_path=video_path,
        preview_path=preview_path,
        file_size_bytes=total_written,
        metadata=metadata,
    )
    job_manager.register_video(record)

    logger.info(
        "Uploaded video %s (%s, %dx%d, %.2f fps, %d frames, %d bytes)",
        video_id,
        safe_filename,
        metadata.width,
        metadata.height,
        metadata.fps,
        metadata.frame_count,
        total_written,
    )

    return VideoUploadResponse(
        video_id=video_id,
        filename=safe_filename,
        width=metadata.width,
        height=metadata.height,
        fps=metadata.fps,
        duration_seconds=metadata.duration_seconds,
        frame_count=metadata.frame_count,
        file_size_bytes=total_written,
        preview_url=f"/api/videos/{video_id}/preview",
    )


@router.get("/{video_id}/preview")
async def get_video_preview(video_id: str, request: Request) -> FileResponse:
    """Serve the decoded first frame of an uploaded video for boundary configuration."""
    storage: StorageService = request.app.state.storage
    job_manager: JobManager = request.app.state.job_manager

    try:
        safe_id = storage.validate_uuid(video_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid video ID.") from exc

    record = job_manager.get_video(safe_id)
    if record is None or not record.preview_path.is_file():
        raise HTTPException(status_code=404, detail="Video preview not found.")

    return FileResponse(
        path=record.preview_path,
        media_type="image/jpeg",
        headers={"Cache-Control": "no-store"},
    )


@router.delete("/{video_id}")
async def delete_video(video_id: str, request: Request) -> dict:
    """Clean up an uploaded video and preview when no longer needed."""
    storage: StorageService = request.app.state.storage
    job_manager: JobManager = request.app.state.job_manager

    try:
        safe_id = storage.validate_uuid(video_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid video ID.") from exc

    deleted = job_manager.delete_video(safe_id)
    if not deleted:
        raise HTTPException(
            status_code=404,
            detail="Video not found or currently being processed.",
        )
    return {"video_id": safe_id, "deleted": True}
