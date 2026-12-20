import axios from "axios";
import type {
  AnalysisConfig,
  HealthInfo,
  JobCreatedResponse,
  JobResults,
  JobStatus,
  UploadedVideoMetadata,
} from "../types";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/+$/, "");

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 300_000,
});

export function resolveApiUrl(path: string): string {
  if (!path) return "";
  if (path.startsWith("http://") || path.startsWith("https://")) return path;
  return `${API_BASE_URL}${path.startsWith("/") ? path : `/${path}`}`;
}

export function extractApiError(error: unknown, fallback: string): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail;
    if (typeof detail === "string" && detail.trim()) {
      return detail;
    }
    if (error.code === "ERR_NETWORK") {
      return "Unable to connect to the FlowTrack AI backend server.";
    }
  }
  if (error instanceof Error && error.message) {
    return error.message;
  }
  return fallback;
}

export async function fetchHealth(): Promise<HealthInfo> {
  const { data } = await apiClient.get<HealthInfo>("/health");
  return data;
}

export async function uploadVideo(
  file: File,
  onUploadProgress?: (percent: number) => void
): Promise<UploadedVideoMetadata> {
  const formData = new FormData();
  formData.append("file", file);
  const { data } = await apiClient.post<UploadedVideoMetadata>("/api/videos/upload", formData, {
    headers: { "Content-Type": "multipart/form-data" },
    onUploadProgress: (evt) => {
      if (onUploadProgress && evt.total) {
        onUploadProgress(Math.round((evt.loaded / evt.total) * 100));
      }
    },
  });
  return data;
}

export async function createProcessingJob(
  videoId: string,
  config: AnalysisConfig
): Promise<JobCreatedResponse> {
  if (!config.boundary) {
    throw new Error("Please define a valid counting boundary before starting analysis.");
  }
  const payload = {
    video_id: videoId,
    boundary: config.boundary,
    entry_side: config.entry_side,
    accuracy_mode: config.accuracy_mode,
    model_name: config.model_name,
    imgsz: config.imgsz,
    confidence: config.confidence,
    iou_threshold: config.iou_threshold,
    tracker_type: config.tracker_type,
    tolerance_pixels: config.tolerance_pixels,
    anchor_type: config.anchor_type,
    trajectory_smoothing: config.trajectory_smoothing,
    image_enhancement: config.image_enhancement,
    debug_mode: config.debug_mode,
    show_trajectories: config.show_trajectories,
    show_confidence: config.show_confidence,
    show_tolerance_zone: config.show_tolerance_zone,
    min_stable_frames: config.min_stable_frames,
  };
  const { data } = await apiClient.post<JobCreatedResponse>("/api/jobs", payload);
  return data;
}

export async function fetchJobStatus(jobId: string): Promise<JobStatus> {
  const { data } = await apiClient.get<JobStatus>(`/api/jobs/${jobId}/status`);
  return data;
}

export async function fetchJobResults(jobId: string): Promise<JobResults> {
  const { data } = await apiClient.get<JobResults>(`/api/jobs/${jobId}/results`);
  return data;
}

export async function deleteJob(jobId: string): Promise<void> {
  await apiClient.delete(`/api/jobs/${jobId}`);
}

export async function cancelAllActiveJobs(): Promise<void> {
  await apiClient.post("/api/jobs/cancel-active");
}

export async function deleteVideo(videoId: string): Promise<void> {
  await apiClient.delete(`/api/videos/${videoId}`);
}
