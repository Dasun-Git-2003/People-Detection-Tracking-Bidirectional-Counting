import { useState } from "react";
import { Download, Play, Users } from "lucide-react";
import type { CrossingDirection, CrossingEvent } from "../types";
import { formatTimestamp } from "../utils/geometry";

interface EventHistoryProps {
  events: CrossingEvent[];
  currentTime: number;
  csvUrl: string | null;
  onSeekToEvent: (timestampSeconds: number) => void;
}

type DirectionFilter = "ALL" | CrossingDirection;

export function EventHistory({
  events,
  currentTime,
  csvUrl,
  onSeekToEvent,
}: EventHistoryProps) {
  const [filter, setFilter] = useState<DirectionFilter>("ALL");

  const inTotal = events.filter((e) => e.direction === "IN").length;
  const outTotal = events.filter((e) => e.direction === "OUT").length;
  const filtered = events.filter((ev) => filter === "ALL" || ev.direction === filter);

  return (
    <div className="glass-panel flex h-full flex-col rounded-2xl p-3.5">
      <div className="flex items-center justify-between gap-2 pb-3">
        <div className="flex items-center gap-2">
          <Users className="h-4 w-4 text-[#7C3AED]" />
          <h3 className="text-sm font-bold text-[#1E2952]">
            Crossing Events{" "}
            <span className="font-mono font-semibold text-slate-500">({events.length})</span>
          </h3>
        </div>

        {csvUrl ? (
          <a
            href={csvUrl}
            download
            className="inline-flex items-center gap-1.5 rounded-full border border-violet-300 bg-violet-50 px-3 py-1 text-[11px] font-semibold text-[#6D28D9] transition hover:bg-violet-100"
          >
            <Download className="h-3 w-3" />
            Export CSV
          </a>
        ) : (
          <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-[11px] font-medium text-slate-400">
            <Download className="h-3 w-3" />
            Export CSV
          </span>
        )}
      </div>

      {/* Filter pills matching exact mockup colors */}
      <div className="mb-3 grid grid-cols-3 gap-1.5">
        <button
          type="button"
          onClick={() => setFilter("ALL")}
          className={`rounded-full px-2.5 py-1.5 text-[11px] font-bold transition ${
            filter === "ALL"
              ? "bg-gradient-to-r from-[#6D28D9] to-[#8B5CF6] text-white shadow-sm"
              : "bg-slate-100 text-slate-600 hover:bg-violet-50 hover:text-[#6D28D9]"
          }`}
        >
          All ({events.length})
        </button>

        <button
          type="button"
          onClick={() => setFilter("IN")}
          className={`rounded-full px-2.5 py-1.5 text-[11px] font-bold transition ${
            filter === "IN"
              ? "bg-emerald-500 text-white shadow-sm"
              : "bg-emerald-100/80 text-emerald-800 hover:bg-emerald-200/80"
          }`}
        >
          IN ({inTotal})
        </button>

        <button
          type="button"
          onClick={() => setFilter("OUT")}
          className={`rounded-full px-2.5 py-1.5 text-[11px] font-bold transition ${
            filter === "OUT"
              ? "bg-blue-500 text-white shadow-sm"
              : "bg-blue-100/80 text-blue-800 hover:bg-blue-200/80"
          }`}
        >
          OUT ({outTotal})
        </button>
      </div>

      {/* Event table */}
      {filtered.length === 0 ? (
        <div className="flex flex-1 flex-col items-center justify-center rounded-xl border border-dashed border-indigo-100 bg-[#F8F9FD] px-4 py-10 text-center">
          <p className="text-xs font-semibold text-slate-700">
            {events.length === 0 ? "No crossing events yet" : "No events match this filter"}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">
            {events.length === 0
              ? "Confirmed IN & OUT crossings will appear here after analysis."
              : "Switch tabs above to view other directions."}
          </p>
        </div>
      ) : (
        <div className="max-h-[320px] flex-1 overflow-auto rounded-xl border border-indigo-100/80 bg-white 2xl:max-h-[420px]">
          <table className="w-full text-left text-xs">
            <thead className="sticky top-0 bg-[#F8F9FD] text-[10px] font-bold uppercase tracking-wider text-slate-500">
              <tr className="border-b border-indigo-100">
                <th className="px-2 py-2">#</th>
                <th className="px-1.5 py-2">ID</th>
                <th className="px-1.5 py-2">Dir</th>
                <th className="px-1.5 py-2 text-right">Time</th>
                <th className="px-1.5 py-2 text-center" aria-label="Jump" />
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filtered.map((ev, idx) => {
                const isReached = ev.timestamp_seconds <= currentTime + 0.005;
                return (
                  <tr
                    key={ev.event_id}
                    onClick={() => onSeekToEvent(ev.timestamp_seconds)}
                    className={`cursor-pointer transition hover:bg-violet-50/70 ${
                      isReached ? "text-slate-900" : "text-slate-400"
                    }`}
                    title="Click to jump playback to this crossing"
                  >
                    <td className="px-2 py-2 font-mono text-[11px]">{idx + 1}</td>
                    <td className="px-1.5 py-2 font-mono text-[11px] font-semibold">
                      {ev.track_id}
                    </td>
                    <td className="px-1.5 py-2">
                      <span
                        className={`inline-flex min-w-[40px] justify-center rounded-full px-2 py-0.5 text-[10px] font-bold tracking-wide ${
                          ev.direction === "IN"
                            ? "bg-emerald-100 text-emerald-800"
                            : "bg-blue-100 text-blue-800"
                        }`}
                      >
                        {ev.direction}
                      </span>
                    </td>
                    <td className="px-1.5 py-2 text-right font-mono text-[11px]">
                      {formatTimestamp(ev.timestamp_seconds)}
                    </td>
                    <td className="px-1.5 py-2 text-center">
                      <span className="inline-flex h-5 w-5 items-center justify-center rounded-full border border-violet-300 bg-violet-50 text-[#7C3AED]">
                        <Play className="h-2.5 w-2.5 fill-current" />
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
