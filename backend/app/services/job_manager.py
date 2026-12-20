"""Thread-safe in-memory job manager with single-worker CPU-safe execution."""

from __future__ import annotations

import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from app.config import Settings
from app.core.detector import PersonDetector
from app.schemas.requests import CreateJobRequest
from app.schemas.responses import JobStatusType
from app.services.storage_service import StorageService
from app.services.video_processor import JobCancelledError, ProcessingOutcome, process_video_job
from app.utils.logger import get_logger
from app.utils.video_utils import VideoMetadata

logger = get_logger("job_manager")


@dataclass
class UploadedVideoRecord:
    """In-memory metadata for an uploaded video ready for boundary configuration."""

    video_id: str
    filename: str
    file_path: Path
    preview_path: Path
    file_size_bytes: int
    metadata: VideoMetadata
    created_at: float = field(default_factory=time.time)


@dataclass
class JobRecord:
    """Thread-safe mutable state for a single video analysis job."""

    job_id: str
    video_id: str
    request: CreateJobRequest
    status: JobStatusType = "queued"
    progress: int = 0
    processed_frames: int = 0
    total_frames: int = 0
    stage: str = "Queued for AI processing"
    created_at: float = field(default_factory=time.perf_counter)
    started_at: float | None = None
    finished_at: float | None = None
    error: str | None = None
    cancelled: bool = False
    outcome: ProcessingOutcome | None = None
    future: Future | None = None

    def elapsed_seconds(self) -> float:
        if self.started_at is None:
            return round(max(0.0, time.perf_counter() - self.created_at), 2)
        end = self.finished_at if self.finished_at is not None else time.perf_counter()
        return round(max(0.0, end - self.started_at), 2)


class QueueFullError(Exception):
    """Raised when the bounded in-memory job queue is at capacity."""


class JobManager:
    """
    Coordinates uploaded videos and single-worker background analysis jobs.

    Single worker execution guarantees that only one job uses YOLO/ByteTrack at a time,
    preventing shared tracker-state contamination while keeping memory bounded on CPU hosts.
    Note: All job state is stored in-memory and resets if the container restarts.
    """

    def __init__(
        self,
        settings: Settings,
        storage: StorageService,
        detector: PersonDetector,
    ) -> None:
        self.settings = settings
        self.storage = storage
        self.detector = detector
        self._lock = threading.Lock()
        self._videos: dict[str, UploadedVideoRecord] = {}
        self._jobs: dict[str, JobRecord] = {}
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="flowtrack-worker")

    def register_video(self, record: UploadedVideoRecord) -> None:
        self.cleanup_stale_resources()
        with self._lock:
            self._videos[record.video_id] = record

    def get_video(self, video_id: str) -> UploadedVideoRecord | None:
        with self._lock:
            return self._videos.get(video_id)

    def delete_video(self, video_id: str) -> bool:
        """Delete an uploaded video and preview if not used by any active job."""
        with self._lock:
            if video_id not in self._videos:
                return False
            in_use = any(
                j.video_id == video_id and j.status in ("queued", "processing", "encoding")
                for j in self._jobs.values()
            )
            if in_use:
                return False
            del self._videos[video_id]
        self.storage.cleanup_video(video_id)
        return True

    def cleanup_stale_resources(self, max_age_seconds: float = 3600.0) -> None:
        """Evict old finished jobs and unreferenced uploads to protect ephemeral disk space."""
        now_wall = time.time()
        stale_video_ids: list[str] = []
        with self._lock:
            active_video_ids = {
                j.video_id
                for j in self._jobs.values()
                if j.status in ("queued", "processing", "encoding")
            }
            for vid, rec in list(self._videos.items()):
                if vid not in active_video_ids and (now_wall - rec.created_at) > max_age_seconds:
                    del self._videos[vid]
                    stale_video_ids.append(vid)
        for vid in stale_video_ids:
            self.storage.cleanup_video(vid)

    def create_job(self, request: CreateJobRequest) -> JobRecord:
        with self._lock:
            video = self._videos.get(request.video_id)
            if video is None or not video.file_path.is_file():
                raise KeyError("Uploaded video not found. Please upload the video again.")

            active_count = sum(
                1 for j in self._jobs.values() if j.status in ("queued", "processing", "encoding")
            )
            if active_count >= self.settings.max_queue_size:
                raise QueueFullError(
                    "Processing queue is currently full. Please wait for active jobs to finish."
                )

            job_id = self.storage.generate_id()
            job = JobRecord(
                job_id=job_id,
                video_id=video.video_id,
                request=request,
                status="queued",
                progress=0,
                processed_frames=0,
                total_frames=video.metadata.frame_count,
                stage="Queued for AI processing",
            )
            self._jobs[job_id] = job
            job.future = self._executor.submit(self._run_job, job_id, video)
            return job

    def get_job(self, job_id: str) -> JobRecord | None:
        with self._lock:
            return self._jobs.get(job_id)

    def describe_queue_stage(self, job: JobRecord) -> str:
        """Return an informative stage string when a job is waiting behind an active worker job."""
        if job.status != "queued":
            return job.stage
        with self._lock:
            running = next(
                (j for j in self._jobs.values() if j.status in ("processing", "encoding") and j.job_id != job.job_id),
                None,
            )
            if running is not None:
                return (
                    f"Queued behind active job ({running.processed_frames}/{running.total_frames} frames) "
                    f"— click 'Clear Queue' if previous job was abandoned"
                )
        return job.stage

    def cancel_active_jobs(self) -> int:
        """Cancel all currently queued, processing, or encoding jobs cleanly."""
        cancelled_ids: list[str] = []
        with self._lock:
            for jid, job in self._jobs.items():
                if job.status in ("queued", "processing", "encoding"):
                    job.cancelled = True
                    job.status = "cancelled"
                    job.stage = "Cancelled by user"
                    job.finished_at = time.perf_counter()
                    cancelled_ids.append(jid)
        for jid in cancelled_ids:
            self.storage.cleanup_job_outputs(jid)
        return len(cancelled_ids)

    def delete_job(self, job_id: str) -> bool:
        """Cancel (if active), remove from memory, and clean up output files for a job."""
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return False
            job.cancelled = True
            if job.status in ("queued", "processing", "encoding"):
                job.status = "cancelled"
                job.stage = "Cancelled by user"
                job.finished_at = time.perf_counter()
            del self._jobs[job_id]

        self.storage.cleanup_job_outputs(job_id)
        return True

    def shutdown(self) -> None:
        """Gracefully stop background worker executor on server shutdown."""
        with self._lock:
            for job in self._jobs.values():
                job.cancelled = True
        self._executor.shutdown(wait=False, cancel_futures=True)

    def _is_cancelled(self, job_id: str) -> bool:
        with self._lock:
            job = self._jobs.get(job_id)
            return job is None or job.cancelled

    def _update_progress(
        self,
        job_id: str,
        status: JobStatusType,
        progress: int,
        processed_frames: int,
        total_frames: int,
        stage: str,
    ) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None or job.cancelled:
                return
            job.status = status
            job.progress = max(0, min(100, int(progress)))
            job.processed_frames = processed_frames
            job.total_frames = total_frames
            job.stage = stage

    def _run_job(self, job_id: str, video: UploadedVideoRecord) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None or job.cancelled:
                return
            job.started_at = time.perf_counter()
            job.status = "processing"
            job.stage = "Starting video analysis"
            request = job.request

        try:
            outcome = process_video_job(
                job_id=job_id,
                video_path=video.file_path,
                metadata=video.metadata,
                request=request,
                detector=self.detector,
                storage=self.storage,
                settings=self.settings,
                on_progress=lambda st, pct, proc, tot, msg: self._update_progress(
                    job_id, st, pct, proc, tot, msg
                ),
                is_cancelled=lambda: self._is_cancelled(job_id),
            )
            with self._lock:
                job = self._jobs.get(job_id)
                if job is None or job.cancelled:
                    self.storage.cleanup_job_outputs(job_id)
                    return
                job.outcome = outcome
                job.status = "completed"
                job.progress = 100
                job.processed_frames = outcome.processed_frames
                job.total_frames = outcome.total_frames
                job.stage = "Analysis completed"
                job.finished_at = time.perf_counter()
        except JobCancelledError:
            logger.info("Job %s cancelled.", job_id)
            with self._lock:
                job = self._jobs.get(job_id)
                if job is not None:
                    job.status = "cancelled"
                    job.stage = "Cancelled"
                    job.finished_at = time.perf_counter()
        except Exception as exc:
            logger.exception("Job %s failed: %s", job_id, exc)
            with self._lock:
                job = self._jobs.get(job_id)
                if job is not None:
                    job.status = "failed"
                    job.stage = "Processing failed"
                    job.error = "Video processing failed. Please try again."
                    job.finished_at = time.perf_counter()
