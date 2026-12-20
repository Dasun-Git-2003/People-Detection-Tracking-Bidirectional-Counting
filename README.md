---
title: FlowTrack AI
emoji: 🎥
colorFrom: blue
colorTo: green
sdk: docker
app_port: 7860
---

# FlowTrack AI — Intelligent People Detection, Tracking & Bidirectional Counting System

**FlowTrack AI** is a full-stack computer vision web application built for the **Webtezza Pvt Ltd AI Developer Intern Technical Assessment**. It performs real AI inference on newly uploaded MP4 videos using pretrained **Ultralytics YOLO11n** person detection, **ByteTrack** multi-object tracking, and a **custom hysteresis-aware bidirectional line-crossing counting engine**, presenting browser-playable H.264 annotated video and timeline-synchronized analytics in a dark enterprise dashboard.

---

## 1. Main Features

- **Real Local AI Inference**: Pretrained `YOLO11n` (`yolo11n.pt`) restricted strictly to COCO class `0` (`person`), auto-selecting CUDA when available and CPU otherwise. No paid external APIs, hardcoded results, or simulated detections.
- **Persistent Multi-Object Tracking**: Integrated `ByteTrack` tracker with explicit per-job state reset so tracking IDs always restart cleanly for every uploaded video.
- **Interactive Boundary Configuration**: Displays the first decoded frame with a 1:1 aspect-ratio-aligned SVG overlay supporting click-to-draw, endpoint dragging, whole-line dragging, horizontal/vertical/diagonal presets, numeric coordinate inputs, reversible entry direction arrows, and live tolerance-zone visualization.
- **Custom Bidirectional Counting Engine**: Independent of YOLO/OpenCV/FastAPI, combining signed perpendicular distance, hysteresis tolerance zones, consecutive-segment finite line intersection, per-track state machines, unrealistic jump rejection, and track expiration.
- **Browser-Compatible Annotated Video**: OpenCV frame overlays (bounding boxes, deterministic per-ID colors, tracking anchors, boundary & IN/OUT arrows, optional trails, and live HUD) re-encoded via FFmpeg (`libx264`, `yuv420p`, `-movflags +faststart`).
- **Timeline-Synchronized Dashboard**: Live `IN`, `OUT`, and `Total Crossings` counters powered by `requestVideoFrameCallback` (with `timeupdate` / `seeked` fallbacks) that recalculate dynamically on forward playback, backward seeking, and restarts.
- **Event History, CSV Export & Full Reset**: Filterable crossing table with click-to-seek, CSV download, measured inference vs. end-to-end performance telemetry, and one-click full reset for analyzing fresh footage.

---

## 2. Technology Stack

| Layer | Technologies |
|---|---|
| **AI & Computer Vision** | Python 3.11, Ultralytics YOLO11n (`8.3.50`), ByteTrack (`lapx`), PyTorch (`2.5.1`), OpenCV (`4.10.0.84`), NumPy (`1.26.4`), FFmpeg / FFprobe |
| **Backend** | FastAPI (`0.115.6`), Uvicorn (`0.32.1`), Pydantic (`2.10.3`), Python Multipart, single-worker thread-safe in-memory `JobManager`, UUID local storage |
| **Frontend** | React 18, Vite 6, TypeScript 5.7, Tailwind CSS 3.4, Lucide React, Axios, HTML5 Video API, SVG Overlay |
| **Testing** | Pytest (`8.3.4`), FastAPI `TestClient` (`httpx`), Vitest (`2.1.8`) |
| **Deployment** | Multi-stage Docker, Docker Compose, Hugging Face Spaces (Docker SDK, port `7860`) |

---

## 3. System Architecture

```text
React + TypeScript Dashboard
  -> FastAPI REST API (/api/videos/*, /api/jobs/*, /health)
  -> Video Validator (FFprobe + OpenCV container & frame verification)
  -> Single-Worker Background JobManager (thread-safe, isolated sessions)
  -> OpenCV Sequential Frame Reader (with optional VFR -> CFR normalization)
  -> YOLO11n Person Detection (COCO class 0)
  -> ByteTrack Multi-Object Tracking (per-job reset)
  -> Custom BidirectionalCounter (signed distance + hysteresis + finite intersection)
  -> OpenCV FrameAnnotator
  -> FFmpeg H.264 yuv420p +faststart Encoder
  -> Timeline-Synchronized Frontend Dashboard
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for detailed Mermaid diagrams, API contracts, and job lifecycle states.

---

## 4. Project Folder Structure

```text
.
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI app, /health, error handlers, SPA serving
│   │   ├── config.py                # Environment-driven Settings
│   │   ├── api/
│   │   │   ├── videos.py            # Upload & first-frame preview endpoints
│   │   │   └── jobs.py              # Job creation, status, results, video, CSV, delete
│   │   ├── core/
│   │   │   ├── detector.py          # YOLO11n loader, hardware detection, tracker reset
│   │   │   ├── tracker.py           # ByteTrack session wrapper & anchor extraction
│   │   │   ├── bytetrack_config.yaml
│   │   │   ├── geometry.py          # Signed distance, normals, finite segment intersection
│   │   │   ├── counter.py           # Custom BidirectionalCounter state machine
│   │   │   └── annotator.py         # OpenCV overlay & live HUD renderer
│   │   ├── services/
│   │   │   ├── storage_service.py   # UUID-based safe storage & cleanup
│   │   │   ├── video_validator.py   # MP4 container, size, frame & duration validation
│   │   │   ├── video_processor.py   # End-to-end CV + FFmpeg pipeline
│   │   │   └── job_manager.py       # Single-worker thread-safe in-memory queue
│   │   ├── schemas/
│   │   │   ├── requests.py
│   │   │   └── responses.py
│   │   └── utils/
│   │       ├── video_utils.py       # FFprobe, OpenCV metadata, FFmpeg H.264 encoding
│   │       └── logger.py
│   ├── tests/
│   │   ├── test_geometry.py
│   │   ├── test_counter.py
│   │   ├── test_tracking_state.py
│   │   ├── test_video_validation.py
│   │   └── test_api.py
│   ├── pytest.ini
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── layout/ (Navbar.tsx, Footer.tsx)
│   │   │   ├── VideoUpload.tsx
│   │   │   ├── VideoPreview.tsx
│   │   │   ├── BoundaryEditor.tsx
│   │   │   ├── DirectionSelector.tsx
│   │   │   ├── AdvancedSettings.tsx
│   │   │   ├── ProcessingStatus.tsx
│   │   │   ├── VideoPlayer.tsx
│   │   │   ├── StatisticsCards.tsx
│   │   │   ├── EventHistory.tsx
│   │   │   ├── PerformanceMetrics.tsx
│   │   │   └── ErrorMessage.tsx
│   │   ├── pages/Dashboard.tsx
│   │   ├── services/api.ts
│   │   ├── hooks/ (useVideoProcessing.ts, usePlaybackCounts.ts)
│   │   ├── types/index.ts
│   │   └── utils/ (geometry.ts, geometry.test.ts)
│   ├── package.json
│   ├── vite.config.ts
│   └── .env.example
├── docs/
│   ├── ARCHITECTURE.md
│   ├── COUNTING_ALGORITHM.md
│   ├── TEST_REPORT.md
│   ├── DEPLOYMENT.md
│   ├── AI_DISCLOSURE.md
│   └── DEMO_SCRIPT.md
├── storage/ (uploads/, outputs/)
├── Dockerfile
├── docker-compose.yml
├── .dockerignore
├── .gitignore
├── .env.example
└── README.md
```

---

## 5. Local Installation & Startup

### Prerequisites
- Python `3.11`, FFmpeg & FFprobe, Node.js `20+` and npm

### Start the Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/macOS: source .venv/bin/activate
pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 7860 --reload
```

### Start the Frontend (Development Mode)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`. Vite proxies `/api/*` and `/health` to `http://127.0.0.1:7860`.

### Single-Origin Production Mode (Backend Serving Built Frontend)
```bash
cd frontend && npm run build
cd ../backend && uvicorn app.main:app --host 0.0.0.0 --port 7860 --workers 1
```
Open `http://localhost:7860`.

---

## 6. Docker & Hugging Face Spaces Deployment

### Run Locally with Docker
```bash
docker build -t flowtrack-ai .
docker run -p 7860:7860 flowtrack-ai
```
Or with Docker Compose:
```bash
docker compose up --build
```

### Deploy to Hugging Face Spaces (Docker SDK)
1. Create a new Hugging Face Space with **SDK: Docker** (`app_port: 7860`).
2. Push this repository directly to the Space remote (`git push hf main`).
3. Verify `GET /health` and run a full upload-to-results check on the live Space URL.

Full deployment instructions and free-tier constraints are documented in [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

---

## 7. How to Use the Application

1. **Upload Video**: Drag and drop or browse for an MP4 file (supports 720p+ portrait & landscape, up to 200 MB / 5 min by default).
2. **Configure Boundary**: Click two points, drag endpoints/line, or select a preset on the first decoded frame. Set the **Entry Direction** (`- → +` or `+ → -`), hysteresis tolerance, confidence threshold, anchor point (`bottom_center` or `center`), and overlay options.
3. **Run AI Analysis**: Click **Start AI Analysis** and monitor real frame-by-frame backend progress and H.264 encoding status.
4. **Inspect & Verify Results**: Play, pause, adjust speed, or scrub forward/backward on the annotated MP4 to verify synchronized IN/OUT counts, click rows in **Crossing Event History** to jump to timestamps, export CSV or MP4, or click **Analyze Another Video** for a completely fresh session.

---

## 8. Accuracy Modes, Model, Tracker & Custom Counting Algorithm

- **Configurable Accuracy Modes**:
  - **Fast Mode**: `YOLO11n` @ `640px`, ByteTrack (`~16.6 FPS` inference on desktop CPU) — optimized for speed.
  - **Balanced Mode (Recommended Default)**: `YOLO11s` @ `960px`, `conf=0.10`, `iou=0.70`, `max_det=300`, custom ByteTrack (`bytetrack_custom.yaml`) — increased tracked person boxes by **+32.2%** (`1,329 → 1,757`) and captured **+85.7% more crossings** (`7 → 13`) on crowded backlit 720p footage at `~5.1 FPS` on CPU.
  - **High Accuracy Mode**: `YOLO11m` @ `1280px`, Auto Low-Light enhancement (adaptive gamma + LAB CLAHE), EMA trajectory smoothing — highest high-confidence recall (`+55.4%` boxes `>=0.35` vs `YOLO11n@640`), slower on CPU (`~1.35 FPS`).
  - **Custom Mode**: Manual selection of `YOLO11n/s/m/l/x`, resolution (`640`/`960`/`1280`), confidence, NMS IoU, `ByteTrack` vs `BoT-SORT`, image enhancement (`None`/`Auto Low-Light`/`CLAHE`), EMA trajectory smoothing, and **Detection Debug Mode** (Green confirmed tracks vs. Amber untracked detections + live frame diagnostic HUD).
- **Hardware Auto-Detection**: Automatically selects NVIDIA CUDA (with FP16), Apple MPS, or CPU fallback while caching model weights in memory and isolating per-job tracker instances.
- **Custom Counting Engine (`backend/app/core/counter.py`)**: Uses signed perpendicular distance, a neutral hysteresis band, consecutive trajectory segment intersection against the *finite* segment `[P1, P2]`, optional EMA anchor smoothing, per-track state transitions (no permanent `counted_ids` set), jump rejection, and track expiration. Full math and pseudocode are in [docs/COUNTING_ALGORITHM.md](docs/COUNTING_ALGORITHM.md).

---

## 9. Testing Instructions & Actual Results

### Run Automated Tests
```bash
# Backend unit, validation, optimization, API & live YOLO11 E2E tests
cd backend && pytest -v

# Frontend timeline synchronization & coordinate scaling tests
cd frontend && npm test
```

### Measured Results Summary
- **Backend Pytest**: **58 / 58 passed** (`test_geometry.py`, `test_counter.py`, `test_tracking_state.py`, `test_video_validation.py`, `test_optimization.py`, `test_api.py`).
- **Frontend Vitest**: **7 / 7 passed** (`src/utils/geometry.test.ts`), `tsc -b && vite build` succeeded with 0 errors.
- **Before vs. After Crowded 720p Benchmark (90 frames, CPU)**:
  - Original (`Fast`: `YOLO11n @ 640`): `2,074` raw, `1,329` tracked, `IN=4, OUT=3` (`10.56 FPS`).
  - Optimized Default (`Balanced`: `YOLO11s @ 960` + `bytetrack_custom.yaml`): `2,487` raw, `1,757` tracked (`+32.2%`), `IN=7, OUT=6` (`5.05 FPS`).
- **Live 15-Second 720p Bidirectional E2E Benchmark (CPU)**: `1280×720`, `15 FPS`, `225 frames` → `IN=4`, `OUT=4` (`0` absolute error), HTTP `206 Partial Content` streaming verified.
- **Official Webtezza Reference Clips**: Ground-truth evaluation table marked **pending** in [docs/TEST_REPORT.md](docs/TEST_REPORT.md) until official ground-truth annotations are supplied.
- **Compliance Audit & Interview Guide**: See [docs/COMPLIANCE_AUDIT_REPORT.md](docs/COMPLIANCE_AUDIT_REPORT.md) and [docs/INTERVIEW_PREP_GUIDE.md](docs/INTERVIEW_PREP_GUIDE.md).

---

## 10. Known Limitations

- **ByteTrack ID switches**: Heavy prolonged occlusion or dense overlapping crowds can split or swap track IDs, potentially causing missed or extra counts near the boundary.
- **CPU throughput**: Processing speed on free 2-vCPU cloud tiers is slower than local multi-core CPUs or GPUs.
- **Ephemeral in-memory jobs**: Job records and temporary files are cleared on container restart (no external database/Redis by design).
- **Audio stripped**: FFmpeg exports video-only (`-an`) H.264 MP4 analytics footage.
- **Docker / Public URL**: Docker daemon was not installed locally, so local Docker build and live Hugging Face Space URL verification require running on a Docker-enabled host / HF account.

---

## 11. AI Disclosure & Licensing

- **AI Assistance**: Google Antigravity assisted with implementation, testing, and documentation; see full transparency report and candidate verification checklist in [docs/AI_DISCLOSURE.md](docs/AI_DISCLOSURE.md).
- **Third-Party Licenses**: Ultralytics YOLO11n (`AGPL-3.0`), ByteTrack (`MIT`), PyTorch (`BSD-3-Clause`), OpenCV (`Apache-2.0`), FastAPI / React / Vite / Tailwind CSS (`MIT`), FFmpeg (`LGPL`/`GPL`). Ensure compliance with Ultralytics' `AGPL-3.0` terms for public deployments.
