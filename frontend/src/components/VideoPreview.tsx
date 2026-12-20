import { Film } from "lucide-react";
import { resolveApiUrl } from "../services/api";
import type { AnalysisConfig, UploadedVideoMetadata } from "../types";
import { formatBytes } from "../utils/geometry";
import { BoundaryEditor } from "./BoundaryEditor";

interface VideoPreviewProps {
  videoMeta: UploadedVideoMetadata;
  config: AnalysisConfig;
  onChangeConfig: (next: AnalysisConfig) => void;
}

export function VideoPreview({
  videoMeta,
  config,
  onChangeConfig,
}: VideoPreviewProps) {
  return (
    <div className="rounded-2xl border border-[#253247] bg-[#151F30] p-5">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2 border-b border-[#253247] pb-3.5">
        <div className="flex items-center gap-2.5">
          <Film className="h-4 w-4 text-[#14B8A6]" />
          <h2 className="text-base font-semibold text-[#F8FAFC]">
            Configure Counting Boundary
          </h2>
        </div>
        <div className="flex flex-wrap items-center gap-3 text-xs text-[#94A3B8]">
          <span className="max-w-[180px] truncate font-medium text-[#F8FAFC]" title={videoMeta.filename}>
            {videoMeta.filename}
          </span>
          <span>
            {videoMeta.width}×{videoMeta.height}
          </span>
          <span>{videoMeta.fps.toFixed(1)} FPS</span>
          <span>{videoMeta.duration_seconds.toFixed(1)}s</span>
          <span>{formatBytes(videoMeta.file_size_bytes)}</span>
        </div>
      </div>

      <BoundaryEditor
        imageUrl={resolveApiUrl(videoMeta.preview_url)}
        videoWidth={videoMeta.width}
        videoHeight={videoMeta.height}
        boundary={config.boundary}
        entrySide={config.entry_side}
        tolerancePixels={config.tolerance_pixels}
        showToleranceZone={config.show_tolerance_zone}
        onChangeBoundary={(boundary) => onChangeConfig({ ...config, boundary })}
      />
    </div>
  );
}
