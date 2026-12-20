# FlowTrack AI — Deployment Guide

## 1. Local Development Setup

### Prerequisites
- Python 3.11+
- FFmpeg & FFprobe (available on `PATH` or inside your Python/Conda environment)
- Node.js 20+ and npm

### Backend Setup
```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux / macOS:
source .venv/bin/activate

pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 7860 --reload
```

### Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api/*` and `/health` automatically to `http://127.0.0.1:7860`.

### Single-Origin Local Production Build
```bash
cd frontend
npm run build
cd ../backend
uvicorn app.main:app --host 0.0.0.0 --port 7860 --workers 1
```
Open `http://localhost:7860` — FastAPI serves both the API and the compiled React SPA.

---

## 2. Docker Deployment

### Build and Run with Docker
```bash
docker build -t flowtrack-ai .
docker run -p 7860:7860 --name flowtrack-ai flowtrack-ai
```

### Run with Docker Compose
```bash
docker compose up --build
```

Verify health:
```bash
curl http://localhost:7860/health
```

### Container Highlights
- **Multi-stage build**: Node 20 Alpine builds static React assets; Python 3.11 slim runs FastAPI + FFmpeg + CPU PyTorch + headless OpenCV.
- **Pre-baked weights**: `yolo11n.pt` is downloaded during image build so container startup requires no outbound model fetch.
- **Non-root runtime**: Runs as `appuser` (UID `1000`) with writable `/app/storage` and `/tmp/ultralytics`.
- **Single Uvicorn worker**: Prevents shared ByteTrack state collisions and keeps RAM usage predictable on free CPU tiers.

---

## 3. Hugging Face Spaces (Docker SDK) Deployment

1. Create a new Space on Hugging Face (`https://huggingface.co/new-space`):
   - **Space SDK**: `Docker` (Blank template)
   - **Hardware**: `CPU basic` (2 vCPU, 16 GB RAM, free tier)
2. Ensure the repository root `README.md` contains the required YAML metadata block:
   ```yaml
   ---
   title: FlowTrack AI
   emoji: 🎥
   colorFrom: blue
   colorTo: green
   sdk: docker
   app_port: 7860
   ---
   ```
3. Push this repository to the Hugging Face Space remote:
   ```bash
   git remote add hf https://huggingface.co/spaces/<your-username>/flowtrack-ai
   git push hf main
   ```
4. Wait for the Docker image build to complete in the Space **Logs** tab, then verify:
   - `GET https://<your-space>.hf.space/health` returns `{"status": "ok", ...}`
   - Upload a 15-second 720p MP4 clip, draw a boundary, run AI analysis, and verify annotated video playback and live synchronized counters.

---

## 4. Free-Tier Hosting Limitations

- **Cold Starts**: Free Hugging Face CPU Spaces sleep after inactivity; waking the container may take 20–45 seconds before the first HTTP response.
- **CPU Inference Speed**: Without a GPU, YOLO11n inference runs on CPU (typically ~2–8 FPS depending on vCPU count and resolution). A 15-second 30 FPS (450-frame) 720p clip may take ~60–180 seconds end-to-end.
- **Ephemeral Storage & Container Restarts**: Job metadata is held in memory and uploaded/annotated videos reside in local temporary storage. Container restarts or Space rebuilds clear existing jobs and temporary files.
- **Single-Worker Queue**: Jobs process sequentially (bounded by `MAX_QUEUE_SIZE=5`) to prevent out-of-memory errors on shared CPU instances.
