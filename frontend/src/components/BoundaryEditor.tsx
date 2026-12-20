import { useRef, useState, type PointerEvent } from "react";
import { RotateCcw } from "lucide-react";
import type { BoundaryPoints, EntrySide, NormalizedPoint } from "../types";
import {
  clamp01,
  clientPointToNormalized,
  pixelLineNormal,
} from "../utils/geometry";

interface BoundaryEditorProps {
  imageUrl: string;
  filename?: string;
  videoWidth: number;
  videoHeight: number;
  boundary: BoundaryPoints | null;
  entrySide: EntrySide;
  tolerancePixels: number;
  showToleranceZone: boolean;
  onChangeBoundary: (next: BoundaryPoints | null) => void;
}

type DragMode =
  | null
  | { type: "start" }
  | { type: "end" }
  | {
      type: "line";
      originPointer: NormalizedPoint;
      originBoundary: BoundaryPoints;
    };

export function BoundaryEditor({
  imageUrl,
  filename,
  videoWidth,
  videoHeight,
  boundary,
  entrySide,
  tolerancePixels,
  showToleranceZone,
  onChangeBoundary,
}: BoundaryEditorProps) {
  const svgRef = useRef<SVGSVGElement | null>(null);
  const [pendingStart, setPendingStart] = useState<NormalizedPoint | null>(null);
  const [hoverPoint, setHoverPoint] = useState<NormalizedPoint | null>(null);
  const [dragMode, setDragMode] = useState<DragMode>(null);

  const getNormalizedPointer = (evt: PointerEvent<SVGElement>): NormalizedPoint => {
    const svg = svgRef.current;
    if (!svg) return [0.5, 0.5];
    const rect = svg.getBoundingClientRect();
    return clientPointToNormalized(evt.clientX, evt.clientY, rect);
  };

  const handleSvgPointerDown = (evt: PointerEvent<SVGElement>) => {
    if (evt.target !== svgRef.current) return;
    const pt = getNormalizedPointer(evt);

    if (!pendingStart) {
      setPendingStart(pt);
      onChangeBoundary(null);
    } else {
      const dist = Math.hypot(pt[0] - pendingStart[0], pt[1] - pendingStart[1]);
      if (dist > 0.01) {
        onChangeBoundary({ start: pendingStart, end: pt });
        setPendingStart(null);
      }
    }
  };

  const handlePointerMove = (evt: PointerEvent<SVGElement>) => {
    const pt = getNormalizedPointer(evt);
    if (pendingStart) {
      setHoverPoint(pt);
      return;
    }
    if (!dragMode || !boundary) return;

    if (dragMode.type === "start") {
      onChangeBoundary({ start: pt, end: boundary.end });
    } else if (dragMode.type === "end") {
      onChangeBoundary({ start: boundary.start, end: pt });
    } else if (dragMode.type === "line") {
      const dx = pt[0] - dragMode.originPointer[0];
      const dy = pt[1] - dragMode.originPointer[1];
      const { start, end } = dragMode.originBoundary;
      const minDx = Math.max(-start[0], -end[0]);
      const maxDx = Math.min(1 - start[0], 1 - end[0]);
      const minDy = Math.max(-start[1], -end[1]);
      const maxDy = Math.min(1 - start[1], 1 - end[1]);
      const clampedDx = Math.max(minDx, Math.min(maxDx, dx));
      const clampedDy = Math.max(minDy, Math.min(maxDy, dy));
      onChangeBoundary({
        start: [
          Number(clamp01(start[0] + clampedDx).toFixed(4)),
          Number(clamp01(start[1] + clampedDy).toFixed(4)),
        ],
        end: [
          Number(clamp01(end[0] + clampedDx).toFixed(4)),
          Number(clamp01(end[1] + clampedDy).toFixed(4)),
        ],
      });
    }
  };

  const handlePointerUp = () => setDragMode(null);

  const handleReset = () => {
    setPendingStart(null);
    setHoverPoint(null);
    onChangeBoundary(null);
  };

  const applyPreset = (start: NormalizedPoint, end: NormalizedPoint) => {
    setPendingStart(null);
    setHoverPoint(null);
    onChangeBoundary({ start, end });
  };

  const p1: [number, number] | null = boundary
    ? [boundary.start[0] * videoWidth, boundary.start[1] * videoHeight]
    : null;
  const p2: [number, number] | null = boundary
    ? [boundary.end[0] * videoWidth, boundary.end[1] * videoHeight]
    : null;

  const scale = Math.max(0.6, Math.min(1.5, Math.min(videoWidth, videoHeight) / 720));
  const strokeW = 4 * scale;
  const handleR = 10 * scale;
  const arrowLen = 48 * scale;

  let zonePolygon = "";
  let mid: [number, number] = [videoWidth / 2, videoHeight / 2];
  let inTip: [number, number] = mid;
  let outTip: [number, number] = mid;
  let posLabelPt: [number, number] = mid;
  let negLabelPt: [number, number] = mid;

  if (p1 && p2) {
    const [nx, ny] = pixelLineNormal(p1, p2);
    mid = [(p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2];

    if (showToleranceZone && tolerancePixels > 0) {
      const tol = tolerancePixels;
      zonePolygon = [
        `${p1[0] + nx * tol},${p1[1] + ny * tol}`,
        `${p2[0] + nx * tol},${p2[1] + ny * tol}`,
        `${p2[0] - nx * tol},${p2[1] - ny * tol}`,
        `${p1[0] - nx * tol},${p1[1] - ny * tol}`,
      ].join(" ");
    }

    const inSign = entrySide === "positive" ? 1 : -1;
    const outSign = -inSign;

    inTip = [mid[0] + nx * inSign * arrowLen, mid[1] + ny * inSign * arrowLen];
    outTip = [mid[0] + nx * outSign * arrowLen, mid[1] + ny * outSign * arrowLen];

    const sideLabelOffset = Math.max(arrowLen + 26 * scale, tolerancePixels + 24 * scale);
    posLabelPt = [mid[0] + nx * sideLabelOffset, mid[1] + ny * sideLabelOffset];
    negLabelPt = [mid[0] - nx * sideLabelOffset, mid[1] - ny * sideLabelOffset];
  }

  return (
    <div className="glass-panel rounded-2xl p-4 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="text-xs font-medium text-slate-600">
          {pendingStart
            ? "Click a second point on the frame to complete the boundary."
            : boundary
              ? "Drag endpoints or the yellow line to position the counting gate."
              : "Click two points on the frame to draw the counting boundary."}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => applyPreset([0.1, 0.55], [0.9, 0.55])}
            className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-semibold text-slate-700 transition hover:border-cyan-400 hover:bg-cyan-50 hover:text-cyan-800"
          >
            Horizontal
          </button>
          <button
            type="button"
            onClick={() => applyPreset([0.5, 0.12], [0.5, 0.88])}
            className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-semibold text-slate-700 transition hover:border-cyan-400 hover:bg-cyan-50 hover:text-cyan-800"
          >
            Vertical
          </button>
          <button
            type="button"
            onClick={() => applyPreset([0.18, 0.25], [0.82, 0.75])}
            className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-semibold text-slate-700 transition hover:border-cyan-400 hover:bg-cyan-50 hover:text-cyan-800"
          >
            Diagonal
          </button>
          <button
            type="button"
            onClick={handleReset}
            className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1 text-[11px] font-semibold text-rose-700 transition hover:bg-rose-100"
          >
            <RotateCcw className="h-3 w-3" />
            Reset
          </button>
        </div>
      </div>

      {/* Exact 1:1 aligned frame + SVG canvas */}
      <div className="relative flex items-center justify-center overflow-hidden rounded-xl border border-slate-200 bg-slate-950 p-1.5">
        {filename && (
          <div className="pointer-events-none absolute left-3 top-3 z-10 rounded-lg border border-white/15 bg-slate-900/80 px-2.5 py-1 text-[11px] font-semibold text-white backdrop-blur">
            {filename}
          </div>
        )}

        <div className="relative inline-block max-w-full select-none">
          <img
            src={imageUrl}
            alt="First decoded video frame"
            draggable={false}
            className="block max-h-[340px] w-auto max-w-full rounded-lg object-contain 2xl:max-h-[440px]"
          />

          <svg
            ref={svgRef}
            viewBox={`0 0 ${videoWidth} ${videoHeight}`}
            onPointerDown={handleSvgPointerDown}
            onPointerMove={handlePointerMove}
            onPointerUp={handlePointerUp}
            onPointerLeave={handlePointerUp}
            className="absolute inset-0 h-full w-full touch-none cursor-crosshair"
            aria-label="Interactive counting boundary canvas"
          >
            <defs>
              <marker id="arrow-in" markerWidth="8" markerHeight="8" refX="6" refY="4" orient="auto">
                <path d="M0,0 L8,4 L0,8 Z" fill="#34D399" />
              </marker>
              <marker id="arrow-out" markerWidth="8" markerHeight="8" refX="6" refY="4" orient="auto">
                <path d="M0,0 L8,4 L0,8 Z" fill="#38BDF8" />
              </marker>
            </defs>

            {pendingStart && (
              <>
                {hoverPoint && (
                  <line
                    x1={pendingStart[0] * videoWidth}
                    y1={pendingStart[1] * videoHeight}
                    x2={hoverPoint[0] * videoWidth}
                    y2={hoverPoint[1] * videoHeight}
                    stroke="#FDE047"
                    strokeWidth={strokeW}
                    strokeDasharray={`${10 * scale} ${7 * scale}`}
                  />
                )}
                <circle
                  cx={pendingStart[0] * videoWidth}
                  cy={pendingStart[1] * videoHeight}
                  r={handleR}
                  fill="#FDE047"
                  stroke="#0F172A"
                  strokeWidth={2 * scale}
                />
              </>
            )}

            {p1 && p2 && (
              <>
                {zonePolygon && (
                  <polygon
                    points={zonePolygon}
                    fill="#FACC15"
                    fillOpacity={0.18}
                    stroke="#FACC15"
                    strokeOpacity={0.45}
                    strokeWidth={1.5 * scale}
                    strokeDasharray={`${6 * scale} ${5 * scale}`}
                    pointerEvents="none"
                  />
                )}

                <line
                  x1={p1[0]}
                  y1={p1[1]}
                  x2={p2[0]}
                  y2={p2[1]}
                  stroke="transparent"
                  strokeWidth={24 * scale}
                  className="cursor-move"
                  onPointerDown={(e) => {
                    e.stopPropagation();
                    (e.currentTarget as Element).setPointerCapture(e.pointerId);
                    if (boundary) {
                      setDragMode({
                        type: "line",
                        originPointer: getNormalizedPointer(e),
                        originBoundary: boundary,
                      });
                    }
                  }}
                />

                <line
                  x1={p1[0]}
                  y1={p1[1]}
                  x2={p2[0]}
                  y2={p2[1]}
                  stroke="#FDE047"
                  strokeWidth={strokeW}
                  strokeDasharray={`${12 * scale} ${8 * scale}`}
                  strokeLinecap="round"
                  pointerEvents="none"
                />

                <line
                  x1={mid[0]}
                  y1={mid[1]}
                  x2={inTip[0]}
                  y2={inTip[1]}
                  stroke="#34D399"
                  strokeWidth={3.5 * scale}
                  markerEnd="url(#arrow-in)"
                  pointerEvents="none"
                />
                <line
                  x1={mid[0]}
                  y1={mid[1]}
                  x2={outTip[0]}
                  y2={outTip[1]}
                  stroke="#38BDF8"
                  strokeWidth={3.5 * scale}
                  markerEnd="url(#arrow-out)"
                  pointerEvents="none"
                />

                <g pointerEvents="none">
                  <rect
                    x={posLabelPt[0] - 42 * scale}
                    y={posLabelPt[1] - 13 * scale}
                    width={84 * scale}
                    height={26 * scale}
                    rx={6 * scale}
                    fill="#0F172A"
                    fillOpacity={0.88}
                    stroke={entrySide === "positive" ? "#34D399" : "#38BDF8"}
                    strokeWidth={1.6 * scale}
                  />
                  <text
                    x={posLabelPt[0]}
                    y={posLabelPt[1] + 5 * scale}
                    textAnchor="middle"
                    fill={entrySide === "positive" ? "#34D399" : "#38BDF8"}
                    fontSize={13 * scale}
                    fontWeight="700"
                  >
                    {entrySide === "positive" ? "+ IN" : "+ OUT"}
                  </text>

                  <rect
                    x={negLabelPt[0] - 42 * scale}
                    y={negLabelPt[1] - 13 * scale}
                    width={84 * scale}
                    height={26 * scale}
                    rx={6 * scale}
                    fill="#0F172A"
                    fillOpacity={0.88}
                    stroke={entrySide === "negative" ? "#34D399" : "#38BDF8"}
                    strokeWidth={1.6 * scale}
                  />
                  <text
                    x={negLabelPt[0]}
                    y={negLabelPt[1] + 5 * scale}
                    textAnchor="middle"
                    fill={entrySide === "negative" ? "#34D399" : "#38BDF8"}
                    fontSize={13 * scale}
                    fontWeight="700"
                  >
                    {entrySide === "negative" ? "- IN" : "- OUT"}
                  </text>
                </g>

                <circle
                  cx={p1[0]}
                  cy={p1[1]}
                  r={handleR}
                  fill="#FDE047"
                  stroke="#0F172A"
                  strokeWidth={2.5 * scale}
                  className="cursor-grab active:cursor-grabbing"
                  onPointerDown={(e) => {
                    e.stopPropagation();
                    (e.currentTarget as Element).setPointerCapture(e.pointerId);
                    setDragMode({ type: "start" });
                  }}
                />
                <circle
                  cx={p2[0]}
                  cy={p2[1]}
                  r={handleR}
                  fill="#FDE047"
                  stroke="#0F172A"
                  strokeWidth={2.5 * scale}
                  className="cursor-grab active:cursor-grabbing"
                  onPointerDown={(e) => {
                    e.stopPropagation();
                    (e.currentTarget as Element).setPointerCapture(e.pointerId);
                    setDragMode({ type: "end" });
                  }}
                />
              </>
            )}
          </svg>
        </div>
      </div>

      {/* Numeric coordinate controls */}
      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
        {[
          { label: "P1 X (0–1)", key: "start", axis: 0 },
          { label: "P1 Y (0–1)", key: "start", axis: 1 },
          { label: "P2 X (0–1)", key: "end", axis: 0 },
          { label: "P2 Y (0–1)", key: "end", axis: 1 },
        ].map((item) => {
          const val = boundary
            ? boundary[item.key as "start" | "end"][item.axis as 0 | 1]
            : 0;
          return (
            <label key={item.label} className="block space-y-1">
              <span className="text-[10px] font-semibold text-slate-500">{item.label}</span>
              <input
                type="number"
                step="0.01"
                min="0"
                max="1"
                value={boundary ? Number(val.toFixed(3)) : ""}
                placeholder="0.50"
                onChange={(e) => {
                  const parsed = parseFloat(e.target.value);
                  if (Number.isNaN(parsed)) return;
                  const clamped = Number(clamp01(parsed).toFixed(4));
                  const base: BoundaryPoints = boundary ?? {
                    start: [0.15, 0.5],
                    end: [0.85, 0.5],
                  };
                  const next: BoundaryPoints = {
                    start: [...base.start] as NormalizedPoint,
                    end: [...base.end] as NormalizedPoint,
                  };
                  next[item.key as "start" | "end"][item.axis as 0 | 1] = clamped;
                  setPendingStart(null);
                  onChangeBoundary(next);
                }}
                className="w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 font-mono text-xs font-medium text-slate-900 focus:border-cyan-500 focus:bg-white focus:outline-none"
              />
            </label>
          );
        })}
      </div>
    </div>
  );
}
