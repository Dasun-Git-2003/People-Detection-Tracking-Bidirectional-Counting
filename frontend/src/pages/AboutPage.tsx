import { ArrowLeftRight, Cpu, Github, Layers, Radar, ShieldCheck } from "lucide-react";
import type { HealthInfo } from "../types";

interface AboutPageProps {
  health: HealthInfo | null;
}

export function AboutPage({ health }: AboutPageProps) {
  return (
    <div className="space-y-5">
      <div className="glass-panel rounded-2xl p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="max-w-2xl space-y-2">
            <span className="inline-flex items-center rounded-full border border-violet-200 bg-violet-50 px-3 py-1 text-[11px] font-bold text-[#6D28D9]">
              Webtezza AI Developer Intern Assessment
            </span>
            <h2 className="text-2xl font-extrabold text-[#1E2952]">
              FlowTrack <span className="text-[#7C3AED]">AI</span> Architecture &amp; Documentation
            </h2>
            <p className="text-xs leading-relaxed text-slate-600 sm:text-sm">
              FlowTrack AI performs real local computer vision inference on uploaded MP4 footage
              using pretrained Ultralytics YOLO11n person detection, ByteTrack multi-object
              tracking, and a custom hysteresis-aware bidirectional counting state machine.
            </p>
          </div>

          {health?.github_repo_url && (
            <a
              href={health.github_repo_url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#6366F1] via-[#7C3AED] to-[#9333EA] px-4 py-2.5 text-xs font-bold text-white shadow-sm transition hover:brightness-110"
            >
              <Github className="h-4 w-4" />
              View Source on GitHub
            </a>
          )}
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        <div className="glass-panel rounded-2xl p-5 space-y-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-cyan-50 text-cyan-600">
            <Radar className="h-5 w-5" />
          </div>
          <h3 className="text-sm font-bold text-slate-900">YOLO11n + ByteTrack</h3>
          <p className="text-xs leading-relaxed text-slate-600">
            Detects COCO class 0 (person) per frame and associates persistent tracking IDs across
            brief partial occlusions with explicit per-job tracker resets.
          </p>
        </div>

        <div className="glass-panel rounded-2xl p-5 space-y-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600">
            <ArrowLeftRight className="h-5 w-5" />
          </div>
          <h3 className="text-sm font-bold text-slate-900">Custom Counting Engine</h3>
          <p className="text-xs leading-relaxed text-slate-600">
            Combines signed perpendicular distance, a hysteresis tolerance zone, consecutive
            finite-segment intersection, and jump rejection—without permanent counted-ID locks.
          </p>
        </div>

        <div className="glass-panel rounded-2xl p-5 space-y-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
            <Layers className="h-5 w-5" />
          </div>
          <h3 className="text-sm font-bold text-slate-900">Browser-Ready Playback</h3>
          <p className="text-xs leading-relaxed text-slate-600">
            Annotated videos are transcoded via FFmpeg into H.264 yuv420p MP4 with fast-start
            metadata and synchronized live via requestVideoFrameCallback.
          </p>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="glass-panel rounded-2xl p-5 space-y-3">
          <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
            <Cpu className="h-4 w-4 text-indigo-600" />
            Live Runtime Environment
          </div>
          <dl className="divide-y divide-slate-100 text-xs">
            <div className="flex justify-between py-2">
              <dt className="text-slate-500">Model</dt>
              <dd className="font-mono font-semibold text-slate-900">
                {health?.model || "YOLO11n"} (COCO class 0)
              </dd>
            </div>
            <div className="flex justify-between py-2">
              <dt className="text-slate-500">Tracker</dt>
              <dd className="font-mono font-semibold text-slate-900">
                {health?.tracker || "ByteTrack"}
              </dd>
            </div>
            <div className="flex justify-between py-2">
              <dt className="text-slate-500">Device</dt>
              <dd className="font-mono font-semibold text-emerald-700">
                {health?.device || "CPU"}
              </dd>
            </div>
            <div className="flex justify-between gap-4 py-2">
              <dt className="text-slate-500">Hardware</dt>
              <dd className="text-right font-mono text-slate-700">
                {health?.hardware_name || "Detecting..."}
              </dd>
            </div>
          </dl>
        </div>

        <div className="glass-panel rounded-2xl p-5 space-y-3">
          <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
            <ShieldCheck className="h-4 w-4 text-cyan-600" />
            Edge Cases &amp; Honesty Notes
          </div>
          <ul className="space-y-2 text-xs leading-relaxed text-slate-600">
            <li>• Rejects turnbacks, boundary jitter, walk-arounds outside endpoints, and teleport jumps.</li>
            <li>• Allows the same person to enter and exit repeatedly without duplicate counting.</li>
            <li>• ByteTrack does not guarantee permanent ID preservation during severe crowd occlusion.</li>
            <li>• All counts and performance metrics are measured directly from live inference runs.</li>
          </ul>
        </div>
      </div>
    </div>
  );
}
