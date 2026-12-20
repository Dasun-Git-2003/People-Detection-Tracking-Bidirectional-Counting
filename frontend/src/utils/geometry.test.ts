import { describe, expect, it } from "vitest";
import type { CrossingEvent } from "../types";
import {
  clientPointToNormalized,
  computeCountsAtTime,
  computeRenderedImageRect,
  formatTimestamp,
  isBoundaryValid,
  pixelLineNormal,
} from "./geometry";

const SAMPLE_EVENTS: CrossingEvent[] = [
  {
    event_id: "event_001",
    track_id: 1,
    direction: "IN",
    frame_index: 45,
    timestamp_seconds: 1.5,
    position: { x: 640, y: 380 },
  },
  {
    event_id: "event_002",
    track_id: 2,
    direction: "OUT",
    frame_index: 90,
    timestamp_seconds: 3.0,
    position: { x: 520, y: 340 },
  },
  {
    event_id: "event_003",
    track_id: 1,
    direction: "IN",
    frame_index: 150,
    timestamp_seconds: 5.0,
    position: { x: 610, y: 385 },
  },
];

describe("Timeline count synchronization & backward seeking", () => {
  it("starts at zero before first event", () => {
    const counts = computeCountsAtTime(SAMPLE_EVENTS, 0.5);
    expect(counts.inCount).toBe(0);
    expect(counts.outCount).toBe(0);
    expect(counts.totalCount).toBe(0);
  });

  it("advances counts accurately as video plays forward", () => {
    const at2s = computeCountsAtTime(SAMPLE_EVENTS, 2.0);
    expect(at2s.inCount).toBe(1);
    expect(at2s.outCount).toBe(0);

    const at4s = computeCountsAtTime(SAMPLE_EVENTS, 4.0);
    expect(at4s.inCount).toBe(1);
    expect(at4s.outCount).toBe(1);

    const atEnd = computeCountsAtTime(SAMPLE_EVENTS, 6.0);
    expect(atEnd.inCount).toBe(2);
    expect(atEnd.outCount).toBe(1);
    expect(atEnd.totalCount).toBe(3);
  });

  it("recalculates and decreases counts when seeking backward", () => {
    const atEnd = computeCountsAtTime(SAMPLE_EVENTS, 6.0);
    expect(atEnd.totalCount).toBe(3);

    // Seek backward to 2.0s -> only event_001 should remain active
    const seekedBack = computeCountsAtTime(SAMPLE_EVENTS, 2.0);
    expect(seekedBack.inCount).toBe(1);
    expect(seekedBack.outCount).toBe(0);
    expect(seekedBack.totalCount).toBe(1);

    // Seek back to 0.0s -> all counts reset to 0
    const restarted = computeCountsAtTime(SAMPLE_EVENTS, 0.0);
    expect(restarted.inCount).toBe(0);
    expect(restarted.outCount).toBe(0);
    expect(restarted.totalCount).toBe(0);
  });
});

describe("Boundary validation & image coordinate scaling", () => {
  it("rejects null, zero-length, and out-of-range boundaries", () => {
    expect(isBoundaryValid(null)).toBe(false);
    expect(isBoundaryValid({ start: [0.5, 0.5], end: [0.5, 0.5] })).toBe(false);
    expect(isBoundaryValid({ start: [-0.1, 0.5], end: [0.9, 0.5] })).toBe(false);
    expect(isBoundaryValid({ start: [0.1, 0.5], end: [0.9, 0.5] })).toBe(true);
  });

  it("computes normal vector matching backend signed-distance formula", () => {
    // Horizontal line left-to-right -> positive side is downward (+y)
    const [nx, ny] = pixelLineNormal([100, 360], [900, 360]);
    expect(nx).toBeCloseTo(0, 6);
    expect(ny).toBeCloseTo(1, 6);
  });

  it("maps pointer coordinates accurately relative to rendered image box", () => {
    // Portrait video (720x1280) inside wide container (1000x500) -> letterboxed horizontally
    const rect = computeRenderedImageRect(1000, 500, 720, 1280);
    expect(rect.height).toBeCloseTo(500);
    expect(rect.width).toBeCloseTo(281.25);
    expect(rect.left).toBeCloseTo((1000 - 281.25) / 2);

    const centerNorm = clientPointToNormalized(500, 250, rect);
    expect(centerNorm[0]).toBeCloseTo(0.5, 3);
    expect(centerNorm[1]).toBeCloseTo(0.5, 3);
  });

  it("formats timestamps cleanly", () => {
    expect(formatTimestamp(4.1667)).toBe("00:04.17");
    expect(formatTimestamp(65.5)).toBe("01:05.50");
  });
});
