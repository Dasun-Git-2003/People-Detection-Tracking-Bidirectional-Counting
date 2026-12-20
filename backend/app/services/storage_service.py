"""Safe UUID-based local storage management for uploaded videos, previews, and outputs."""

from __future__ import annotations

import uuid
from pathlib import Path

from app.utils.logger import get_logger

logger = get_logger("storage")


class StorageService:
    """Manages temporary upload and output files using strict UUID filenames."""

    def __init__(self, upload_dir: Path, output_dir: Path) -> None:
        self.upload_dir = upload_dir.resolve()
        self.output_dir = output_dir.resolve()
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def validate_uuid(identifier: str) -> str:
        """Ensure identifier is a canonical UUID string to prevent path traversal."""
        try:
            return str(uuid.UUID(identifier))
        except ValueError as exc:
            raise ValueError("Invalid resource identifier.") from exc

    @staticmethod
    def generate_id() -> str:
        return str(uuid.uuid4())

    def _safe_child(self, base_dir: Path, filename: str) -> Path:
        candidate = (base_dir / filename).resolve()
        if candidate.parent != base_dir:
            raise ValueError("Unsafe storage path rejected.")
        return candidate

    def upload_video_path(self, video_id: str) -> Path:
        safe_id = self.validate_uuid(video_id)
        return self._safe_child(self.upload_dir, f"{safe_id}.mp4")

    def preview_image_path(self, video_id: str) -> Path:
        safe_id = self.validate_uuid(video_id)
        return self._safe_child(self.upload_dir, f"{safe_id}_preview.jpg")

    def raw_output_path(self, job_id: str) -> Path:
        safe_id = self.validate_uuid(job_id)
        return self._safe_child(self.output_dir, f"{safe_id}_raw.mp4")

    def cfr_temp_path(self, job_id: str) -> Path:
        safe_id = self.validate_uuid(job_id)
        return self._safe_child(self.output_dir, f"{safe_id}_cfr.mp4")

    def final_output_path(self, job_id: str) -> Path:
        safe_id = self.validate_uuid(job_id)
        return self._safe_child(self.output_dir, f"{safe_id}_annotated.mp4")

    def delete_file_quietly(self, path: Path) -> None:
        """Remove a single file if it exists without raising on missing files."""
        try:
            if path.is_file():
                path.unlink()
        except OSError as exc:
            logger.warning("Failed to remove temporary file %s: %s", path.name, exc)

    def cleanup_video(self, video_id: str) -> None:
        self.delete_file_quietly(self.upload_video_path(video_id))
        self.delete_file_quietly(self.preview_image_path(video_id))

    def cleanup_job_outputs(self, job_id: str) -> None:
        self.delete_file_quietly(self.raw_output_path(job_id))
        self.delete_file_quietly(self.cfr_temp_path(job_id))
        self.delete_file_quietly(self.final_output_path(job_id))
