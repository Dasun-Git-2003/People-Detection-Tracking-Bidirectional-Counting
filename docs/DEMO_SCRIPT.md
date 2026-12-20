# FlowTrack AI — Live Demonstration Script (2–3 Minutes)

## 0:00 – 0:25 | Introduction & System Architecture
- Open the deployed **FlowTrack AI** dashboard in the browser.
- Point out the header bar displaying live runtime indicators pulled directly from `GET /health`: **Model: YOLO11n**, **Tracker: ByteTrack**, and the active **Device (CPU/CUDA)**.
- Briefly explain the goal: real AI person detection, persistent multi-object tracking, and accurate bidirectional line-crossing counts synchronized to video playback.

## 0:25 – 0:50 | Stage 1 & Stage 2 — Upload & Boundary Configuration
- Drag and drop a short MP4 entrance/exit clip into the upload zone (optionally show a quick invalid-file upload error first to demonstrate validation).
- Once the first decoded video frame appears, demonstrate the interactive **Boundary Editor**:
  - Drag `P1` and `P2` endpoints (or switch between Horizontal, Vertical, and Diagonal presets) to align the amber counting boundary across the doorway.
  - Click **Reverse** in the Entry Direction card to show the green **IN** arrow and blue **OUT** arrow flip immediately.
  - Adjust the **Hysteresis Tolerance Zone** slider in Advanced Settings and point out the shaded amber buffer band updating live on the frame, along with the **Bottom Center vs. Box Center** anchor selector and **Show trajectories** toggle.

## 0:50 – 1:15 | Stage 3 — Real AI Processing
- Click **Start AI Analysis**.
- Highlight the real-time progress bar, processed/total frame count, active stage (`Detecting and tracking people` → `Encoding browser-compatible H.264 video`), and elapsed timer polled every second from the FastAPI backend.

## 1:15 – 2:10 | Stage 4 — Annotated Playback, Timeline Sync & Event History
- Press **Play** on the annotated H.264 video player:
  - Point out the bounding boxes, persistent ByteTrack `ID` labels, bottom-center tracking anchors, boundary line, and top-left live HUD.
  - Watch the top **IN**, **OUT**, and **Total Crossings** cards increment in exact synchronization with the video HUD as people complete crossings.
  - **Scrub backward** on the timeline bar to prove the frontend recalculates counts dynamically from crossing timestamps rather than permanently incrementing.
  - Scroll to **Crossing Event History**: filter by **IN** / **OUT**, click a row to jump the video straight to that crossing timestamp, and mention the **Export CSV** and **Download MP4** buttons.
  - Briefly highlight **Processing Performance**, noting the measured distinction between model inference FPS and end-to-end pipeline FPS (including FFmpeg encoding) alongside actual hardware details.

## 2:10 – 2:45 | Algorithm Explanation & Fresh Reset
- Concisely explain how the custom counting engine (`counter.py` + `geometry.py`) works:
  - Signed perpendicular distance classifies each person into negative, neutral hysteresis zone, or positive side.
  - Consecutive trajectory segments are checked for intersection against the *finite* segment `[P1, P2]` so people walking around an endpoint or turning back inside the tolerance zone are never falsely counted.
  - No permanent `counted_ids` set is used, so the same person can enter and exit repeatedly.
- Click **Analyze Another Video** to demonstrate full frontend state reset and fresh backend tracker initialization on a second clip.
