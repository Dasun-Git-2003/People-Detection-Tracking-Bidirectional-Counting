# FlowTrack AI — Automated Test & Evaluation Report

All results reported in this document were measured directly during automated execution. No fabricated numbers or unverified benchmark figures are included.

## 1. Test Environment

| Property | Value |
|---|---|
| Operating System | Windows (`win32`, AMD64) |
| CPU | AMD64 Family 25 Model 68 Stepping 1, AuthenticAMD (16 threads) |
| Inference Device | `CPU` (`torch==2.5.1+cpu`, `torchvision==0.20.1+cpu`) |
| Python | `3.11.18` (project-local environment `backend/.venv`) |
| Ultralytics / Model | `ultralytics==8.3.50`, pretrained `yolo11n.pt` (COCO class `0`: `person`) |
| Tracker | ByteTrack (`backend/app/core/bytetrack_config.yaml`, `lapx==0.5.11`) |
| Video Tools | OpenCV `4.10.0.84`, FFmpeg `9.1.0` (`libx264`, `yuv420p`, `+faststart`) |
| Frontend Runtime | Node.js `v24.19.0`, React `18.3.1`, TypeScript `5.7.2`, Vite `6.0.6`, Vitest `2.1.8` |
| Docker Daemon | Not installed on local host (Dockerfile & docker-compose authored; container build/run requires a Docker-enabled host or Hugging Face Spaces build) |

---

## 2. Automated Test Suite Results

### 2.1 Backend Test Suite (`pytest -v`)

**Command**: `cd backend && .\.venv\python.exe -m pytest -v`  
**Outcome**: **58 passed, 0 failed** (`19.78s`)

| Test Module | Tests | Status | Coverage Summary |
|---|---:|---|---|
| `tests/test_geometry.py` | 11 | **PASSED** | Zero-length & non-finite rejection, normalized `[0..1]` bounds, pixel scaling, horizontal/vertical/diagonal signed distance, normal vector sign match, hysteresis side classification, resolution tolerance scaling, finite segment intersection (crossing, outside endpoints, parallel, endpoint touch). |
| `tests/test_counter.py` | 22 | **PASSED** | All mandatory synthetic trajectory scenarios + EMA trajectory smoothing (`smoothing_alpha=0.65`), jitter rejection, walk-arounds, exact-on-line (`d=0`), vertical/diagonal/reversed boundaries, jump rejection, `min_stable_frames=2`, fresh reset. |
| `tests/test_tracking_state.py` | 6 | **PASSED** | Temporary detection loss, track expiration, stable-side ID switch, tolerance-zone ID switch, cross-line ID-swap teleport rejection. |
| `tests/test_optimization.py` | 5 | **PASSED** | `fast`/`balanced`/`high_accuracy`/`custom` preset resolution, LAB-CLAHE & Auto Low-Light preprocessing (bright-frame passthrough), Debug Mode annotator (green confirmed + amber untracked boxes), isolated ByteTrack & BoT-SORT tracker sessions + diagnostics. |
| `tests/test_video_validation.py` | 7 | **PASSED** | `.mp4` extension enforcement, empty file rejection, non-MP4 byte rejection, corrupted `ftyp` header rejection, oversized file (`413`), excessive duration rejection, valid landscape & portrait MP4 decoding. |
| `tests/test_api.py` | 7 | **PASSED** | `GET /health` + `X-Content-Type-Options: nosniff`, invalid/empty/corrupted upload errors, valid upload + JPEG preview, invalid boundaries & missing IDs, full job lifecycle + concurrent job isolation + HTTP Range video + CSV export + `DELETE` cleanup, sanitized errors, and live YOLO11 + ByteTrack + Debug Mode E2E API run. |

### 2.2 Frontend Test Suite & Production Build

- **Unit Tests (`cd frontend && npm test`)**: **7 passed, 0 failed** (`src/utils/geometry.test.ts` — forward timeline count synchronization, backward seeking count recalculation, restart-to-zero reset, boundary validation, normal vector alignment, letterboxed portrait coordinate mapping, timestamp formatting).
- **TypeScript + Production Bundle (`cd frontend && npm run build`)**: **PASSED** (`tsc -b && vite build`, built `dist/index.html`, `dist/assets/index-*.css`, `dist/assets/index-*.js` in `5.70s` with zero TypeScript errors).

---

## 3. Preliminary End-to-End AI Benchmark (Authorized Test Clip)

Because the official Webtezza reference videos were not present in the workspace, preliminary end-to-end verification was executed against a live single-origin Uvicorn server (`127.0.0.1:7860` serving both FastAPI and `frontend/dist`) using a 15-second 720p MP4 generated from Ultralytics' bundled `bus.jpg` asset (4 visible people moving downward across the boundary and returning upward).

| Metric | Measured Value |
|---|---|
| Clip Specification | `1280 × 720`, `15.0 FPS`, `15.0 s`, `225 frames`, `1.39 MB` |
| Boundary (Normalized) | `start=[0.1, 0.6667]`, `end=[0.9, 0.6667]` (`y = 480 px`) |
| Entry Direction / Settings | `entry_side="positive"`, `conf=0.1`, `tolerance=15 px`, `anchor="bottom_center"`, `show_trajectories=True` |
| Status Transitions Observed | `processing` → `encoding` → `completed` |
| Expected Crossings (4 people IN then OUT) | `IN = 4`, `OUT = 4` (`Total = 8`) |
| Actual Counted Crossings | **`IN = 4`, `OUT = 4` (`Total = 8`)** |
| Absolute Counting Error | **`0`** (`|4 - 4| + |4 - 4| = 0`) |
| Track ID Persistence | IDs `1, 2, 3, 6` crossed `IN` (frames 50–65, `3.33s–4.33s`) and the same IDs `6, 3, 2, 1` crossed `OUT` (frames 170–182, `11.33s–12.13s`) |
| Tracker Reset Verification | Verified in standalone two-session run: Session 1 IDs `[1, 2, 3]`, Session 2 restarted cleanly at `[1, 2, 3]` |
| Model Inference Time (YOLO11n + ByteTrack) | **`16.348 s`** (**`13.76 FPS`**) |
| End-to-End Processing Time (incl. OpenCV + FFmpeg H.264) | **`20.216 s`** (**`11.13 FPS`**) |
| Annotated Output Stream | `video/mp4` (`h264`, `yuv420p`, `+faststart`, `764,035 bytes`), verified HTTP `206 Partial Content` (`bytes 0-4095/764035`) |
| CSV Export & Job Cleanup | `200 OK` (8 event rows), `DELETE /api/jobs/{id}` returned `200 OK` and purged job (`404` thereafter) |

---

## 3.5 Controlled Detection, Preprocessing & Tracking Optimization Benchmarks (CPU)

Measured directly on two local 1280×720 crowd videos (6 sampled frames each for model/resolution/preprocessing sweeps; 45–90 consecutive frames of the backlit indoor station concourse for tracker & counting comparisons). Note: Per-frame ground-truth bounding box annotations and full manual crossing ground truth were not supplied, so precision/recall/F1 against labeled GT remain marked pending; all metrics below are actual measured detections, track diagnostics, crossings, FPS, and process RSS memory.

### Model × Resolution Benchmark (`conf=0.10`, `iou=0.70`, `max_det=300`)

| Model | `imgsz` | Indoor Avg Detections (`conf≥0.35`) | Outdoor Avg Detections | CPU Inference FPS | Process RSS |
|---|---:|---:|---:|---:|---:|
| `YOLO11n` (Fast) | 640 | 22.6 (`13.0`) | 18.6 | 16.57 FPS | 325 MB |
| `YOLO11n` | 960 | 29.6 (`16.8`) | 22.4 | 10.11 FPS | 325 MB |
| `YOLO11n` | 1280 | 32.8 (`19.6`) | 24.0 | 6.45 FPS | 325 MB |
| `YOLO11s` | 640 | 24.4 (`13.8`) | 19.2 | 9.68 FPS | 504 MB |
| **`YOLO11s` (Balanced Default)** | **960** | **27.0 (`17.6`, +35.4%)** | **21.2** | **5.59 FPS** | **504 MB** |
| `YOLO11s` | 1280 | 32.2 (`18.8`) | 24.0 | 3.24 FPS | 504 MB |
| `YOLO11m` | 640 | 20.2 (`12.8`) | 17.6 | 4.55 FPS | 640 MB |
| `YOLO11m` | 960 | 25.8 (`16.4`) | 18.4 | 2.33 FPS | 640 MB |
| **`YOLO11m` (High Accuracy)** | **1280** | **29.4 (`20.2`, +55.4%)** | **19.2** | **1.35 FPS** | **640 MB** |

### Preprocessing Comparison (`YOLO11s @ 960`, `conf=0.10`, `iou=0.70`)

| Enhancement Mode | Indoor Backlit Avg (`luma=86`) | Outdoor Shaded Avg (`luma=97`) | Observation |
|---|---:|---:|---|
| `none` (Original) | 27.0 | 21.2 | Clean baseline with zero overhead |
| `clahe` (Always-on LAB CLAHE) | 28.2 | 20.8 | Slight outdoor drop (`-0.4`); opt-in only |
| **`auto` (Adaptive Low-Light Gamma + CLAHE)** | **29.2 (+2.2)** | **21.6 (+0.4)** | Lifts dark/backlit footage; skips bright daylight (`luma ≥ 115`) |

### Tracker Comparison (45 Consecutive Frames, `YOLO11s @ 960`, Same Raw Detections = `1,229`)

| Tracker Configuration | Tracked | Untracked | Unique IDs (Lower = Less Fragmentation) | Peak Lost Tracks | Tracker Time |
|---|---:|---:|---:|---:|---:|
| ByteTrack (`hi=0.25, new=0.20, buf=60`) | 844 | 385 | 44 | 26 | 0.325s |
| **ByteTrack Custom (`hi=0.20, new=0.18, buf=60, match=0.85`)** | **859** | **370** | **39 (Best)** | **21 (Best)** | **0.356s** |
| BoT-SORT (`sparseOptFlow`, no ReID) | 861 | 368 | 42 | 23 | 1.516s |

### Before vs. After 90-Frame Crowded Scene Pipeline Comparison (`y = 480 px`)

| Mode / Configuration | Raw Dets | Tracked Dets | Untracked | Unique IDs | IN | OUT | Time (FPS) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Original (`Fast`: `YOLO11n@640`) | 2,074 | 1,329 | 745 | 39 | 4 | 3 | 8.53s (10.56 FPS) |
| **Balanced Default (`YOLO11s@960` + Custom ByteTrack)** | **2,487** | **1,757 (+32.2%)** | **730** | **52** | **7** | **6** | **17.84s (5.05 FPS)** |
| Balanced + Auto Low-Light + EMA Smoothing | 2,468 | 1,705 | 763 | 54 | 7 | 6 | 19.13s (4.70 FPS) |
| Balanced + BoT-SORT | 2,487 | 1,810 | 677 | 53 | 7 | 6 | 19.00s (4.74 FPS) |

---

## 4. Reference Video Evaluation (Webtezza Supplied Footage)

> **Status: PENDING** — The official Webtezza reference videos were not included in the workspace directory. Once obtained locally (without committing them to Git), run each clip through FlowTrack AI, manually establish ground-truth counts, and complete the table below.

### Evaluation Template

| Field | Reference Video 1 | Reference Video 2 |
|---|---|---|
| Video Name | *(pending)* | *(pending)* |
| Counting Boundary (Normalized) | `start=[..., ...]`, `end=[..., ...]` | `start=[..., ...]`, `end=[..., ...]` |
| Entry Direction | `positive` / `negative` | `positive` / `negative` |
| Model Settings (`conf`, `tol`, `anchor`) | `0.1`, `15 px`, `bottom_center` | `0.1`, `15 px`, `bottom_center` |
| Expected IN Count (Manual GT) | *(pending)* | *(pending)* |
| Actual IN Count | *(pending)* | *(pending)* |
| Expected OUT Count (Manual GT) | *(pending)* | *(pending)* |
| Actual OUT Count | *(pending)* | *(pending)* |
| False Crossings | *(pending)* | *(pending)* |
| Missed Crossings | *(pending)* | *(pending)* |
| Tracking ID Switches Observed | *(pending)* | *(pending)* |
| Processing Time (s) & Device | *(pending)* | *(pending)* |
| Absolute Error (`|Act IN - Exp IN| + |Act OUT - Exp OUT|`) | *(pending)* | *(pending)* |
| Observations & Limitations | *(pending)* | *(pending)* |

---

## 5. Observations & Remaining Limitations

1. **Unverified Items Requiring Host/Account Access**:
   - Local `docker build` / `docker run` was not executed because Docker Desktop is not installed on the current Windows host.
   - Public Hugging Face Spaces deployment requires the user's Hugging Face account/token and pushing to a live Space remote.
   - Evaluation on official Webtezza reference clips is pending availability of those files locally.
2. **Real-World CV Limitations**:
   - ByteTrack can exhibit ID switches during heavy crowd occlusion or prolonged overlap; an ID switch occurring while a person is inside the tolerance zone may cause a missed crossing.
   - CPU inference speed scales with CPU core speed and frame count; a 15-second 30 FPS (450-frame) 720p video on a 2-vCPU free Hugging Face Space will take longer than on a 16-thread desktop CPU.
   - In-memory job records and local temporary storage reset if the container restarts.
   - Audio tracks are intentionally stripped (`-an`) during H.264 annotated video encoding.
