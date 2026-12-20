# AI Tool & Third-Party Disclosure

This document transparently discloses all AI coding tools, pretrained models, and open-source libraries used during the development of **FlowTrack AI** for the Webtezza Pvt Ltd AI Developer Intern Technical Assessment.

## 1. AI Coding Assistants Used

- **Google Antigravity**: Used as an AI engineering assistant to help scaffold the repository architecture, implement backend services, build the custom bidirectional counting engine, create the React/TypeScript dashboard, write automated unit/integration tests, author Docker configuration, and draft technical documentation.
- No additional external AI coding assistants were used inside this workspace session.

## 2. Pretrained Models & Open-Source Libraries

| Component | Source / Library | Usage | License Reference |
|---|---|---|---|
| Person Detection | Ultralytics YOLO11 pretrained COCO models (`yolo11n.pt`, `yolo11s.pt`, `yolo11m.pt`, optional `yolo11l.pt`/`yolo11x.pt`) | Pretrained inference restricted to COCO class `0` (`person`) across selectable Accuracy Modes. No custom model training was performed. | AGPL-3.0 (Ultralytics) |
| Multi-Object Tracking | ByteTrack & BoT-SORT (via `ultralytics.trackers` + `lapx`) | Single-pass per-job isolated tracking with custom YAML configs (`bytetrack_custom.yaml`, `botsort_custom.yaml`) and raw vs. untracked diagnostic separation. | MIT (ByteTrack/BoT-SORT) / AGPL-3.0 (Ultralytics wrapper) |
| Deep Learning Runtime | PyTorch & Torchvision (CPU build) | Neural network inference backend. | BSD-3-Clause |
| Computer Vision & Drawing | OpenCV (`opencv-python-headless`) & NumPy | Video decoding, frame annotation, and temporary MP4 writing. | Apache-2.0 / BSD-3-Clause |
| Video Transcoding & Probing | FFmpeg / FFprobe | Container verification, optional VFR→CFR normalization, and H.264 `yuv420p` `+faststart` encoding. | LGPL / GPL (depending on build) |
| Web Backend | FastAPI, Uvicorn, Pydantic | REST API, validation, background worker, and static SPA serving. | MIT / BSD-3-Clause |
| Web Frontend | React, Vite, TypeScript, Tailwind CSS, Lucide React, Axios | Interactive dark analytics dashboard and timeline-synchronized player. | MIT / ISC |

## 3. Custom-Implemented vs. Adapted Components

### Custom Implemented
- `backend/app/core/geometry.py`: Signed perpendicular distance, unit normal vectors, hysteresis classification, resolution tolerance scaling, and 2D finite line-segment intersection.
- `backend/app/core/counter.py`: Stateful `BidirectionalCounter` with per-track state machine, hysteresis zone handling, parity-safe `pending_intersection` validation, unrealistic jump rejection, track expiration, and directional event generation.
- `backend/app/core/annotator.py`: Custom OpenCV rendering of tolerance zones, IN/OUT directional arrows, deterministic track ID colors, anchor markers, optional trails, and live HUD counters.
- `backend/app/services/*` & `backend/app/api/*`: Upload validation, UUID storage, thread-safe single-worker `JobManager`, video pipeline orchestration, CSV exporter, and REST routes.
- `frontend/src/*`: Interactive SVG boundary editor with exact aspect-ratio pixel alignment, 4-stage workflow dashboard, `requestVideoFrameCallback`-backed timeline counter synchronization, and full state reset.
- `backend/tests/*` & `frontend/src/utils/geometry.test.ts`: Automated test suites covering 49 backend tests and 7 frontend tests.

### Adapted / Integrated from Libraries
- `backend/app/core/detector.py` & `backend/app/core/tracker.py`: Thin wrappers around Ultralytics `YOLO` and `model.track(persist=True)` with `bytetrack_config.yaml` and explicit predictor resets between jobs.

## 4. Manual Review & Candidate Verification Required

Because Google Antigravity generated and executed the implementation in this session, the candidate must manually review and verify the following before final submission and technical interview:

1. Read and understand `backend/app/core/geometry.py` and `backend/app/core/counter.py` so they can explain and modify the counting state machine live during the interview.
2. Obtain and run the official Webtezza reference videos (not present in this workspace), record ground-truth manual counts, and fill in the pending reference-video table in `docs/TEST_REPORT.md`.
3. Build and test the Docker image in an environment with Docker installed, deploy to Hugging Face Spaces using their own account credentials, and verify the live public URL.
4. Review all documentation (`README.md`, `ARCHITECTURE.md`, `COUNTING_ALGORITHM.md`, `TEST_REPORT.md`) for personal sign-off.
