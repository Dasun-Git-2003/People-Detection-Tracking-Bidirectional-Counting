"""Centralized environment-driven configuration for FlowTrack AI."""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "FlowTrack AI"
    app_version: str = "1.0.0"
    host: str = "0.0.0.0"
    port: int = 7860
    log_level: str = "INFO"
    github_repo_url: str = (
        "https://github.com/Dasun-Git-2003/People-Detection-Tracking-Bidirectional-Counting"
    )

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:7860"

    storage_dir: str = str(PROJECT_ROOT / "storage")
    max_file_size_mb: int = 200
    max_video_duration_seconds: float = 300.0
    max_video_width: int = 1920
    max_video_height: int = 1920
    max_queue_size: int = 5

    yolo_model_path: str = "yolo11s.pt"
    default_confidence: float = 0.1
    default_iou_threshold: float = 0.70
    default_imgsz: int = 960
    default_max_det: int = 300
    default_tolerance_pixels: int = 15
    default_max_track_age_frames: int = 60
    default_max_jump_ratio: float = 0.25

    @property
    def storage_path(self) -> Path:
        path = Path(self.storage_dir)
        if not path.is_absolute():
            path = (PROJECT_ROOT / path).resolve()
        return path

    @property
    def upload_dir(self) -> Path:
        return self.storage_path / "uploads"

    @property
    def output_dir(self) -> Path:
        return self.storage_path / "outputs"

    @property
    def max_file_size_bytes(self) -> int:
        return self.max_file_size_mb * 1024 * 1024

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def resolved_model_path(self) -> str:
        candidate = Path(self.yolo_model_path)
        if candidate.is_absolute() or candidate.is_file():
            return str(candidate)
        backend_candidate = PROJECT_ROOT / "backend" / self.yolo_model_path
        if backend_candidate.is_file():
            return str(backend_candidate)
        return self.yolo_model_path

    @property
    def frontend_dist_dir(self) -> Path:
        return PROJECT_ROOT / "frontend" / "dist"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
