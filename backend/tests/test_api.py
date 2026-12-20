"""FastAPI integration tests covering upload, preview, job lifecycle, error handling, and isolation."""

from __future__ import annotations

import time
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.core.tracker import TrackedPerson
from app.main import create_app
from tests.test_video_validation import create_synthetic_mp4


@pytest.fixture()
def test_client(tmp_path: Path):
    settings = Settings(
        storage_dir=str(tmp_path / "storage"),
        max_file_size_mb=25,
        max_video_duration_seconds=30.0,
    )
    app = create_app(custom_settings=settings)
    with TestClient(app) as client:
        yield client, app


def _wait_for_terminal_status(client: TestClient, job_id: str, timeout: float = 30.0) -> dict:
    deadline = time.time() + timeout
    last_data = {}
    while time.time() < deadline:
        resp = client.get(f"/api/jobs/{job_id}/status")
        assert resp.status_code == 200
        last_data = resp.json()
        if last_data["status"] in ("completed", "failed", "cancelled"):
            return last_data
        time.sleep(0.05)
    raise TimeoutError(f"Job {job_id} did not finish within {timeout}s; last={last_data}")


def test_health_endpoint(test_client) -> None:
    client, _ = test_client
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.headers.get("x-content-type-options") == "nosniff"
    data = resp.json()
    assert data["status"] == "ok"
    assert data["model"] in ("YOLO11n", "YOLO11s", "YOLO11m")
    assert data["tracker"] == "ByteTrack"
    assert data["device"] in ("CPU", "CUDA", "MPS")


def test_upload_rejects_invalid_and_empty_files(test_client) -> None:
    client, _ = test_client

    # Wrong extension
    resp = client.post(
        "/api/videos/upload",
        files={"file": ("clip.avi", b"not-mp4", "video/x-msvideo")},
    )
    assert resp.status_code == 400
    assert "MP4" in resp.json()["detail"]

    # Empty MP4
    resp = client.post(
        "/api/videos/upload",
        files={"file": ("empty.mp4", b"", "video/mp4")},
    )
    assert resp.status_code == 400
    assert "empty" in resp.json()["detail"].lower()

    # Corrupted MP4
    resp = client.post(
        "/api/videos/upload",
        files={"file": ("broken.mp4", b"corrupted bytes here", "video/mp4")},
    )
    assert resp.status_code == 400


def test_upload_and_preview_success(test_client, tmp_path: Path) -> None:
    client, _ = test_client
    mp4_path = create_synthetic_mp4(tmp_path / "sample.mp4", width=320, height=240, fps=15.0, num_frames=15)

    with mp4_path.open("rb") as fh:
        resp = client.post(
            "/api/videos/upload",
            files={"file": ("sample.mp4", fh, "video/mp4")},
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["width"] == 320
    assert data["height"] == 240
    assert data["frame_count"] == 15
    assert data["preview_url"].startswith("/api/videos/")

    prev = client.get(data["preview_url"])
    assert prev.status_code == 200
    assert prev.headers["content-type"].startswith("image/jpeg")
    assert len(prev.content) > 100


def test_invalid_boundary_and_missing_resources(test_client, tmp_path: Path) -> None:
    client, _ = test_client
    mp4_path = create_synthetic_mp4(tmp_path / "sample.mp4", width=320, height=240, fps=15.0, num_frames=10)
    with mp4_path.open("rb") as fh:
        video_id = client.post("/api/videos/upload", files={"file": ("sample.mp4", fh, "video/mp4")}).json()["video_id"]

    # Zero-length boundary
    resp = client.post(
        "/api/jobs",
        json={
            "video_id": video_id,
            "boundary": {"start": [0.5, 0.5], "end": [0.5, 0.5]},
            "entry_side": "positive",
        },
    )
    assert resp.status_code == 422

    # Out-of-range coordinate
    resp = client.post(
        "/api/jobs",
        json={
            "video_id": video_id,
            "boundary": {"start": [-0.2, 0.5], "end": [0.9, 0.5]},
            "entry_side": "positive",
        },
    )
    assert resp.status_code == 422

    # Missing video_id
    resp = client.post(
        "/api/jobs",
        json={
            "video_id": str(uuid.uuid4()),
            "boundary": {"start": [0.1, 0.5], "end": [0.9, 0.5]},
            "entry_side": "positive",
        },
    )
    assert resp.status_code == 404

    # Missing job ID
    missing_job = str(uuid.uuid4())
    assert client.get(f"/api/jobs/{missing_job}/status").status_code == 404
    assert client.get(f"/api/jobs/{missing_job}/results").status_code == 404
    assert client.get("/api/jobs/not-a-uuid/status").status_code == 400


def test_job_lifecycle_status_results_csv_isolation_and_delete(
    test_client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """
    Verify complete REST job workflow, CSV export, HTTP video serving, and state isolation
    between two back-to-back jobs using a deterministic synthetic tracker stream.
    """
    client, _ = test_client

    # Synthetic tracker producing a person walking from y=60 -> y=190 across horizontal line y=120
    class DeterministicTrackerSession:
        def __init__(self, detector, confidence=0.1, imgsz=640, anchor_type="bottom_center", **kwargs):
            self.total_inference_seconds = 0.0
            self.frames_inferred = 0

        def track_frame(self, frame, frame_index, timestamp_seconds):
            self.frames_inferred += 1
            self.total_inference_seconds += 0.002
            y = 60.0 + frame_index * 10.0  # crosses y=120 around frame 6
            bbox = (140.0, y - 50.0, 180.0, y)
            return [
                TrackedPerson(
                    track_id=1,
                    bbox=bbox,
                    confidence=0.92,
                    center=(160.0, y - 25.0),
                    bottom_center=(160.0, y),
                    anchor=(160.0, y),
                    frame_index=frame_index,
                    timestamp_seconds=timestamp_seconds,
                )
            ]

        def close(self):
            pass

    monkeypatch.setattr("app.services.video_processor.PersonTrackerSession", DeterministicTrackerSession)

    mp4_path = create_synthetic_mp4(tmp_path / "walk.mp4", width=320, height=240, fps=15.0, num_frames=15)
    with mp4_path.open("rb") as fh:
        video_id = client.post("/api/videos/upload", files={"file": ("walk.mp4", fh, "video/mp4")}).json()["video_id"]

    # Job 1: entry_side = positive -> expect 1 IN, 0 OUT
    r1 = client.post(
        "/api/jobs",
        json={
            "video_id": video_id,
            "boundary": {"start": [0.1, 0.5], "end": [0.9, 0.5]},
            "entry_side": "positive",
            "tolerance_pixels": 10,
            "show_trajectories": True,
        },
    )
    assert r1.status_code == 202
    job1_id = r1.json()["job_id"]

    # Job 2 submitted concurrently with reversed entry_side = negative -> expect 0 IN, 1 OUT
    r2 = client.post(
        "/api/jobs",
        json={
            "video_id": video_id,
            "boundary": {"start": [0.1, 0.5], "end": [0.9, 0.5]},
            "entry_side": "negative",
            "tolerance_pixels": 10,
        },
    )
    assert r2.status_code == 202
    job2_id = r2.json()["job_id"]

    s1 = _wait_for_terminal_status(client, job1_id)
    s2 = _wait_for_terminal_status(client, job2_id)
    assert s1["status"] == "completed", s1
    assert s2["status"] == "completed", s2

    res1 = client.get(f"/api/jobs/{job1_id}/results").json()
    res2 = client.get(f"/api/jobs/{job2_id}/results").json()

    assert res1["statistics"]["in_count"] == 1
    assert res1["statistics"]["out_count"] == 0
    assert len(res1["events"]) == 1
    assert res1["events"][0]["direction"] == "IN"

    # Verify Job 2 stayed isolated from Job 1 state
    assert res2["statistics"]["in_count"] == 0
    assert res2["statistics"]["out_count"] == 1
    assert len(res2["events"]) == 1
    assert res2["events"][0]["direction"] == "OUT"

    # Verify annotated video endpoint serves valid MP4 bytes with Range support
    vid_resp = client.get(res1["video_url"], headers={"Range": "bytes=0-1023"})
    assert vid_resp.status_code in (200, 206)
    assert vid_resp.headers["content-type"] == "video/mp4"
    assert len(vid_resp.content) > 100

    # Verify CSV download matches actual events
    csv_resp = client.get(res1["events_csv_url"])
    assert csv_resp.status_code == 200
    assert "event_001,1,IN," in csv_resp.text

    # Delete job cleans up cleanly
    del_resp = client.delete(f"/api/jobs/{job1_id}")
    assert del_resp.status_code == 200
    assert client.get(f"/api/jobs/{job1_id}/status").status_code == 404

    # Delete uploaded video after all jobs finish
    del_vid = client.delete(f"/api/videos/{video_id}")
    assert del_vid.status_code == 200
    assert client.get(f"/api/videos/{video_id}/preview").status_code == 404


def test_failed_job_reports_clean_error(
    test_client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, _ = test_client

    def exploding_processor(*args, **kwargs):
        raise RuntimeError("Simulated internal secret path C:\\secret\\crash")

    monkeypatch.setattr("app.services.job_manager.process_video_job", exploding_processor)

    mp4_path = create_synthetic_mp4(tmp_path / "fail.mp4", width=320, height=240, fps=15.0, num_frames=10)
    with mp4_path.open("rb") as fh:
        video_id = client.post("/api/videos/upload", files={"file": ("fail.mp4", fh, "video/mp4")}).json()["video_id"]

    job_id = client.post(
        "/api/jobs",
        json={
            "video_id": video_id,
            "boundary": {"start": [0.1, 0.5], "end": [0.9, 0.5]},
            "entry_side": "positive",
        },
    ).json()["job_id"]

    final_status = _wait_for_terminal_status(client, job_id)
    assert final_status["status"] == "failed"
    assert final_status["error"] == "Video processing failed. Please try again."
    assert "secret" not in final_status["error"].lower()


def test_real_yolo11n_bytetrack_end_to_end_api(test_client, tmp_path: Path) -> None:
    """
    Verify actual pretrained YOLO11n person detection + ByteTrack tracking + custom
    bidirectional counting + FFmpeg H.264 output through the live FastAPI endpoints.
    """
    import cv2
    import numpy as np
    import ultralytics

    client, _ = test_client

    asset_img = cv2.imread(str(Path(ultralytics.__file__).parent / "assets" / "bus.jpg"))
    assert asset_img is not None
    person_crop = cv2.resize(asset_img, (320, 360))

    # Build a 25-frame 1280x720 MP4 where the real people move downward across y=420
    video_path = tmp_path / "real_people_720p.mp4"
    writer = cv2.VideoWriter(str(video_path), cv2.VideoWriter_fourcc(*"mp4v"), 15.0, (1280, 720))
    assert writer.isOpened()
    try:
        for i in range(25):
            canvas = np.full((720, 1280, 3), 24, dtype=np.uint8)
            y = 20 + i * 12
            canvas[y : y + 360, 480:800] = person_crop
            writer.write(canvas)
    finally:
        writer.release()

    with video_path.open("rb") as fh:
        up = client.post(
            "/api/videos/upload",
            files={"file": ("real_people_720p.mp4", fh, "video/mp4")},
        )
    assert up.status_code == 200
    video_id = up.json()["video_id"]

    # Boundary at y = 420 / 720 = 0.5833
    job_resp = client.post(
        "/api/jobs",
        json={
            "video_id": video_id,
            "boundary": {"start": [0.1, 0.5833], "end": [0.9, 0.5833]},
            "entry_side": "positive",
            "accuracy_mode": "fast",
            "tolerance_pixels": 15,
            "anchor_type": "bottom_center",
            "show_trajectories": True,
            "debug_mode": True,
        },
    )
    assert job_resp.status_code == 202
    job_id = job_resp.json()["job_id"]

    status_data = _wait_for_terminal_status(client, job_id, timeout=90.0)
    assert status_data["status"] == "completed", status_data

    res = client.get(f"/api/jobs/{job_id}/results")
    assert res.status_code == 200
    payload = res.json()

    assert payload["statistics"]["processed_frames"] == 25
    assert payload["statistics"]["in_count"] >= 1
    assert payload["statistics"]["out_count"] == 0
    assert payload["statistics"]["total_crossings"] == len(payload["events"])
    assert payload["statistics"]["inference_time_seconds"] > 0
    assert payload["statistics"]["processing_time_seconds"] > 0
    assert payload["statistics"]["raw_detections_total"] >= payload["statistics"]["tracked_detections_total"]
    assert payload["statistics"]["unique_tracks_count"] >= 1
    assert payload["statistics"]["debug_mode"] is True

    # Annotated video is downloadable and valid MP4
    vid = client.get(payload["video_url"])
    assert vid.status_code == 200
    assert vid.headers["content-type"] == "video/mp4"
    assert len(vid.content) > 5000

