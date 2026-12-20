import { ArrowLeftRight } from "lucide-react";
import type { EntrySide } from "../types";

interface DirectionSelectorProps {
  entrySide: EntrySide;
  onChange: (side: EntrySide) => void;
}

export function DirectionSelector({ entrySide, onChange }: DirectionSelectorProps) {
  return (
    <div className="rounded-2xl border border-[#253247] bg-[#151F30] p-5 space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-sm font-semibold text-[#F8FAFC]">Entry Direction</h3>
          <p className="mt-0.5 text-xs text-[#94A3B8]">
            Choose which side of the boundary counts as IN
          </p>
        </div>
        <button
          type="button"
          onClick={() => onChange(entrySide === "positive" ? "negative" : "positive")}
          className="inline-flex items-center gap-1.5 rounded-lg border border-[#253247] bg-[#111827] px-3 py-1.5 text-xs font-medium text-[#14B8A6] transition hover:border-[#14B8A6]"
        >
          <ArrowLeftRight className="h-3.5 w-3.5" />
          Reverse
        </button>
      </div>

      <div className="grid grid-cols-2 gap-2.5">
        <button
          type="button"
          onClick={() => onChange("positive")}
          className={`rounded-xl border px-3 py-2.5 text-left transition ${
            entrySide === "positive"
              ? "border-[#34D399] bg-[#34D399]/10 text-[#F8FAFC]"
              : "border-[#253247] bg-[#111827] text-[#94A3B8] hover:border-[#334155]"
          }`}
        >
          <div className="text-xs font-semibold text-[#34D399]">- Side → + Side</div>
          <div className="mt-0.5 text-[11px] text-[#94A3B8]">Positive side is IN</div>
        </button>

        <button
          type="button"
          onClick={() => onChange("negative")}
          className={`rounded-xl border px-3 py-2.5 text-left transition ${
            entrySide === "negative"
              ? "border-[#34D399] bg-[#34D399]/10 text-[#F8FAFC]"
              : "border-[#253247] bg-[#111827] text-[#94A3B8] hover:border-[#334155]"
          }`}
        >
          <div className="text-xs font-semibold text-[#34D399]">+ Side → - Side</div>
          <div className="mt-0.5 text-[11px] text-[#94A3B8]">Negative side is IN</div>
        </button>
      </div>
    </div>
  );
}
