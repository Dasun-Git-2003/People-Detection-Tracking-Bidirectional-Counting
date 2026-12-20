import { useCallback, useEffect, useRef, useState } from "react";
import {
  cancelAllActiveJobs,
  createProcessingJob,
  deleteJob,
  deleteVideo,
  extractApiError,
  fetchJobResults,
  fetchJobStatus,
  uploadVideo,
} from "../services/api";
import type {
  AccuracyMode,
  AnalysisConfig,
  JobResults,
  JobStatus,
  UploadedVideoMetadata,
  WorkflowStage,
} from "../types";

export const ACCURACY_PRESETS: Record<
  Exclude<AccuracyMode, "custom">,
  Pick<
    AnalysisConfig,
    | "model_name"
    | "imgsz"
    | "confidence"
    | "iou_threshold"
    | "tracker_type"
    | "image_enhancement"
    | "trajectory_smoothing"
  >
> = {
  fast: {
    model_name: "yolo11n.pt",
    imgsz: 640,
    confidence: 0.1,
    iou_threshold: 0.7,
    tracker_type: "bytetrack",
    image_enhancement: "none",
    trajectory_smoothing: false,
  },
  balanced: {
    model_name: "yolo11s.pt",
    imgsz: 960,
    confidence: 0.1,
    iou_threshold: 0.7,
    tracker_type: "bytetrack",
    image_enhancement: "none",
    trajectory_smoothing: false,
  },
  high_accuracy: {
    model_name: "yolo11m.pt",
    imgsz: 1280,
    confidence: 0.1,
    iou_threshold: 0.7,
    tracker_type: "bytetrack",
    image_enhancement: "auto",
    trajectory_smoothing: true,
  },
};

export function applyAccuracyMode(
  current: AnalysisConfig,
  mode: AccuracyMode
): AnalysisConfig {
  if (mode === "custom") {
    return { ...current, accuracy_mode: "custom" };
  }
  return {
    ...current,
    accuracy_mode: mode,
    ...ACCURACY_PRESETS[mode],
  };
}

export const DEFAULT_ANALYSIS_CONFIG: AnalysisConfig = {
  boundary: {
    start: [0.15, 0.5],
    end: [0.85, 0.5],
  },
  entry_side: "positive",
  accuracy_mode: "balanced",
  ...ACCURACY_PRESETS.balanced,
  tolerance_pixels: 15,
  anchor_type: "bottom_center",
  debug_mode: false,
  show_trajectories: false,
  show_confidence: false,
  show_tolerance_zone: true,
  min_stable_frames: 1,
};

const POLL_INTERVAL_MS = 1000;

export function useVideoProcessing() {
  const [stage, setStage] = useState<WorkflowStage>("upload");
  const [videoMeta, setVideoMeta] = useState<UploadedVideoMetadata | null>(null);
  const [config, setConfig] = useState<AnalysisConfig>(DEFAULT_ANALYSIS_CONFIG);
  const [jobId, setJobId] = useState<string | null>(null);
  const [jobStatus, setJobStatus] = useState<JobStatus | null>(null);
  const [results, setResults] = useState<JobResults | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const pollTimerRef = useRef<number | null>(null);

  const stopPolling = useCallback(() => {
    if (pollTimerRef.current !== null) {
      window.clearInterval(pollTimerRef.current);
      pollTimerRef.current = null;
    }
  }, []);

  useEffect(() => {
    return () => {
      stopPolling();
    };
  }, [stopPolling]);

  const handleUpload = useCallback(
    async (file: File) => {
      stopPolling();
      setError(null);
      setUploading(true);
      setUploadProgress(0);
      try {
        const meta = await uploadVideo(file, setUploadProgress);
        const shortSide = Math.min(meta.width, meta.height);
        const scaledTolerance = Math.max(4, Math.min(60, Math.round((15 * shortSide) / 720)));
        setVideoMeta(meta);
        setConfig((prev) => ({
          ...prev,
          tolerance_pixels: scaledTolerance,
          boundary: {
            start: [0.15, 0.5],
            end: [0.85, 0.5],
          },
        }));
        setJobId(null);
        setJobStatus(null);
        setResults(null);
        setStage("configure");
      } catch (err) {
        setError(extractApiError(err, "Failed to upload video. Please try again."));
      } finally {
        setUploading(false);
      }
    },
    [stopPolling]
  );

  const startAnalysis = useCallback(async () => {
    if (!videoMeta) return;
    stopPolling();
    setError(null);
    setResults(null);

    try {
      // Clear any abandoned background job from an earlier tab refresh before queuing a new run
      try {
        await cancelAllActiveJobs();
      } catch {
        // Non-fatal
      }

      const created = await createProcessingJob(videoMeta.video_id, config);
      setJobId(created.job_id);
      setJobStatus({
        job_id: created.job_id,
        status: created.status,
        progress: 0,
        processed_frames: 0,
        total_frames: videoMeta.frame_count,
        stage: "Queued for AI processing",
        elapsed_seconds: 0,
        error: null,
      });
      setStage("processing");

      const pollOnce = async () => {
        try {
          const status = await fetchJobStatus(created.job_id);
          setJobStatus(status);

          if (status.status === "completed") {
            stopPolling();
            const finalResults = await fetchJobResults(created.job_id);
            setResults(finalResults);
            setStage("results");
          } else if (status.status === "failed") {
            stopPolling();
            setError(status.error || "Video processing failed. Please try again.");
            setStage("configure");
          } else if (status.status === "cancelled") {
            stopPolling();
            setStage("configure");
          }
        } catch (pollErr) {
          stopPolling();
          setError(extractApiError(pollErr, "Lost connection while polling job status."));
          setStage("configure");
        }
      };

      void pollOnce();
      pollTimerRef.current = window.setInterval(() => {
        void pollOnce();
      }, POLL_INTERVAL_MS);
    } catch (err) {
      setError(extractApiError(err, "Failed to start video processing job."));
      setStage("configure");
    }
  }, [videoMeta, config, stopPolling]);

  const cancelAnalysis = useCallback(async () => {
    stopPolling();
    try {
      await cancelAllActiveJobs();
    } catch {
      // Ignore cleanup errors
    }
    if (jobId) {
      try {
        await deleteJob(jobId);
      } catch {
        // Ignore cleanup errors on cancel
      }
    }
    setJobId(null);
    setJobStatus(null);
    setStage("configure");
  }, [jobId, stopPolling]);

  const resetAll = useCallback(async () => {
    stopPolling();
    const prevJobId = jobId;
    const prevVideoId = videoMeta?.video_id ?? null;
    if (prevJobId) {
      try {
        await deleteJob(prevJobId);
      } catch {
        // Ignore if already cleaned up
      }
    }
    if (prevVideoId) {
      try {
        await deleteVideo(prevVideoId);
      } catch {
        // Ignore if already cleaned up or still in use
      }
    }
    setStage("upload");
    setVideoMeta(null);
    setConfig((prev) => ({
      ...prev,
      boundary: { start: [0.15, 0.5], end: [0.85, 0.5] },
    }));
    setJobId(null);
    setJobStatus(null);
    setResults(null);
    setUploadProgress(0);
    setUploading(false);
    setError(null);
  }, [jobId, videoMeta, stopPolling]);

  const clearError = useCallback(() => setError(null), []);

  return {
    stage,
    videoMeta,
    config,
    setConfig,
    jobId,
    jobStatus,
    results,
    uploading,
    uploadProgress,
    error,
    clearError,
    handleUpload,
    startAnalysis,
    cancelAnalysis,
    resetAll,
  };
}
