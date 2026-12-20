import { Cpu, Gauge } from "lucide-react";
import type { JobStatistics } from "../types";

interface PerformanceMetricsProps {
  stats: JobStatistics;
}

export function PerformanceMetrics({ stats }: PerformanceMetricsProps) {
  const rows = [
    { label: "AI Model", value: stats.model },
    { label: "Tracking Algorithm", value: stats.tracker },
    { label: "Processing Device", value: stats.device },
    { label: "Hardware", value: stats.hardware_name },
    { label: "Video Resolution", value: `${stats.video_width} × ${stats.video_height}` },
    { label: "Video Duration", value: `${stats.video_duration_seconds.toFixed(2)}s (${stats.video_fps.toFixed(1)} FPS)` },
    { label: "Processed / Total Frames", value: `${stats.processed_frames} / ${stats.total_frames}` },
    {
      label: "Model Inference (YOLO+Track)",
      value: `${stats.inference_time_seconds.toFixed(2)}s (${stats.inference_fps.toFixed(1)} FPS)`,
    },
    {
      label: "End-to-End Pipeline",
      value: `${stats.processing_time_seconds.toFixed(2)}s (${stats.average_processing_fps.toFixed(1)} FPS)`,
    },
    { label: "Audio Track", value: stats.audio_preserved ? "Preserved" : "Stripped (visual export)" },
  ];

  return (
    <div className="rounded-2xl border border-[#253247] bg-[#151F30] p-5 space-y-4">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Gauge className="h-4 w-4 text-[#14B8A6]" />
          <h3 className="text-base font-semibold text-[#F8FAFC]">
            Processing Performance
          </h3>
        </div>
        <span className="inline-flex items-center gap-1 rounded-md border border-[#253247] bg-[#111827] px-2 py-0.5 text-[11px] font-medium text-[#34D399]">
          <Cpu className="h-3 w-3" />
          Measured
        </span>
      </div>

      <dl className="divide-y divide-[#253247]/70 text-xs">
        {rows.map((row) => (
          <div key={row.label} className="flex items-center justify-between gap-4 py-2">
            <dt className="text-[#94A3B8]">{row.label}</dt>
            <dd className="text-right font-mono font-medium text-[#F8FAFC] break-all">
              {row.value}
            </dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
