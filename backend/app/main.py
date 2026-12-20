"""FastAPI application factory, lifecycle management, error handlers, and SPA serving."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.jobs import router as jobs_router
from app.api.videos import router as videos_router
from app.config import Settings, get_settings
from app.core.detector import PersonDetector
from app.schemas.responses import HealthResponse
from app.services.job_manager import JobManager
from app.services.storage_service import StorageService
from app.utils.logger import configure_logging
from app.utils.video_utils import is_ffmpeg_available


def create_app(custom_settings: Settings | None = None) -> FastAPI:
    """Create and configure a FlowTrack AI FastAPI application instance."""
    settings = custom_settings or get_settings()
    logger = configure_logging(settings.log_level)

    storage = StorageService(settings.upload_dir, settings.output_dir)
    detector = PersonDetector(model_path=settings.resolved_model_path)
    job_manager = JobManager(settings=settings, storage=storage, detector=detector)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        logger.info(
            "Starting %s v%s on %s (%s)",
            settings.app_name,
            settings.app_version,
            detector.hardware.device_label,
            detector.hardware.hardware_name,
        )
        yield
        logger.info("Shutting down %s worker executor.", settings.app_name)
        job_manager.shutdown()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Intelligent People Detection, Tracking & Bidirectional Counting System",
        lifespan=lifespan,
    )

    app.state.settings = settings
    app.state.storage = storage
    app.state.detector = detector
    app.state.job_manager = job_manager

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = exc.errors()
        first_msg = errors[0].get("msg", "Invalid request parameters.") if errors else "Invalid request."
        # Strip Pydantic's "Value error, " prefix for cleaner user-facing messages
        clean_msg = first_msg.replace("Value error, ", "")
        return JSONResponse(status_code=422, content={"detail": clean_msg})

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server exception: %s", exc)
        return JSONResponse(
            status_code=500,
            content={"detail": "An unexpected internal error occurred. Please try again."},
        )

    @app.get("/health", response_model=HealthResponse, tags=["system"])
    async def health_check() -> HealthResponse:
        hw = detector.hardware
        return HealthResponse(
            status="ok",
            app_name=settings.app_name,
            version=settings.app_version,
            model=hw.model_name,
            tracker="ByteTrack",
            device=hw.device_label,
            hardware_name=hw.hardware_name,
            cuda_available=hw.cuda_available,
            ffmpeg_available=is_ffmpeg_available(),
            max_file_size_mb=settings.max_file_size_mb,
            max_video_duration_seconds=settings.max_video_duration_seconds,
            github_repo_url=settings.github_repo_url,
        )

    app.include_router(videos_router)
    app.include_router(jobs_router)

    # Serve production React build from the same origin when built (`frontend/dist`)
    dist_dir = settings.frontend_dist_dir
    if dist_dir.is_dir():
        assets_dir = dist_dir / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def serve_spa(full_path: str):
            if full_path.startswith("api/") or full_path == "api" or full_path == "health":
                raise HTTPException(status_code=404, detail="Endpoint not found.")
            candidate = (dist_dir / full_path).resolve()
            if full_path and candidate.is_file() and str(candidate).startswith(str(dist_dir.resolve())):
                return FileResponse(candidate)
            index_file = dist_dir / "index.html"
            if index_file.is_file():
                return FileResponse(index_file)
            raise HTTPException(status_code=404, detail="Frontend build not found.")

    return app


app = create_app()
