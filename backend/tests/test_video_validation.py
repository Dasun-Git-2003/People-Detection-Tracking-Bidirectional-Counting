"""Tests for uploaded video validation (format, size, container, corruption, duration)."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

from app.config import Settings
from app.services.video_validator import (
    VideoValidationError,
    validate_filename,
    validate_uploaded_video,
)


def create_synthetic_mp4(
    output_path: Path,
    width: int = 320,
    height: int = 240,
    fps: float = 15.0,
    num_frames: int = 30,
) -> Path:
    """Create a valid MP4 video file using OpenCV."""
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(output_path), fourcc, fps, (width, height))
    assert writer.isOpened(), "OpenCV VideoWriter failed to open mp4v stream."
    try:
        for idx in range(num_frames):
            frame = np.full((height, width, 3), 24, dtype=np.uint8)
            x = int(20 + (width - 60) * (idx / max(1, num_frames - 1)))
            cv2.rectangle(frame, (x, 60), (x + 30, 180), (60, 200, 120), -1)
            writer.write(frame)
    finally:
        writer.release()
    return output_path


def test_validate_filename_accepts_mp4_only() -> None:
    assert validate_filename("entrance.mp4") == "entrance.mp4"
    assert validate_filename("FOOTAGE.MP4") == "FOOTAGE.MP4"
    assert validate_filename("../../subdir/clip.mp4") == "clip.mp4"

    for bad in ("video.avi", "video.mov", "notes.txt", "", None):
        with pytest.raises(VideoValidationError, match="MP4"):
            validate_filename(bad)


def test_validate_empty_file_rejected(tmp_path: Path) -> None:
    empty = tmp_path / "empty.mp4"
    empty.write_bytes(b"")
    settings = Settings(storage_dir=str(tmp_path))
    with pytest.raises(VideoValidationError, match="empty"):
        validate_uploaded_video(empty, settings)


def test_validate_corrupted_non_mp4_rejected(tmp_path: Path) -> None:
    fake = tmp_path / "fake.mp4"
    fake.write_bytes(b"this is definitely not an mp4 video file" * 10)
    settings = Settings(storage_dir=str(tmp_path))
    with pytest.raises(VideoValidationError, match="valid MP4"):
        validate_uploaded_video(fake, settings)


def test_validate_corrupted_ftyp_header_rejected(tmp_path: Path) -> None:
    corrupted = tmp_path / "corrupt.mp4"
    corrupted.write_bytes(b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00" + b"\xff" * 512)
    settings = Settings(storage_dir=str(tmp_path))
    with pytest.raises(VideoValidationError):
        validate_uploaded_video(corrupted, settings)


def test_validate_oversized_file_rejected(tmp_path: Path) -> None:
    mp4 = create_synthetic_mp4(tmp_path / "ok.mp4", width=320, height=240, num_frames=15)
    settings = Settings(storage_dir=str(tmp_path), max_file_size_mb=1)
    # Create a >1MB file with MP4 header to trigger size check cleanly
    big = tmp_path / "big.mp4"
    big.write_bytes(mp4.read_bytes() + b"\x00" * (1024 * 1024 + 1024))
    with pytest.raises(VideoValidationError, match="file size") as exc_info:
        validate_uploaded_video(big, settings)
    assert exc_info.value.status_code == 413


def test_validate_excessive_duration_rejected(tmp_path: Path) -> None:
    mp4 = create_synthetic_mp4(tmp_path / "long.mp4", fps=15.0, num_frames=45)  # 3.0 seconds
    settings = Settings(storage_dir=str(tmp_path), max_video_duration_seconds=1.5)
    with pytest.raises(VideoValidationError, match="duration"):
        validate_uploaded_video(mp4, settings)


def test_validate_valid_mp4_landscape_and_portrait(tmp_path: Path) -> None:
    settings = Settings(storage_dir=str(tmp_path))

    landscape = create_synthetic_mp4(tmp_path / "land.mp4", width=640, height=360, fps=20.0, num_frames=20)
    meta_l = validate_uploaded_video(landscape, settings)
    assert meta_l.width == 640
    assert meta_l.height == 360
    assert meta_l.frame_count == 20
    assert meta_l.duration_seconds == pytest.approx(1.0, abs=0.15)

    portrait = create_synthetic_mp4(tmp_path / "port.mp4", width=360, height=640, fps=20.0, num_frames=20)
    meta_p = validate_uploaded_video(portrait, settings)
    assert meta_p.width == 360
    assert meta_p.height == 640
