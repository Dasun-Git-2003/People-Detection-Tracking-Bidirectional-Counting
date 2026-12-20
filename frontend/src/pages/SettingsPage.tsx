import { AlertTriangle, RotateCcw, Shield, SlidersHorizontal } from "lucide-react";
import {
  applyAccuracyMode,
  DEFAULT_ANALYSIS_CONFIG,
} from "../hooks/useVideoProcessing";
import type {
  AccuracyMode,
  AnalysisConfig,
  AnchorType,
  EnhancementChoice,
  HealthInfo,
  ModelChoice,
  TrackerChoice,
} from "../types";

interface SettingsPageProps {
  config: AnalysisConfig;
  health: HealthInfo | null;
  onChangeConfig: (next: AnalysisConfig) => void;
}

const MODE_CARDS: { id: AccuracyMode; title: string; subtitle: string }[] = [
  { id: "fast", title: "Fast Mode", subtitle: "YOLO11n · 640px · Max CPU speed" },
  { id: "balanced", title: "Balanced (Default)", subtitle: "YOLO11s · 960px · Recommended" },
  { id: "high_accuracy", title: "High Accuracy", subtitle: "YOLO11m · 1280px · Low-light + Smooth" },
  { id: "custom", title: "Custom Mode", subtitle: "Full manual CV & tracker control" },
];

export function SettingsPage({ config, health, onChangeConfig }: SettingsPageProps) {
  const maxSeconds = health?.max_video_duration_seconds ?? 300;
  const maxDurationText =
    maxSeconds >= 60 && maxSeconds % 60 === 0
      ? `${Math.round(maxSeconds / 60)} min (${Math.round(maxSeconds)}s)`
      : `${Math.round(maxSeconds)}s`;

  const isHeavyCpu =
    !health?.cuda_available &&
    (config.accuracy_mode === "high_accuracy" ||
      config.imgsz >= 1280 ||
      ["yolo11m.pt", "yolo11l.pt", "yolo11x.pt"].includes(config.model_name));

  const updateCustom = (patch: Partial<AnalysisConfig>) => {
    onChangeConfig({ ...config, ...patch, accuracy_mode: "custom" });
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-extrabold text-[#1E2952]">Engine &amp; Accuracy Settings</h2>
          <p className="mt-0.5 text-xs font-medium text-slate-500">
            Select an Accuracy Mode preset or fine-tune YOLO11, tracker, enhancement, and debug parameters.
          </p>
        </div>
        <button
          type="button"
          onClick={() =>
            onChangeConfig({ ...DEFAULT_ANALYSIS_CONFIG, boundary: config.boundary })
          }
          className="inline-flex items-center gap-1.5 rounded-xl border border-violet-200 bg-violet-50 px-3.5 py-2 text-xs font-semibold text-[#6D28D9] transition hover:bg-violet-100"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          Reset to Balanced Defaults
        </button>
      </div>

      {/* Accuracy Mode Presets */}
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {MODE_CARDS.map((card) => {
          const selected = config.accuracy_mode === card.id;
          return (
            <button
              key={card.id}
              type="button"
              onClick={() => onChangeConfig(applyAccuracyMode(config, card.id))}
              className={`rounded-2xl border p-4 text-left transition ${
                selected
                  ? "border-[#7C3AED] bg-gradient-to-br from-violet-50 to-white shadow-sm ring-1 ring-[#7C3AED]/30"
                  : "border-indigo-100 bg-white hover:border-violet-300"
              }`}
            >
              <div className="text-xs font-extrabold text-[#1E2952]">{card.title}</div>
              <div className="mt-1 text-[11px] font-medium text-slate-500">{card.subtitle}</div>
            </button>
          );
        })}
      </div>

      {isHeavyCpu && (
        <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
          <p>
            <strong>CPU Performance Notice:</strong> High-accuracy settings (YOLO11m/l/x or 1280px
            resolution) significantly increase CPU processing time and memory usage compared to
            Balanced (YOLO11s @ 960px) or Fast (YOLO11n @ 640px) modes.
          </p>
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-12">
        <div className="glass-panel rounded-2xl p-5 space-y-5 lg:col-span-7">
          <div className="flex items-center gap-2 border-b border-indigo-100 pb-3">
            <SlidersHorizontal className="h-4 w-4 text-[#7C3AED]" />
            <h3 className="text-sm font-bold text-[#1E2952]">
              Detection, Tracking &amp; Preprocessing Parameters
            </h3>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block space-y-1.5">
              <span className="text-xs font-semibold text-slate-800">YOLO11 Model</span>
              <select
                value={config.model_name}
                onChange={(e) => updateCustom({ model_name: e.target.value as ModelChoice })}
                className="w-full rounded-xl border border-indigo-100 bg-[#F8F9FD] px-3 py-2 text-xs font-semibold text-[#1E2952] focus:border-[#7C3AED] focus:bg-white focus:outline-none"
              >
                <option value="yolo11n.pt">YOLO11n (Fastest · 5.4 MB)</option>
                <option value="yolo11s.pt">YOLO11s (Balanced · 18.4 MB)</option>
                <option value="yolo11m.pt">YOLO11m (High Accuracy · 38.8 MB)</option>
                <option value="yolo11l.pt">YOLO11l (Large · GPU Recommended)</option>
                <option value="yolo11x.pt">YOLO11x (Extra Large · GPU Recommended)</option>
              </select>
            </label>

            <label className="block space-y-1.5">
              <span className="text-xs font-semibold text-slate-800">Inference Resolution</span>
              <select
                value={config.imgsz}
                onChange={(e) => updateCustom({ imgsz: parseInt(e.target.value, 10) })}
                className="w-full rounded-xl border border-indigo-100 bg-[#F8F9FD] px-3 py-2 text-xs font-semibold text-[#1E2952] focus:border-[#7C3AED] focus:bg-white focus:outline-none"
              >
                <option value={640}>640px (Fastest)</option>
                <option value={960}>960px (Balanced — Recommended)</option>
                <option value={1280}>1280px (High Crowd Recall)</option>
              </select>
            </label>

            <label className="block space-y-1.5">
              <span className="text-xs font-semibold text-slate-800">Multi-Object Tracker</span>
              <select
                value={config.tracker_type}
                onChange={(e) => updateCustom({ tracker_type: e.target.value as TrackerChoice })}
                className="w-full rounded-xl border border-indigo-100 bg-[#F8F9FD] px-3 py-2 text-xs font-semibold text-[#1E2952] focus:border-[#7C3AED] focus:bg-white focus:outline-none"
              >
                <option value="bytetrack">ByteTrack (Recommended · Static CCTV)</option>
                <option value="botsort">BoT-SORT (Camera Motion Compensation)</option>
              </select>
            </label>

            <label className="block space-y-1.5">
              <span className="text-xs font-semibold text-slate-800">Image Enhancement</span>
              <select
                value={config.image_enhancement}
                onChange={(e) =>
                  updateCustom({ image_enhancement: e.target.value as EnhancementChoice })
                }
                className="w-full rounded-xl border border-indigo-100 bg-[#F8F9FD] px-3 py-2 text-xs font-semibold text-[#1E2952] focus:border-[#7C3AED] focus:bg-white focus:outline-none"
              >
                <option value="none">None (Original Frames)</option>
                <option value="auto">Auto Low-Light (Adaptive Gamma + CLAHE)</option>
                <option value="clahe">LAB CLAHE Contrast Boost</option>
              </select>
            </label>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-xs">
                <label htmlFor="settings-conf" className="font-semibold text-slate-800">
                  Confidence Threshold
                </label>
                <span className="rounded-md border border-violet-200 bg-violet-50 px-2 py-0.5 font-mono text-xs font-bold text-[#6D28D9]">
                  {config.confidence.toFixed(2)}
                </span>
              </div>
              <input
                id="settings-conf"
                type="range"
                min="0.05"
                max="0.50"
                step="0.05"
                value={config.confidence}
                onChange={(e) => updateCustom({ confidence: parseFloat(e.target.value) })}
                className="purple-range w-full"
              />
            </div>

            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-xs">
                <label htmlFor="settings-iou" className="font-semibold text-slate-800">
                  NMS IoU Threshold
                </label>
                <span className="rounded-md border border-violet-200 bg-violet-50 px-2 py-0.5 font-mono text-xs font-bold text-[#6D28D9]">
                  {config.iou_threshold.toFixed(2)}
                </span>
              </div>
              <input
                id="settings-iou"
                type="range"
                min="0.45"
                max="0.85"
                step="0.05"
                value={config.iou_threshold}
                onChange={(e) => updateCustom({ iou_threshold: parseFloat(e.target.value) })}
                className="purple-range w-full"
              />
            </div>

            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-xs">
                <label htmlFor="settings-tol" className="font-semibold text-slate-800">
                  Counting Tolerance
                </label>
                <span className="rounded-md border border-violet-200 bg-violet-50 px-2 py-0.5 font-mono text-xs font-bold text-[#6D28D9]">
                  {config.tolerance_pixels} px
                </span>
              </div>
              <input
                id="settings-tol"
                type="range"
                min="0"
                max="60"
                step="1"
                value={config.tolerance_pixels}
                onChange={(e) =>
                  onChangeConfig({ ...config, tolerance_pixels: parseInt(e.target.value, 10) })
                }
                className="purple-range w-full"
              />
            </div>

            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-xs">
                <label htmlFor="settings-stable" className="font-semibold text-slate-800">
                  Stable Confirmation
                </label>
                <span className="rounded-md border border-violet-200 bg-violet-50 px-2 py-0.5 font-mono text-xs font-bold text-[#6D28D9]">
                  {config.min_stable_frames} f
                </span>
              </div>
              <input
                id="settings-stable"
                type="range"
                min="1"
                max="5"
                step="1"
                value={config.min_stable_frames}
                onChange={(e) =>
                  onChangeConfig({ ...config, min_stable_frames: parseInt(e.target.value, 10) })
                }
                className="purple-range w-full"
              />
            </div>
          </div>

          <div className="space-y-1.5">
            <span className="block text-xs font-semibold text-slate-800">Tracking Anchor Point</span>
            <div className="grid gap-2.5 sm:grid-cols-2">
              {(
                [
                  {
                    id: "bottom_center",
                    label: "Bottom-Center (Recommended)",
                    desc: "Ground/foot contact for angled doorway cameras",
                  },
                  {
                    id: "center",
                    label: "Bounding Box Center",
                    desc: "Best for top-down / overhead cameras",
                  },
                ] as { id: AnchorType; label: string; desc: string }[]
              ).map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => onChangeConfig({ ...config, anchor_type: opt.id })}
                  className={`rounded-xl border p-3 text-left transition ${
                    config.anchor_type === opt.id
                      ? "border-[#7C3AED] bg-violet-50 text-[#1E2952]"
                      : "border-slate-200 bg-slate-50 text-slate-700 hover:border-violet-300"
                  }`}
                >
                  <div className="text-xs font-bold">{opt.label}</div>
                  <div className="mt-0.5 text-[11px] text-slate-500">{opt.desc}</div>
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="space-y-4 lg:col-span-5">
          <div className="glass-panel rounded-2xl p-5 space-y-3">
            <h3 className="border-b border-indigo-100 pb-2.5 text-sm font-bold text-[#1E2952]">
              Smoothing, Debug &amp; Overlay Controls
            </h3>

            {[
              {
                key: "trajectory_smoothing" as const,
                label: "EMA Trajectory Smoothing",
                desc: "Reduces bounding-box jitter near boundary without suppressing crossings",
                customSwitch: true,
              },
              {
                key: "debug_mode" as const,
                label: "Detection Debug Mode",
                desc: "Green boxes for confirmed tracks, Amber boxes for untracked detections + live HUD",
                customSwitch: false,
              },
              {
                key: "show_trajectories" as const,
                label: "Show Movement Trajectories",
                desc: "Render short motion trails behind tracked anchors",
                customSwitch: false,
              },
              {
                key: "show_confidence" as const,
                label: "Show Detection Confidence",
                desc: "Display YOLO confidence next to each track ID",
                customSwitch: false,
              },
              {
                key: "show_tolerance_zone" as const,
                label: "Show Tolerance Zone Band",
                desc: "Render translucent amber hysteresis band around boundary",
                customSwitch: false,
              },
            ].map((item) => {
              const enabled = config[item.key];
              return (
                <div
                  key={item.key}
                  className="flex items-center justify-between gap-3 rounded-xl border border-indigo-100/80 bg-[#F8F9FD] px-3.5 py-2.5"
                >
                  <div>
                    <div className="text-xs font-semibold text-[#1E2952]">{item.label}</div>
                    <div className="text-[11px] text-slate-500">{item.desc}</div>
                  </div>
                  <button
                    type="button"
                    role="switch"
                    aria-checked={enabled}
                    onClick={() =>
                      item.customSwitch
                        ? updateCustom({ [item.key]: !enabled })
                        : onChangeConfig({ ...config, [item.key]: !enabled })
                    }
                    className={`relative inline-flex h-5 w-10 shrink-0 items-center rounded-full transition ${
                      enabled
                        ? "bg-gradient-to-r from-[#6D28D9] to-[#8B5CF6]"
                        : "bg-slate-300"
                    }`}
                  >
                    <span
                      className={`inline-block h-3.5 w-3.5 transform rounded-full bg-white shadow-sm transition ${
                        enabled ? "translate-x-5" : "translate-x-1"
                      }`}
                    />
                  </button>
                </div>
              );
            })}
          </div>

          <div className="glass-panel rounded-2xl p-5 space-y-2.5">
            <div className="flex items-center gap-2 border-b border-indigo-100 pb-2.5">
              <Shield className="h-4 w-4 text-emerald-600" />
              <h3 className="text-sm font-bold text-[#1E2952]">Active Backend Limits</h3>
            </div>
            <dl className="divide-y divide-slate-100 text-xs">
              <div className="flex justify-between py-1.5">
                <dt className="text-slate-500">Max File Size</dt>
                <dd className="font-mono font-semibold text-[#1E2952]">
                  {health?.max_file_size_mb ?? 200} MB
                </dd>
              </div>
              <div className="flex justify-between py-1.5">
                <dt className="text-slate-500">Max Video Duration</dt>
                <dd className="font-mono font-semibold text-[#1E2952]">{maxDurationText}</dd>
              </div>
              <div className="flex justify-between py-1.5">
                <dt className="text-slate-500">FFmpeg Encoder</dt>
                <dd className="font-mono font-semibold text-emerald-700">
                  {health?.ffmpeg_available ? "Available (H.264)" : "Unavailable"}
                </dd>
              </div>
              <div className="flex justify-between py-1.5">
                <dt className="text-slate-500">Inference Runtime</dt>
                <dd className="font-mono font-semibold text-[#6D28D9]">
                  {health?.device || "CPU"}
                </dd>
              </div>
            </dl>
          </div>
        </div>
      </div>
    </div>
  );
}
