# FlowTrack AI — System Architecture

## 1. High-Level System Overview

FlowTrack AI is a single-container full-stack computer vision analytics application that detects people using pretrained Ultralytics YOLO11n, tracks identities across frames with ByteTrack, counts bidirectional boundary crossings via a custom hysteresis state machine, and serves timeline-synchronized results in a React dashboard.

```mermaid
flowchart LR
    UI["React + TypeScript Dashboard"]
    API["FastAPI REST API & Static SPA"]
    VAL["Video Validator (FFprobe + OpenCV)"]
    JM["Thread-Safe JobManager (1 Worker)"]
    VP["VideoProcessor Pipeline"]
    YOLO["YOLO11n Person Detector (COCO class 0)"]
    BT["ByteTrack Session (Isolated per Job)"]
    CNT["Custom BidirectionalCounter"]
    ANN["OpenCV FrameAnnotator"]
    FF["FFmpeg H.264 yuv420p +faststart"]
    ST["Local UUID Storage (uploads/ & outputs/)"]

    UI -->|"POST /api/videos/upload"| API
    API --> VAL --> ST
    UI -->|"GET /api/videos/{id}/preview"| API
    UI -->|"POST /api/jobs"| API
    API --> JM --> VP
    VP --> YOLO --> BT --> CNT
    CNT --> ANN --> FF --> ST
    UI -->|"GET /api/jobs/{id}/status (1s poll)"| API
    UI -->|"GET /api/jobs/{id}/results & /video & /events.csv"| API
```

## 2. Backend Module Responsibilities

| Module | Responsibility |
|---|---|
| `backend/app/main.py` | FastAPI app factory, CORS middleware, sanitized error handlers, `/health` endpoint, and production SPA static serving. |
| `backend/app/config.py` | Environment-driven `Settings` (storage paths, file size/duration/resolution limits, model path, default CV parameters). |
| `backend/app/api/videos.py` | Chunked streaming MP4 upload, container validation, first-frame JPEG extraction, and preview serving. |
| `backend/app/api/jobs.py` | Job creation (`202 Accepted`), status polling, completed results, HTTP Range-enabled MP4 streaming, CSV export, and job cleanup (`DELETE`). |
| `backend/app/core/detector.py` | Lazy thread-safe loading of `yolo11n.pt`, CUDA/CPU hardware auto-detection, writable `YOLO_CONFIG_DIR` setup, and tracker predictor reset. |
| `backend/app/core/tracker.py` | `PersonTrackerSession` wrapping Ultralytics `model.track(persist=True)` with `bytetrack_config.yaml`, extracting bounding boxes, confidences, center/bottom-center anchors, and inference timing. |
| `backend/app/core/geometry.py` | Boundary validation, normalized-to-pixel conversion, signed perpendicular distance, unit normal vectors, hysteresis side classification, and exact 2D finite segment intersection. |
| `backend/app/core/counter.py` | Decoupled `BidirectionalCounter` state machine, track expiration, unrealistic jump rejection, and chronological `CrossingEvent` generation. |
| `backend/app/core/annotator.py` | Renders bounding boxes, consistent per-ID colors, labels, anchors, counting boundary, tolerance zone, IN/OUT directional arrows, optional trajectories, and a top-left live counter HUD. |
| `backend/app/services/video_validator.py` | Validates `.mp4` extension, non-empty size, max size, ISO `ftyp` signature, FFprobe/OpenCV decoding, readable frame count, resolution, and duration. |
| `backend/app/services/video_processor.py` | Orchestrates optional VFR-to-CFR normalization, sequential frame processing, progress reporting, cancellation checks, resource release, and FFmpeg encoding. |
| `backend/app/services/job_manager.py` | In-memory thread-safe store (`threading.Lock`) with a single-worker `ThreadPoolExecutor(max_workers=1)` and bounded queue (`MAX_QUEUE_SIZE`). |
| `backend/app/services/storage_service.py` | UUID-only file paths preventing path traversal, plus cleanup of temporary raw and finished files. |

## 3. Background Job Lifecycle

```mermaid
stateDiagram-v2
    [*] --> queued : POST /api/jobs
    queued --> processing : Single worker picks up job
    queued --> cancelled : DELETE /api/jobs/{id}
    processing --> encoding : All frames inferred & annotated
    processing --> cancelled : DELETE /api/jobs/{id}
    processing --> failed : Unhandled exception
    encoding --> completed : FFmpeg H.264 MP4 verified
    encoding --> failed : FFmpeg error
    completed --> [*] : DELETE /api/jobs/{id}
    failed --> [*]
    cancelled --> [*]
```

### Isolation & Concurrency Guarantee

- Only **one** inference worker executes at a time (`ThreadPoolExecutor(max_workers=1)`).
- Pretrained YOLO11n model weights are loaded once and reused across jobs to minimize cold latency, while `PersonTrackerSession` explicitly calls `detector.reset_tracker_state()` before and after each job so ByteTrack IDs always restart cleanly from 1 with zero cross-job contamination.
- Job metadata is stored in memory (no database or Redis required). Consequently, active and completed job records are cleared if the container restarts.

## 4. Video Processing Workflow

1. Receive validated upload path and normalized boundary points `[x, y] ∈ [0, 1]`.
2. If FFprobe indicates variable frame rate (VFR), normalize to constant frame rate (CFR) so frame indices map deterministically to video playback timestamps (`t = frame_index / fps`).
3. Convert normalized boundary coordinates into exact pixel coordinates for the video's native resolution.
4. Initialize fresh `PersonTrackerSession`, `BidirectionalCounter`, and `FrameAnnotator`.
5. Loop through every decoded frame:
   - Run `YOLO11n + ByteTrack` on COCO class `0` (`person`), recording inference-only elapsed time.
   - Update `BidirectionalCounter` with each tracked person's anchor (`bottom_center` or `center`).
   - Burn annotations and the exact current `IN / OUT / TOTAL` counts onto the frame.
   - Write frame to a temporary raw MP4 and report real frame progress to `JobManager`.
6. Release OpenCV handles inside a `finally` block (guaranteeing cleanup even on failure or cancellation).
7. Re-encode temporary video with FFmpeg (`libx264`, `yuv420p`, `-movflags +faststart`, audio stripped `-an`) so HTML5 browsers stream and seek reliably.
8. Remove temporary raw/VFR files and store measured end-to-end and inference-only statistics.

## 5. Frontend State Management & Timeline Synchronization

The React frontend implements a clean four-stage state machine inside `useVideoProcessing.ts`:

1. **`upload`**: Drag-and-drop or file picker upload with upload progress bar and validation error display.
2. **`configure`**: Displays the first decoded frame inside a tightly wrapped `<img>` + `<svg viewBox="0 0 W H">` overlay so clicks, drags, tolerance bands, and directional arrows map 1:1 to native video pixels regardless of viewport size or portrait/landscape aspect ratio.
3. **`processing`**: Polls `GET /api/jobs/{id}/status` every 1,000 ms until terminal state (`completed`, `failed`, or `cancelled`), displaying real processed frames, percentage, stage, and elapsed time.
4. **`results`**: Renders timeline-synchronized `StatisticsCards`, `VideoPlayer`, `EventHistory`, and `PerformanceMetrics`. `usePlaybackCounts.ts` subscribes to `requestVideoFrameCallback` (with `timeupdate` and `seeked` fallbacks) and recomputes `IN`, `OUT`, and `TOTAL` from `events.filter(e => e.timestamp_seconds <= currentTime + 0.02)`, ensuring forward playback, backward seeking, and restarts always match the burned-in video HUD.

## 6. Deployment Architecture

In Docker and Hugging Face Spaces, a multi-stage Dockerfile builds the React production bundle (`frontend/dist`) and copies it into a `python:3.11-slim` runtime image alongside FastAPI, CPU-only PyTorch, pre-downloaded `yolo11n.pt`, and FFmpeg. FastAPI serves both the REST API (`/api/*`, `/health`) and the React SPA from the same origin on port `7860`, eliminating CORS issues in production.
