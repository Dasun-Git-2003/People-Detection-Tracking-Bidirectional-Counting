import type { BoundaryPoints, CrossingEvent, NormalizedPoint } from "../types";

export interface RenderedRect {
  left: number;
  top: number;
  width: number;
  height: number;
}

export interface PlaybackCounts {
  inCount: number;
  outCount: number;
  totalCount: number;
  visibleEvents: CrossingEvent[];
}

export function clamp01(value: number): number {
  if (!Number.isFinite(value)) return 0;
  return Math.max(0, Math.min(1, value));
}

export function isBoundaryValid(boundary: BoundaryPoints | null): boolean {
  if (!boundary) return false;
  const [x1, y1] = boundary.start;
  const [x2, y2] = boundary.end;
  if (![x1, y1, x2, y2].every(Number.isFinite)) return false;
  if ([x1, y1, x2, y2].some((v) => v < 0 || v > 1)) return false;
  return Math.hypot(x2 - x1, y2 - y1) > 0.01;
}

/**
 * Unit normal vector pointing toward the positive signed-distance side in pixel space.
 * Exact match with backend `geometry.line_normal_vector`: n = (-dy/L, dx/L).
 */
export function pixelLineNormal(
  p1: [number, number],
  p2: [number, number]
): [number, number] {
  const dx = p2[0] - p1[0];
  const dy = p2[1] - p1[1];
  const len = Math.hypot(dx, dy);
  if (len <= 1e-6) return [0, 1];
  return [-dy / len, dx / len];
}

/**
 * Compute the exact rendered sub-rectangle of an `object-contain` image inside its container.
 * Ensures click and drag coordinates align strictly with video pixels regardless of letterboxing.
 */
export function computeRenderedImageRect(
  containerWidth: number,
  containerHeight: number,
  naturalWidth: number,
  naturalHeight: number
): RenderedRect {
  if (
    containerWidth <= 0 ||
    containerHeight <= 0 ||
    naturalWidth <= 0 ||
    naturalHeight <= 0
  ) {
    return { left: 0, top: 0, width: containerWidth, height: containerHeight };
  }

  const containerAspect = containerWidth / containerHeight;
  const imageAspect = naturalWidth / naturalHeight;

  if (imageAspect > containerAspect) {
    const width = containerWidth;
    const height = containerWidth / imageAspect;
    return {
      left: 0,
      top: (containerHeight - height) / 2,
      width,
      height,
    };
  }

  const height = containerHeight;
  const width = containerHeight * imageAspect;
  return {
    left: (containerWidth - width) / 2,
    top: 0,
    width,
    height,
  };
}

export function clientPointToNormalized(
  clientX: number,
  clientY: number,
  imageRect: { left: number; top: number; width: number; height: number }
): NormalizedPoint {
  if (imageRect.width <= 0 || imageRect.height <= 0) {
    return [0.5, 0.5];
  }
  const nx = clamp01((clientX - imageRect.left) / imageRect.width);
  const ny = clamp01((clientY - imageRect.top) / imageRect.height);
  return [Number(nx.toFixed(4)), Number(ny.toFixed(4))];
}

/**
 * Compute timeline-synchronized IN / OUT / TOTAL counts for a given playback time.
 * Always recalculates from scratch so backward seeking decreases counts accurately.
 */
export function computeCountsAtTime(
  events: CrossingEvent[],
  currentTimeSeconds: number,
  epsilonSeconds = 0.005
): PlaybackCounts {
  const cutoff = Math.max(0, currentTimeSeconds) + epsilonSeconds;
  const visibleEvents = events.filter((ev) => ev.timestamp_seconds <= cutoff);
  let inCount = 0;
  let outCount = 0;
  for (const ev of visibleEvents) {
    if (ev.direction === "IN") inCount += 1;
    else if (ev.direction === "OUT") outCount += 1;
  }
  return {
    inCount,
    outCount,
    totalCount: inCount + outCount,
    visibleEvents,
  };
}

export function formatTimestamp(seconds: number): string {
  const safe = Math.max(0, Number.isFinite(seconds) ? seconds : 0);
  const mins = Math.floor(safe / 60);
  const secs = safe - mins * 60;
  const mm = String(mins).padStart(2, "0");
  const ss = secs.toFixed(2).padStart(5, "0");
  return `${mm}:${ss}`;
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}
