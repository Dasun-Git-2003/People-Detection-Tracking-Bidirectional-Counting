"""FFmpeg, FFprobe, and OpenCV video inspection and encoding helpers."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import cv2

from app.utils.logger import get_logger

logger = get_logger("video_utils")


@dataclass(frozen=True)
class VideoMetadata:
    """Verified video stream metadata extracted from the actual container/decoder."""

    width: int
    height: int
    fps: float
    frame_count: int
    duration_seconds: float
    codec_name: str | None = None
    is_vfr: bool = False


def find_binary(name: str) -> str | None:
    """Locate an executable such as `ffmpeg` or `ffprobe` on PATH or inside the active Python env."""
    found = shutil.which(name)
    if found:
        return found

    exe_dir = Path(sys.executable).resolve().parent
    candidates = [
        exe_dir / name,
        exe_dir / f"{name}.exe",
        exe_dir / "Library" / "bin" / name,
        exe_dir / "Library" / "bin" / f"{name}.exe",
        exe_dir / "bin" / name,
    ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return None


def is_ffmpeg_available() -> bool:
    """Return True if an ffmpeg executable can be resolved."""
    return find_binary("ffmpeg") is not None


def _parse_rate(rate_str: str | None) -> float | None:
    if not rate_str or rate_str in ("0/0", "N/A"):
        return None
    if "/" in rate_str:
        num, den = rate_str.split("/", 1)
        try:
            n, d = float(num), float(den)
            return n / d if d != 0 else None
        except ValueError:
            return None
    try:
        return float(rate_str)
    except ValueError:
        return None


def _run_ffprobe(video_path: Path) -> dict | None:
    ffprobe = find_binary("ffprobe")
    if not ffprobe:
        return None
    cmd = [
        ffprobe,
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=codec_name,width,height,r_frame_rate,avg_frame_rate,nb_frames,duration:format=format_name,duration",
        "-of",
        "json",
        str(video_path),
    ]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            return None
        return json.loads(proc.stdout)
    except Exception as exc:
        logger.warning("ffprobe inspection failed for %s: %s", video_path.name, exc)
        return None


def probe_video_metadata(video_path: Path) -> VideoMetadata:
    """
    Verify that `video_path` is a readable video with at least one decodable frame
    and return accurate resolution, FPS, frame count, and duration.
    """
    probe_data = _run_ffprobe(video_path)
    codec_name: str | None = None
    is_vfr = False
    probe_fps: float | None = None
    probe_duration: float | None = None
    probe_frames: int | None = None

    if probe_data:
        streams = probe_data.get("streams") or []
        if not streams:
            raise ValueError("Unable to decode the uploaded video: no video stream found.")
        stream = streams[0]
        codec_name = stream.get("codec_name")
        r_fps = _parse_rate(stream.get("r_frame_rate"))
        avg_fps = _parse_rate(stream.get("avg_frame_rate"))
        if r_fps and avg_fps and r_fps > 0 and avg_fps > 0:
            if abs(r_fps - avg_fps) / max(r_fps, avg_fps) > 0.05:
                is_vfr = True
            probe_fps = avg_fps
        else:
            probe_fps = avg_fps or r_fps

        nb_raw = stream.get("nb_frames")
        if nb_raw and str(nb_raw).isdigit():
            probe_frames = int(nb_raw)

        dur_raw = stream.get("duration") or (probe_data.get("format") or {}).get("duration")
        if dur_raw and dur_raw != "N/A":
            try:
                probe_duration = float(dur_raw)
            except ValueError:
                probe_duration = None

    cap = cv2.VideoCapture(str(video_path))
    try:
        if not cap.isOpened():
            raise ValueError("Unable to decode the uploaded video.")

        ok, first_frame = cap.read()
        if not ok or first_frame is None or first_frame.size == 0:
            raise ValueError("Video contains no readable frames.")

        height, width = first_frame.shape[:2]
        if width <= 0 or height <= 0:
            raise ValueError("Unable to determine valid video dimensions.")

        cv_fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        fps = probe_fps if (probe_fps and 0.5 <= probe_fps <= 240.0) else cv_fps
        if not (0.5 <= fps <= 240.0):
            fps = 30.0

        cv_frame_count = int(round(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0))
        frame_count = probe_frames if (probe_frames and probe_frames > 0) else cv_frame_count

        if frame_count <= 0:
            # Fallback: count remaining decodable frames explicitly
            count = 1
            while True:
                ok_next, _ = cap.read()
                if not ok_next:
                    break
                count += 1
            frame_count = count

        duration_seconds = (
            probe_duration
            if (probe_duration and probe_duration > 0)
            else (frame_count / fps)
        )

        return VideoMetadata(
            width=int(width),
            height=int(height),
            fps=round(float(fps), 4),
            frame_count=int(frame_count),
            duration_seconds=round(float(duration_seconds), 4),
            codec_name=codec_name,
            is_vfr=is_vfr,
        )
    finally:
        cap.release()


def extract_first_frame_jpeg(video_path: Path, output_jpeg: Path) -> Path:
    """Decode the first frame of `video_path` and write it as a JPEG preview image."""
    cap = cv2.VideoCapture(str(video_path))
    try:
        if not cap.isOpened():
            raise ValueError("Unable to decode the uploaded video.")
        ok, frame = cap.read()
        if not ok or frame is None:
            raise ValueError("Video contains no readable frames.")
        output_jpeg.parent.mkdir(parents=True, exist_ok=True)
        written = cv2.imwrite(str(output_jpeg), frame, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
        if not written:
            raise RuntimeError("Failed to write preview frame image.")
        return output_jpeg
    finally:
        cap.release()


def normalize_to_cfr_mp4(input_path: Path, output_path: Path, target_fps: float) -> Path:
    """Normalize a variable-frame-rate video to a constant-frame-rate MP4 for exact timestamps."""
    ffmpeg = find_binary("ffmpeg")
    if not ffmpeg:
        return input_path
    cmd = [
        ffmpeg,
        "-y",
        "-i",
        str(input_path),
        "-vf",
        f"fps={target_fps:.4f}",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-an",
        str(output_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600, check=False)
    if proc.returncode != 0 or not output_path.is_file():
        logger.warning("CFR normalization failed (%s); falling back to original stream.", proc.stderr[-300:])
        return input_path
    return output_path


def encode_browser_mp4(input_path: Path, output_path: Path) -> Path:
    """
    Encode `input_path` into a browser-compatible H.264 / yuv420p MP4 with fast-start metadata.

    Audio is stripped (`-an`) because FlowTrack AI exports visual analytics footage.
    """
    ffmpeg = find_binary("ffmpeg")
    if not ffmpeg:
        raise RuntimeError(
            "FFmpeg executable not found. Install FFmpeg to encode browser-compatible MP4 output."
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg,
        "-y",
        "-i",
        str(input_path),
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "23",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        "-an",
        str(output_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=900, check=False)
    if proc.returncode != 0 or not output_path.is_file() or output_path.stat().st_size == 0:
        err_tail = (proc.stderr or "").strip()[-400:]
        logger.error("FFmpeg encoding failed: %s", err_tail)
        raise RuntimeError("Video encoding failed while generating browser-compatible MP4.")
    return output_path
