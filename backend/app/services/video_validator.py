"""Upload validation service verifying format, size, container signature, and decodable frames."""

from __future__ import annotations

from pathlib import Path

from app.config import Settings
from app.utils.video_utils import VideoMetadata, probe_video_metadata


class VideoValidationError(Exception):
    """Structured user-facing validation failure with HTTP status code."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _has_mp4_container_signature(video_path: Path) -> bool:
    """Inspect initial bytes for an ISO Base Media (`ftyp`) box typical of MP4 containers."""
    try:
        with video_path.open("rb") as fh:
            header = fh.read(32)
        return len(header) >= 12 and b"ftyp" in header[:24]
    except OSError:
        return False


def validate_filename(filename: str | None) -> str:
    """Validate uploaded filename and enforce the .mp4 extension."""
    if not filename or not filename.strip():
        raise VideoValidationError(
            "Unsupported file format. Please upload an MP4 video.", status_code=400
        )
    safe_name = Path(filename).name
    if not safe_name.lower().endswith(".mp4"):
        raise VideoValidationError(
            "Unsupported file format. Please upload an MP4 video.", status_code=400
        )
    return safe_name


def validate_uploaded_video(video_path: Path, settings: Settings) -> VideoMetadata:
    """
    Validate an uploaded file stored on disk before accepting it into the workflow.

    Checks file size, MP4 container signature, actual stream decoding, readable frames,
    resolution bounds (portrait and landscape), and duration limits.
    """
    if not video_path.is_file():
        raise VideoValidationError("Uploaded video file could not be read.", status_code=400)

    size_bytes = video_path.stat().st_size
    if size_bytes == 0:
        raise VideoValidationError(
            "Uploaded file is empty. Please upload a valid MP4 video.", status_code=400
        )

    if size_bytes > settings.max_file_size_bytes:
        raise VideoValidationError(
            f"Video exceeds the supported file size limit of {settings.max_file_size_mb} MB.",
            status_code=413,
        )

    if not _has_mp4_container_signature(video_path):
        raise VideoValidationError(
            "Unsupported file format. The file does not contain a valid MP4 video container.",
            status_code=400,
        )

    try:
        metadata = probe_video_metadata(video_path)
    except ValueError as exc:
        raise VideoValidationError(str(exc), status_code=400) from exc
    except Exception as exc:
        raise VideoValidationError("Unable to decode the uploaded video.", status_code=400) from exc

    if metadata.frame_count <= 0:
        raise VideoValidationError("Video contains no readable frames.", status_code=400)

    if metadata.duration_seconds <= 0:
        raise VideoValidationError("Unable to determine valid video duration.", status_code=400)

    if metadata.duration_seconds > settings.max_video_duration_seconds:
        raise VideoValidationError(
            f"Video duration ({metadata.duration_seconds:.1f}s) exceeds the supported limit "
            f"of {settings.max_video_duration_seconds:.0f} seconds.",
            status_code=400,
        )

    max_dim = max(settings.max_video_width, settings.max_video_height)
    if metadata.width > max_dim or metadata.height > max_dim:
        raise VideoValidationError(
            f"Video resolution ({metadata.width}x{metadata.height}) exceeds the maximum "
            f"supported dimension of {max_dim}px.",
            status_code=400,
        )

    return metadata
