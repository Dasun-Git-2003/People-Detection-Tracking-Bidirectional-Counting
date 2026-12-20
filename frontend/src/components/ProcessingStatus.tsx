import { Clock, Cpu, Film, Loader2, XCircle } from "lucide-react";
import type { JobStatus } from "../types";

interface ProcessingStatusProps {
  status: JobStatus;
  onCancel: () => void;
}

export function ProcessingStatus({ status, onCancel }: ProcessingStatusProps) {
  return (
    <div className="glass-panel flex h-full min-h-[320px] flex-col justify-center rounded-2xl p-6">
      <div className="mx-auto w-full max-w-lg space-y-5">
        <div className="flex items-start justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-violet-100 text-[#7C3AED]">
              <Loader2 className="h-5 w-5 animate-spin" />
            </div>
            <div>
              <h2 className="text-base font-extrabold text-[#1E2952]">
                Running AI Video Analysis
              </h2>
              <p className="mt-0.5 text-xs font-medium text-slate-500">{status.stage}</p>
            </div>
          </div>

          <span className="rounded-full border border-violet-200 bg-violet-50 px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-[#6D28D9]">
            {status.status}
          </span>
        </div>

        <div className="space-y-2">
          <div className="flex items-baseline justify-between">
            <span className="text-xs font-semibold text-slate-500">Live Backend Progress</span>
            <span className="font-mono text-2xl font-bold text-[#1E2952]">{status.progress}%</span>
          </div>
          <div className="h-3 w-full overflow-hidden rounded-full bg-indigo-50 p-0.5 ring-1 ring-indigo-100">
            <div
              className="h-full rounded-full bg-gradient-to-r from-[#6366F1] via-[#7C3AED] to-[#9333EA] transition-all duration-300"
              style={{ width: `${Math.max(3, status.progress)}%` }}
            />
          </div>
        </div>

        <div className="grid grid-cols-3 gap-2.5">
          <div className="rounded-xl border border-indigo-100 bg-[#F8F9FD] p-3">
            <div className="flex items-center gap-1.5 text-[11px] font-semibold text-slate-500">
              <Film className="h-3.5 w-3.5 text-[#7C3AED]" />
              Frames
            </div>
            <p className="mt-1 font-mono text-base font-bold text-[#1E2952]">
              {status.processed_frames}
              <span className="text-xs font-normal text-slate-500">/{status.total_frames}</span>
            </p>
          </div>

          <div className="rounded-xl border border-indigo-100 bg-[#F8F9FD] p-3">
            <div className="flex items-center gap-1.5 text-[11px] font-semibold text-slate-500">
              <Clock className="h-3.5 w-3.5 text-blue-600" />
              Elapsed
            </div>
            <p className="mt-1 font-mono text-base font-bold text-[#1E2952]">
              {status.elapsed_seconds.toFixed(1)}s
            </p>
          </div>

          <div className="rounded-xl border border-indigo-100 bg-[#F8F9FD] p-3">
            <div className="flex items-center gap-1.5 text-[11px] font-semibold text-slate-500">
              <Cpu className="h-3.5 w-3.5 text-emerald-600" />
              Pipeline
            </div>
            <p className="mt-1 text-xs font-bold text-[#1E2952]">YOLO11n + ByteTrack</p>
          </div>
        </div>

        <div className="flex items-center justify-between border-t border-indigo-100 pt-3.5 text-[11px] font-medium text-slate-500">
          <span>Polling live backend status every 1s</span>
          <button
            type="button"
            onClick={onCancel}
            className="inline-flex items-center gap-1.5 rounded-lg border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-semibold text-rose-700 transition hover:bg-rose-100"
          >
            <XCircle className="h-3.5 w-3.5" />
            Cancel Job
          </button>
        </div>
      </div>
    </div>
  );
}
