export type WorkflowStage = "upload" | "configure" | "processing" | "results";

export type EntrySide = "positive" | "negative";
export type AnchorType = "bottom_center" | "center";
export type CrossingDirection = "IN" | "OUT";
export type AccuracyMode = "fast" | "balanced" | "high_accuracy" | "custom";
export type ModelChoice =
  | "yolo11n.pt"
  | "yolo11s.pt"
  | "yolo11m.pt"
  | "yolo11l.pt"
  | "yolo11x.pt";
export type TrackerChoice = "bytetrack" | "botsort";
export type EnhancementChoice = "none" | "clahe" | "auto";

export type JobStatusType =
  | "queued"
  | "processing"
  | "encoding"
  | "completed"
  | "failed"
  | "cancelled";

export type NormalizedPoint = [number, number];

export interface BoundaryPoints {
  start: NormalizedPoint;
  end: NormalizedPoint;
}

export interface HealthInfo {
  status: string;
  app_name: string;
  version: string;
  model: string;
  tracker: string;
  device: string;
  hardware_name: string;
  cuda_available: boolean;
  ffmpeg_available: boolean;
  max_file_size_mb: number;
  max_video_duration_seconds: number;
  github_repo_url: string;
}

export interface UploadedVideoMetadata {
  video_id: string;
  filename: string;
  width: number;
  height: number;
  fps: number;
  duration_seconds: number;
  frame_count: number;
  file_size_bytes: number;
  preview_url: string;
}

export interface AnalysisConfig {
  boundary: BoundaryPoints | null;
  entry_side: EntrySide;
  accuracy_mode: AccuracyMode;
  model_name: ModelChoice;
  imgsz: number;
  confidence: number;
  iou_threshold: number;
  tracker_type: TrackerChoice;
  tolerance_pixels: number;
  anchor_type: AnchorType;
  trajectory_smoothing: boolean;
  image_enhancement: EnhancementChoice;
  debug_mode: boolean;
  show_trajectories: boolean;
  show_confidence: boolean;
  show_tolerance_zone: boolean;
  min_stable_frames: number;
}

export interface JobCreatedResponse {
  job_id: string;
  video_id: string;
  status: JobStatusType;
  message: string;
}

export interface JobStatus {
  job_id: string;
  status: JobStatusType;
  progress: number;
  processed_frames: number;
  total_frames: number;
  stage: string;
  elapsed_seconds: number;
  error: string | null;
}

export interface CrossingEvent {
  event_id: string;
  track_id: number;
  direction: CrossingDirection;
  frame_index: number;
  timestamp_seconds: number;
  position: {
    x: number;
    y: number;
  };
  intersection_timestamp_seconds?: number | null;
}

export interface JobStatistics {
  in_count: number;
  out_count: number;
  total_crossings: number;
  processing_time_seconds: number;
  inference_time_seconds: number;
  average_processing_fps: number;
  inference_fps: number;
  processed_frames: number;
  total_frames: number;
  video_width: number;
  video_height: number;
  video_fps: number;
  video_duration_seconds: number;
  model: string;
  tracker: string;
  device: string;
  hardware_name: string;
  audio_preserved: boolean;
  accuracy_mode: string;
  imgsz: number;
  iou_threshold: number;
  image_enhancement: string;
  trajectory_smoothing: boolean;
  debug_mode: boolean;
  raw_detections_total: number;
  tracked_detections_total: number;
  untracked_detections_total: number;
  unique_tracks_count: number;
  peak_lost_tracks: number;
  peak_memory_mb?: number | null;
}

export interface JobResults {
  job_id: string;
  status: JobStatusType;
  video_url: string;
  events_csv_url: string;
  statistics: JobStatistics;
  events: CrossingEvent[];
}
