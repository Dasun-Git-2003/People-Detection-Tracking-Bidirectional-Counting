# FlowTrack AI — Technical Interview Preparation Guide

This guide prepares you to confidently explain FlowTrack AI's architecture, computer vision pipeline, custom bidirectional counting math, design tradeoffs, and live code modifications during the **Webtezza AI Developer Intern** technical interview.

---

## 1. 60-Second Architecture Pitch

> "FlowTrack AI is a single-container full-stack computer vision web app built with React, TypeScript, FastAPI, Ultralytics YOLO11n, ByteTrack, OpenCV, and FFmpeg. When a user uploads an MP4, the backend validates the actual container and decodable frames with FFprobe/OpenCV and returns the first frame so the user can draw any horizontal, vertical, or diagonal boundary and pick the IN direction. A single-worker background job then runs real YOLO11n person detection (`COCO class 0`) and isolated ByteTrack tracking on every frame, feeds each person's ground-contact anchor into a custom decoupled hysteresis-and-intersection counting engine, burns annotations onto each frame, and encodes a browser-compatible H.264 `+faststart` MP4 via FFmpeg. In the results dashboard, `requestVideoFrameCallback` keeps the IN/OUT cards synchronized with the exact playback timestamp — including when scrubbing backward."

---

## 2. Deep Dive: The Custom Bidirectional Counting Math

Evaluators allocate **55% of the total grade** to counting accuracy (30%) and tracking/edge-case handling (25%). Know `backend/app/core/geometry.py` and `backend/app/core/counter.py` cold.

### 2.1 Why Normalized Coordinates?
The frontend sends `P1, P2 ∈ [0, 1]²`. The backend multiplies by native `(W, H)` pixels. That decouples boundary placement from responsive browser window sizing and handles both portrait (`720×1280`) and landscape (`1280×720`) footage with zero coordinate drift.

### 2.2 Signed Perpendicular Distance & Unit Normal Vector
Given directed line $P_1(x_1, y_1) \to P_2(x_2, y_2)$ with length $L = \sqrt{(x_2-x_1)^2 + (y_2-y_1)^2}$, the signed perpendicular distance from anchor $A(x, y)$ is the 2D cross-product divided by $L$:

$$
d(A) = \frac{(x_2 - x_1)(y - y_1) - (y_2 - y_1)(x - x_1)}{L}
$$

- **Why is the positive normal vector $\hat{n} = (-\Delta y / L, \; \Delta x / L)$?**  
  Rewrite $d(A) = (-\Delta y / L)(x - x_1) + (\Delta x / L)(y - y_1) = \hat{n} \cdot (A - P_1)$. Moving along $\hat{n}$ increases $d$ by $+1$ pixel!
- **Concrete sanity check**: In image coordinates ($+x$ right, $+y$ down), a horizontal left-to-right line has $\Delta x > 0, \Delta y = 0 \implies \hat{n} = (0, +1)$ (downward). So points *below* the line have $d > 0$ (positive side) and points *above* have $d < 0$ (negative side).
- Both `frontend/src/utils/geometry.ts` and `backend/app/core/geometry.py` use this exact normal vector so the green `IN` arrow in the browser preview always matches the backend OpenCV video.

### 2.3 Hysteresis Tolerance Zone (3-Zone Classification)
Instead of checking `d > 0` vs `d < 0` (which oscillates wildly when a bounding box jitters by ±2 pixels on the line!), we introduce a margin $m$ (default `15 px` at 720p, scaled proportionally for other resolutions via `scale_tolerance`):
- `side = +1` if $d > m$ (confirmed positive side)
- `side = -1` if $d < -m$ (confirmed negative side)
- `side = 0` if $|d| \le m$ (neutral hysteresis band)

While a person is in zone `0`, `last_stable_side` does **not** change, preventing repeated flickering counts.

### 2.4 Why Consecutive-Segment Finite Intersection Beats Straight-Line Endpoints
Suppose a doorway line spans $x \in [200, 1000]$ at $y = 360$.
- **Naive bug #1 (Infinite line)**: Only checking `last_stable_side` changing `-1 → +1` would wrongly count someone crossing at $x = 100$ (outside the doorway!).
- **Naive bug #2 (Straight line between stable positions)**: Drawing a straight chord from `last_stable_position` to `current_position` fails if a person starts in front of the door `(500, 300)`, walks *around* the left wall `(150, 360)`, and ends up at `(500, 420)` — the straight chord `(500,300)→(500,420)` cuts the door even though the person walked around it!
- **Our solution**: Check every **consecutive observed frame step** $(A_{t-1} \to A_t)$ against the **finite segment** $[P_1, P_2]$ using parametric cross-products ($0 \le t \le 1$ and $0 \le u \le 1$).
  - When a step intersects $[P_1, P_2]$ moving toward `-last_stable_side`, set `pending_intersection = True` (and interpolate the physical crossing timestamp $\tau_{\text{prev}} + t(\tau_{\text{curr}} - \tau_{\text{prev}})$).
  - If the person crosses *back* toward `last_stable_side` inside the tolerance zone, clear `pending_intersection = False`.
  - If the person lands **exactly on the line** ($d = 0$), we do not clear `pending_intersection`; the next step from $d = 0$ into the opposite side intersects at $t = 0$ and cleanly sets `pending_intersection = True`.
  - Only when the person reaches `-last_stable_side` (confirmed for `min_stable_frames`) **AND** `pending_intersection == True` do we emit a `CrossingEvent`. If `pending_intersection == False` (walk-around), we update `last_stable_side` silently with zero count!

### 2.5 Why No `counted_ids` Set?
A naive `if track_id in counted_ids: continue` permanently blocks a person from being counted again — so someone who enters and exits would only count `1 IN, 0 OUT`! Because our state machine immediately updates `last_stable_side = current_side` and clears `pending_intersection` after each confirmed crossing, the same `track_id` can legitimately produce `IN → OUT → IN` while still blocking jitter duplicates.

---

## 3. Key Engineering & Design Decisions (Be Ready to Justify!)

1. **Why pretrained `YOLO11n` instead of training a custom model or using `YOLO11x`?**
   - COCO class `0` (`person`) is already trained on tens of thousands of diverse pedestrian examples; custom training risks overfitting without a large domain dataset.
   - `YOLO11n` (5.35 MB) achieves ~13.8 FPS on CPU (`imgsz=640`), making free-tier CPU deployment practical for 15-second 720p videos, whereas `YOLO11m/x` would be 5–10× slower on CPU.
2. **Why `ByteTrack` over `SORT` or `DeepSORT`?**
   - Unlike SORT (which discards low-confidence boxes), ByteTrack runs a two-stage association: high-confidence detections (`>= 0.25`) match first, then low-confidence detections (`0.10–0.25`) recover partially occluded people.
   - Unlike DeepSORT, ByteTrack needs no extra deep ReID CNN per bounding box, keeping CPU latency low.
   - **Honest tradeoff**: Without appearance ReID embeddings, ByteTrack can switch IDs after long full occlusions or dense crowd overlaps.
3. **Why `conf=0.1` in `model.track(...)`?**
   - ByteTrack internally separates high-score vs low-score boxes (`track_high_thresh=0.25`, `track_low_thresh=0.10`). Passing `conf=0.1` to YOLO ensures low-confidence partially occluded detections actually reach ByteTrack's second-stage matcher instead of being discarded beforehand!
4. **Why `bottom_center` as default anchor with optional `center`?**
   - For angled CCTV/doorway cameras, a person's feet (`bottom_center`) lie on the floor plane where the doorway line is drawn; `center` suffers from height parallax. For strictly overhead cameras, `center` is cleaner, so we expose it in Advanced Settings.
5. **Why `ThreadPoolExecutor(max_workers=1)` and single Uvicorn worker (`--workers 1`)?**
   - PyTorch + YOLO inference is CPU-heavy and stateful inside Ultralytics' `model.predictor.trackers`. A single inference worker guarantees zero shared tracker-state contamination across concurrent jobs and prevents OOM crashes on 2-vCPU / 16 GB free cloud instances, while still keeping FastAPI's async event loop responsive to `/status` polls.
   - We also cap PyTorch CPU threads (`min(4, max(2, cpu_count // 2))`) so inference achieves near-peak speed while leaving CPU headroom for FastAPI.
6. **Why FFmpeg re-encoding (`libx264`, `yuv420p`, `-movflags +faststart`) instead of serving OpenCV's `mp4v` directly?**
   - OpenCV's `mp4v` (MPEG-4 Part 2) fails to play natively in Chrome/Safari/Firefox HTML5 `<video>` tags. Re-encoding to H.264 (`libx264`) with `yuv420p` chroma subsampling guarantees universal browser playback, and `+faststart` moves the `moov` atom to the beginning of the file so HTTP `206 Partial Content` range seeking works immediately.
7. **Why `requestVideoFrameCallback` + recalculating counts from events on seek?**
   - Permanently incrementing React state counters breaks as soon as the user scrubs backward. Filtering `events.filter(e => e.timestamp_seconds <= currentTime + 0.005)` guarantees deterministic agreement with the burned-in video HUD at every timestamp, forward or backward.

---

## 4. Likely Interview Questions & Crisp Answers

1. **Q: How do you prevent a previous video's tracking IDs from leaking into the next video?**
   - **A**: `PersonTrackerSession.__init__` and `.close()` call `detector.reset_tracker_state()`, which calls `reset()` on Ultralytics' `BYTETracker` instances and clears `model.predictor = None`, forcing a fresh tracker starting at ID `1` while reusing the already-loaded `YOLO` weights. Plus, a fresh `BidirectionalCounter` is created per job, and the frontend clears all state and calls `DELETE /api/jobs/{id}` + `DELETE /api/videos/{id}` on reset.
2. **Q: What happens if a person walks into the tolerance zone, pauses, and ByteTrack loses them for 10 frames?**
   - **A**: Because `10 <= max_track_age_frames (45)`, `TrackState` stays alive in `self._tracks`. When they reappear on the opposite side with the same ID, the segment `(prev_pos → pos)` intersects `[P1, P2]` within `max_jump_distance * gap_multiplier`, and the crossing is counted cleanly. If they are gone longer than `45` frames, the track is purged *before* processing the new frame so a recycled/reappearing track starts fresh without generating a false crossing.
3. **Q: What happens if ByteTrack swaps IDs between two people crossing in opposite directions?**
   - **A**: Three cases: (a) If the switch happens while safely on the starting stable side, the new ID initializes cleanly and still counts accurately. (b) If an ID jumps abruptly onto a distant person across the boundary in 1 frame, `step_distance > max_allowed` cancels `pending_intersection` and suppresses the false crossing. (c) If the swap happens *inside* the tolerance zone, the brand-new ID has no prior stable side, so it initializes on exit without fabricating a count (causing a missed crossing — an honest limitation of motion-only ByteTrack).
4. **Q: How do you handle variable frame rate (VFR) videos from mobile phones?**
   - **A**: `probe_video_metadata` compares FFprobe's `r_frame_rate` vs `avg_frame_rate`. If they diverge by >5%, `video_processor.py` normalizes the clip to a constant frame rate (`normalize_to_cfr_mp4`) before inference so `frame_index / fps` matches HTML5 video `currentTime` exactly.
5. **Q: Why did you keep `counter.py` completely separate from YOLO and OpenCV?**
   - **A**: Separation of concerns and deterministic testability. We can verify 27+ tricky geometric and tracking edge cases in milliseconds with synthetic trajectories (`test_counter.py`, `test_geometry.py`, `test_tracking_state.py`) without loading neural network weights or decoding videos.
6. **Q: How do you ensure security against malicious uploads?**
   - **A**: Never trust MIME types or filenames. We validate `.mp4` extension, stream uploads in 1 MB chunks with early abort if `> MAX_FILE_SIZE_MB` (`413`), check ISO `ftyp` magic bytes + FFprobe stream + OpenCV frame decoding, store files strictly under canonical UUID filenames (`StorageService.validate_uuid` + `candidate.parent == base_dir`), execute FFmpeg via argument lists (`shell=False`), sanitize error messages (never leaking paths/tracebacks), and clean up stale files automatically.
7. **Q: How would you scale this beyond a single free-tier container?**
   - **A**: Replace in-memory `JobManager` with Redis + Celery/RQ workers, store videos in S3/GCS with presigned URLs, move inference onto GPU workers using TensorRT/ONNX Runtime batching, and keep the API stateless across multiple Uvicorn replicas.

---

## 5. Live Coding Modification Drills (Practice Before Interview!)

Be prepared if the interviewer asks you to modify `counter.py` live:

- **Drill 1 — Add a per-track crossing cooldown (e.g., ignore rapid re-crossings within `cooldown_frames`)**:
  - Notice `TrackState.last_crossing_frame` is *already stored*! Right before emitting a `CrossingEvent`, add:
    `if state.last_crossing_frame is not None and (frame_index - state.last_crossing_frame) < self.cooldown_frames: ...`
- **Drill 2 — Count people inside a polygonal zone instead of a line**:
  - Replace `classify_side(distance, margin)` with `cv2.pointPolygonTest(polygon, anchor, measureDist=True)` — positive inside (`> margin`), negative outside (`< -margin`), neutral border (`|d| <= margin`) — and reuse the exact same hysteresis state machine!
- **Drill 3 — Estimate crossing speed (pixels/sec)**:
  - You already have `prev_pos`, `pos`, `prev_ts`, `timestamp_seconds` inside `counter.update()`, so instantaneous speed is `euclidean_distance(prev_pos, pos) / max(1e-6, timestamp_seconds - prev_ts)`.
- **Drill 4 — Track peak net occupancy (`current_occupancy = max(0, in_count - out_count)`)**:
  - Add a property or running max over `self._events` in `counter.py` and expose it in `JobStatisticsResponse`.
