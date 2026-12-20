import { ArrowRight, Timer, Users } from "lucide-react";

interface StatisticsCardsProps {
  hasResults: boolean;
  isProcessing: boolean;
  currentIn: number;
  currentOut: number;
  currentTotal: number;
  finalIn: number;
  finalOut: number;
  finalTotal: number;
  processingTimeSeconds: number | null;
  processedFrames: number | null;
  totalFrames: number | null;
  averageFps: number | null;
}

export function StatisticsCards({
  hasResults,
  isProcessing,
  currentIn,
  currentOut,
  currentTotal,
  finalIn,
  finalOut,
  finalTotal,
  processingTimeSeconds,
  processedFrames,
  totalFrames,
  averageFps,
}: StatisticsCardsProps) {
  const inPct = hasResults && finalTotal > 0 ? Math.round((finalIn / finalTotal) * 100) : null;
  const outPct = hasResults && finalTotal > 0 ? Math.round((finalOut / finalTotal) * 100) : null;

  return (
    <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
      {/* 1. People IN — Soft mint pastel card matching mockup */}
      <div className="rounded-2xl border border-emerald-200/80 bg-gradient-to-br from-[#ECFDF5] via-[#F6FEF9] to-white p-3.5 shadow-[0_4px_16px_rgba(16,185,129,0.06)]">
        <div className="flex items-center justify-between gap-2">
          <div className="flex min-w-0 items-center gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-emerald-100 text-emerald-600">
              <ArrowRight className="h-5 w-5 stroke-[2.5]" />
            </div>
            <div className="min-w-0">
              <div className="truncate text-xs font-semibold text-slate-600">People IN</div>
              <div className="font-mono text-2xl font-extrabold leading-tight text-slate-900">
                {hasResults ? currentIn : "—"}
              </div>
            </div>
          </div>

          <span className="shrink-0 rounded-full bg-emerald-100 px-2.5 py-0.5 text-[10px] font-bold text-emerald-700">
            {hasResults ? (inPct !== null ? `↑ ${inPct}%` : `Final: ${finalIn}`) : "Ready"}
          </span>
        </div>
      </div>

      {/* 2. People OUT — Soft sky pastel card matching mockup */}
      <div className="rounded-2xl border border-sky-200/80 bg-gradient-to-br from-[#EFF6FF] via-[#F6FAFF] to-white p-3.5 shadow-[0_4px_16px_rgba(59,130,246,0.06)]">
        <div className="flex items-center justify-between gap-2">
          <div className="flex min-w-0 items-center gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-sky-100 text-blue-600">
              <ArrowRight className="h-5 w-5 stroke-[2.5]" />
            </div>
            <div className="min-w-0">
              <div className="truncate text-xs font-semibold text-slate-600">People OUT</div>
              <div className="font-mono text-2xl font-extrabold leading-tight text-slate-900">
                {hasResults ? currentOut : "—"}
              </div>
            </div>
          </div>

          <span className="shrink-0 rounded-full bg-sky-100 px-2.5 py-0.5 text-[10px] font-bold text-blue-700">
            {hasResults ? (outPct !== null ? `↑ ${outPct}%` : `Final: ${finalOut}`) : "Ready"}
          </span>
        </div>
      </div>

      {/* 3. Total Crossings — Soft lavender pastel card matching mockup */}
      <div className="rounded-2xl border border-violet-200/80 bg-gradient-to-br from-[#F5F3FF] via-[#FAF8FF] to-white p-3.5 shadow-[0_4px_16px_rgba(124,58,237,0.07)]">
        <div className="flex items-center justify-between gap-2">
          <div className="flex min-w-0 items-center gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-violet-100 text-[#7C3AED]">
              <Users className="h-5 w-5" />
            </div>
            <div className="min-w-0">
              <div className="truncate text-xs font-semibold text-slate-600">
                Total Crossings
              </div>
              <div className="font-mono text-2xl font-extrabold leading-tight text-slate-900">
                {hasResults ? currentTotal : "—"}
              </div>
            </div>
          </div>

          <span className="shrink-0 rounded-full bg-violet-100 px-2.5 py-0.5 text-[10px] font-bold text-[#6D28D9]">
            {hasResults ? `Total: ${finalTotal}` : "Idle"}
          </span>
        </div>
      </div>

      {/* 4. Processing Time — Cool slate/lavender card matching mockup */}
      <div className="rounded-2xl border border-indigo-100 bg-gradient-to-br from-[#F8FAFC] via-white to-[#F5F3FF]/60 p-3.5 shadow-[0_4px_16px_rgba(30,41,82,0.05)]">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-indigo-50 text-[#1E2952]">
            <Timer className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <div className="truncate text-xs font-semibold text-slate-600">Processing Time</div>
            <div className="font-mono text-xl font-extrabold leading-tight text-slate-900">
              {processingTimeSeconds !== null
                ? `${processingTimeSeconds.toFixed(1)} s`
                : "—"}
            </div>
            <div className="truncate text-[10px] font-medium text-slate-500">
              {hasResults && processedFrames !== null && averageFps !== null
                ? `${processedFrames} frames • ${averageFps.toFixed(1)} FPS`
                : isProcessing && processedFrames !== null && totalFrames !== null
                  ? `${processedFrames} / ${totalFrames} frames`
                  : "Awaiting analysis"}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
