# ==============================================================================
# Stage 1: Build React + Vite + TypeScript production bundle
# ==============================================================================
FROM node:20-alpine AS frontend-builder

WORKDIR /frontend

COPY frontend/package*.json ./
RUN npm install --no-audit --no-fund

COPY frontend/ ./
RUN npm run build

# ==============================================================================
# Stage 2: Python 3.11 runtime with FFmpeg, CPU PyTorch, YOLO11n, and FastAPI
# ==============================================================================
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    YOLO_CONFIG_DIR=/tmp/ultralytics \
    YOLO_MODEL_PATH=/app/backend/yolo11s.pt \
    STORAGE_DIR=/app/storage \
    HOST=0.0.0.0 \
    PORT=7860

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Non-root user compatible with Hugging Face Spaces (UID 1000)
RUN useradd -m -u 1000 appuser

WORKDIR /app

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu \
        -r /app/backend/requirements.txt \
    && (pip uninstall -y opencv-python || true) \
    && pip install --no-cache-dir --force-reinstall opencv-python-headless==4.10.0.84

COPY backend/ /app/backend/
COPY --from=frontend-builder /frontend/dist /app/frontend/dist

# Pre-download pretrained YOLO11n (Fast) and YOLO11s (Balanced default) weights at build time
RUN mkdir -p /app/storage/uploads /app/storage/outputs /tmp/ultralytics \
    && python -c "from ultralytics import YOLO; YOLO('/app/backend/yolo11n.pt'); YOLO('/app/backend/yolo11s.pt')" \
    && chown -R appuser:appuser /app /tmp/ultralytics

USER appuser

WORKDIR /app/backend
EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=10s --start-period=20s --retries=3 \
    CMD curl -f http://127.0.0.1:7860/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860", "--workers", "1"]
