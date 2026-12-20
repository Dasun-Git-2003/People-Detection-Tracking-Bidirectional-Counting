import { useState } from "react";
import { ChevronDown, ChevronUp, SlidersHorizontal } from "lucide-react";
import type { AnalysisConfig, AnchorType } from "../types";

interface AdvancedSettingsProps {
  config: AnalysisConfig;
  onChange: (next: AnalysisConfig) => void;
}

export function AdvancedSettings({ config, onChange }: AdvancedSettingsProps) {
  const [expanded, setExpanded] = useState(true);

  return (
    <div className="rounded-2xl border border-[#253247] bg-[#151F30] p-5">
      <button
        type="button"
        onClick={() => setExpanded((prev) => !prev)}
        className="flex w-full items-center justify-between text-left"
      >
        <div className="flex items-center gap-2">
          <SlidersHorizontal className="h-4 w-4 text-[#14B8A6]" />
          <h3 className="text-sm font-semibold text-[#F8FAFC]">Advanced Settings</h3>
        </div>
        {expanded ? (
          <ChevronUp className="h-4 w-4 text-[#94A3B8]" />
        ) : (
          <ChevronDown className="h-4 w-4 text-[#94A3B8]" />
        )}
      </button>

      {expanded && (
        <div className="mt-4 space-y-4 border-t border-[#253247] pt-4">
          {/* Detection Confidence */}
          <div className="space-y-1.5">
            <div className="flex items-center justify-between text-xs">
              <label htmlFor="conf-slider" className="font-medium text-[#F8FAFC]">
                Detection Confidence
              </label>
              <span className="font-mono text-[#14B8A6]">{config.confidence.toFixed(2)}</span>
            </div>
            <input
              id="conf-slider"
              type="range"
              min="0.05"
              max="0.75"
              step="0.05"
              value={config.confidence}
              onChange={(e) =>
                onChange({ ...config, confidence: parseFloat(e.target.value) })
              }
              className="w-full accent-[#14B8A6]"
            />
            <p className="text-[11px] text-[#94A3B8]">
              Lower values (0.10 default) improve ByteTrack continuity during partial occlusions.
            </p>
          </div>

          {/* Hysteresis Tolerance */}
          <div className="space-y-1.5">
            <div className="flex items-center justify-between text-xs">
              <label htmlFor="tol-slider" className="font-medium text-[#F8FAFC]">
                Hysteresis Tolerance Zone
              </label>
              <span className="font-mono text-[#FBBF24]">{config.tolerance_pixels} px</span>
            </div>
            <input
              id="tol-slider"
              type="range"
              min="0"
              max="60"
              step="1"
              value={config.tolerance_pixels}
              onChange={(e) =>
                onChange({ ...config, tolerance_pixels: parseInt(e.target.value, 10) })
              }
              className="w-full accent-[#FBBF24]"
            />
            <p className="text-[11px] text-[#94A3B8]">
              Neutral buffer band around the boundary that prevents jitter false counts.
            </p>
          </div>

          {/* Anchor Point */}
          <div className="space-y-1.5">
            <span className="block text-xs font-medium text-[#F8FAFC]">
              Tracking Anchor Point
            </span>
            <div className="grid grid-cols-2 gap-2">
              {(
                [
                  { id: "bottom_center", label: "Bottom Center", desc: "Ground contact (default)" },
                  { id: "center", label: "Box Center", desc: "Overhead cameras" },
                ] as { id: AnchorType; label: string; desc: string }[]
              ).map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => onChange({ ...config, anchor_type: opt.id })}
                  className={`rounded-lg border px-2.5 py-2 text-left transition ${
                    config.anchor_type === opt.id
                      ? "border-[#14B8A6] bg-[#14B8A6]/10 text-[#F8FAFC]"
                      : "border-[#253247] bg-[#111827] text-[#94A3B8] hover:border-[#334155]"
                  }`}
                >
                  <div className="text-xs font-semibold">{opt.label}</div>
                  <div className="text-[10px] text-[#94A3B8]">{opt.desc}</div>
                </button>
              ))}
            </div>
          </div>

          {/* Overlay toggles */}
          <div className="space-y-2.5 pt-1">
            <label className="flex cursor-pointer items-center justify-between text-xs text-[#F8FAFC]">
              <span>Show movement trajectories</span>
              <input
                type="checkbox"
                checked={config.show_trajectories}
                onChange={(e) =>
                  onChange({ ...config, show_trajectories: e.target.checked })
                }
                className="h-4 w-4 rounded border-[#253247] bg-[#111827] accent-[#14B8A6]"
              />
            </label>

            <label className="flex cursor-pointer items-center justify-between text-xs text-[#F8FAFC]">
              <span>Show detection confidence</span>
              <input
                type="checkbox"
                checked={config.show_confidence}
                onChange={(e) =>
                  onChange({ ...config, show_confidence: e.target.checked })
                }
                className="h-4 w-4 rounded border-[#253247] bg-[#111827] accent-[#14B8A6]"
              />
            </label>

            <label className="flex cursor-pointer items-center justify-between text-xs text-[#F8FAFC]">
              <span>Show tolerance zone band</span>
              <input
                type="checkbox"
                checked={config.show_tolerance_zone}
                onChange={(e) =>
                  onChange({ ...config, show_tolerance_zone: e.target.checked })
                }
                className="h-4 w-4 rounded border-[#253247] bg-[#111827] accent-[#14B8A6]"
              />
            </label>
          </div>
        </div>
      )}
    </div>
  );
}
