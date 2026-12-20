"""Custom bidirectional people-crossing counting engine.

This module is intentionally decoupled from YOLO, OpenCV, and FastAPI so it can
be tested deterministically with synthetic trajectories and reasoned about clearly.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.core.geometry import (
    EPSILON,
    Point,
    classify_side,
    euclidean_distance,
    segment_intersection,
    signed_perpendicular_distance,
    validate_boundary,
)

EntrySide = Literal["positive", "negative"]
CrossingDirection = Literal["IN", "OUT"]


@dataclass(frozen=True)
class TrackObservation:
    """Single-frame tracked person observation supplied to the counting engine."""

    track_id: int
    anchor: Point
    bbox: tuple[float, float, float, float] | None = None
    confidence: float | None = None


@dataclass(frozen=True)
class CrossingEvent:
    """Confirmed bidirectional crossing event emitted by the counting engine."""

    event_id: str
    track_id: int
    direction: CrossingDirection
    frame_index: int
    timestamp_seconds: float
    position: Point
    intersection_timestamp_seconds: float | None = None

    def to_dict(self) -> dict:
        """Serialize event into the public API dictionary shape."""
        payload = {
            "event_id": self.event_id,
            "track_id": self.track_id,
            "direction": self.direction,
            "frame_index": self.frame_index,
            "timestamp_seconds": round(self.timestamp_seconds, 4),
            "position": {
                "x": round(self.position[0], 2),
                "y": round(self.position[1], 2),
            },
        }
        if self.intersection_timestamp_seconds is not None:
            payload["intersection_timestamp_seconds"] = round(
                self.intersection_timestamp_seconds, 4
            )
        return payload


@dataclass
class TrackState:
    """Per-track state machine for hysteresis-aware crossing detection."""

    track_id: int
    last_stable_side: int | None
    last_position: Point | None
    last_stable_position: Point | None
    last_seen_frame: int
    last_seen_timestamp: float
    candidate_side: int | None = None
    candidate_frames: int = 0
    pending_intersection: bool = False
    pending_intersection_point: Point | None = None
    pending_intersection_timestamp: float | None = None
    last_crossing_frame: int | None = None


class BidirectionalCounter:
    """
    Stateful bidirectional line-crossing counter with hysteresis and finite-segment validation.

    Key design guarantees:
    - No permanent `counted_ids` set: the same person can enter and exit multiple times.
    - Hysteresis tolerance band prevents jitter near the line from emitting duplicate counts.
    - Consecutive observed trajectory segments are checked against the *finite* boundary `[p1, p2]`,
      so walking around an endpoint or crossing the infinite line extension is never counted.
    - Unrealistic single-step position jumps caused by tracking glitches reset continuity without
      emitting false crossings.
    - Brief detection gaps (<= `max_track_age_frames`) preserve state; long gaps expire safely.
    """

    def __init__(
        self,
        p1: Point,
        p2: Point,
        entry_side: EntrySide = "positive",
        tolerance_pixels: float = 15.0,
        min_stable_frames: int = 1,
        max_track_age_frames: int = 45,
        max_jump_distance: float = 250.0,
        smoothing_alpha: float | None = None,
    ) -> None:
        validate_boundary(p1, p2)
        if entry_side not in ("positive", "negative"):
            raise ValueError("entry_side must be either 'positive' or 'negative'.")
        if tolerance_pixels < 0:
            raise ValueError("tolerance_pixels must be non-negative.")
        if min_stable_frames < 1:
            raise ValueError("min_stable_frames must be at least 1.")
        if max_track_age_frames < 1:
            raise ValueError("max_track_age_frames must be at least 1.")
        if max_jump_distance <= 0:
            raise ValueError("max_jump_distance must be positive.")
        if smoothing_alpha is not None and not (0.0 < smoothing_alpha <= 1.0):
            raise ValueError("smoothing_alpha must be in (0.0, 1.0].")

        self.p1: Point = p1
        self.p2: Point = p2
        self.entry_side: EntrySide = entry_side
        self.tolerance_pixels: float = float(tolerance_pixels)
        self.min_stable_frames: int = min_stable_frames
        self.max_track_age_frames: int = max_track_age_frames
        self.max_jump_distance: float = float(max_jump_distance)
        self.smoothing_alpha: float | None = smoothing_alpha

        self._tracks: dict[int, TrackState] = {}
        self._events: list[CrossingEvent] = []
        self._event_seq: int = 0

    @property
    def tracks(self) -> dict[int, TrackState]:
        """Read-only view of currently active track states."""
        return self._tracks

    @property
    def events(self) -> list[CrossingEvent]:
        """Chronological list of all confirmed crossing events."""
        return list(self._events)

    @property
    def in_count(self) -> int:
        """Total confirmed IN crossings derived directly from emitted events."""
        return sum(1 for event in self._events if event.direction == "IN")

    @property
    def out_count(self) -> int:
        """Total confirmed OUT crossings derived directly from emitted events."""
        return sum(1 for event in self._events if event.direction == "OUT")

    @property
    def total_crossings(self) -> int:
        """Total confirmed crossings in both directions."""
        return len(self._events)

    def reset(self) -> None:
        """Clear all track states and emitted crossing events for a fresh video."""
        self._tracks.clear()
        self._events.clear()
        self._event_seq = 0

    def _map_direction(self, from_side: int, to_side: int) -> CrossingDirection:
        """Map a stable-side transition (-1 -> +1 or +1 -> -1) to IN or OUT."""
        if from_side == -1 and to_side == 1:
            return "IN" if self.entry_side == "positive" else "OUT"
        if from_side == 1 and to_side == -1:
            return "OUT" if self.entry_side == "positive" else "IN"
        raise ValueError(f"Invalid side transition: {from_side} -> {to_side}")

    def _purge_expired_tracks(self, current_frame: int) -> None:
        """Remove tracks whose last observation exceeded `max_track_age_frames`."""
        expired_ids = [
            tid
            for tid, state in self._tracks.items()
            if (current_frame - state.last_seen_frame) > self.max_track_age_frames
        ]
        for tid in expired_ids:
            del self._tracks[tid]

    def _clear_pending(self, state: TrackState) -> None:
        state.pending_intersection = False
        state.pending_intersection_point = None
        state.pending_intersection_timestamp = None

    def _clear_candidate(self, state: TrackState) -> None:
        state.candidate_side = None
        state.candidate_frames = 0

    def update(
        self,
        frame_index: int,
        timestamp_seconds: float,
        observations: list[TrackObservation],
    ) -> list[CrossingEvent]:
        """
        Advance the counting state machine by one video frame.

        Returns any newly confirmed `CrossingEvent` objects emitted on this frame.
        """
        # Purge stale tracks first so an expired track reappearing later starts fresh.
        self._purge_expired_tracks(frame_index)

        new_events: list[CrossingEvent] = []

        for obs in observations:
            pos = obs.anchor
            distance = signed_perpendicular_distance(pos, self.p1, self.p2)
            current_side = classify_side(distance, self.tolerance_pixels)

            state = self._tracks.get(obs.track_id)

            # 1. Brand-new track initialization (never emits a crossing on first sight)
            if state is None:
                if current_side != 0 and self.min_stable_frames == 1:
                    initial_stable_side: int | None = current_side
                    initial_stable_pos: Point | None = pos
                    cand_side: int | None = None
                    cand_frames = 0
                elif current_side != 0:
                    initial_stable_side = None
                    initial_stable_pos = None
                    cand_side = current_side
                    cand_frames = 1
                else:
                    # First detected inside the tolerance zone: no confirmed starting side yet
                    initial_stable_side = None
                    initial_stable_pos = None
                    cand_side = None
                    cand_frames = 0

                self._tracks[obs.track_id] = TrackState(
                    track_id=obs.track_id,
                    last_stable_side=initial_stable_side,
                    last_position=pos,
                    last_stable_position=initial_stable_pos,
                    last_seen_frame=frame_index,
                    last_seen_timestamp=timestamp_seconds,
                    candidate_side=cand_side,
                    candidate_frames=cand_frames,
                )
                continue

            prev_pos = state.last_position
            prev_ts = state.last_seen_timestamp
            frame_gap = max(1, frame_index - state.last_seen_frame)

            # 2. Guard against unrealistic tracking jumps / ID teleportation
            if prev_pos is not None:
                step_distance = euclidean_distance(prev_pos, pos)
                # Scale allowed displacement gently across brief detection gaps, capped at 2.5x
                gap_multiplier = min(2.5, 1.0 + 0.25 * (frame_gap - 1))
                max_allowed = self.max_jump_distance * gap_multiplier
                if step_distance > max_allowed:
                    self._clear_pending(state)
                    self._clear_candidate(state)
                    state.last_position = pos
                    state.last_seen_frame = frame_index
                    state.last_seen_timestamp = timestamp_seconds
                    if current_side != 0 and self.min_stable_frames == 1:
                        state.last_stable_side = current_side
                        state.last_stable_position = pos
                    else:
                        state.last_stable_side = None
                        state.last_stable_position = None
                    continue

                # Optional exponential moving average smoothing to dampen bbox jitter
                if self.smoothing_alpha is not None and self.smoothing_alpha < 1.0:
                    a = self.smoothing_alpha
                    pos = (
                        a * pos[0] + (1.0 - a) * prev_pos[0],
                        a * pos[1] + (1.0 - a) * prev_pos[1],
                    )
                    distance = signed_perpendicular_distance(pos, self.p1, self.p2)
                    current_side = classify_side(distance, self.tolerance_pixels)

            # 3. Track has not yet established its initial stable starting side
            if state.last_stable_side is None:
                state.last_position = pos
                state.last_seen_frame = frame_index
                state.last_seen_timestamp = timestamp_seconds
                if current_side == 0:
                    self._clear_candidate(state)
                else:
                    if state.candidate_side == current_side:
                        state.candidate_frames += 1
                    else:
                        state.candidate_side = current_side
                        state.candidate_frames = 1
                    if state.candidate_frames >= self.min_stable_frames:
                        state.last_stable_side = current_side
                        state.last_stable_position = pos
                        self._clear_candidate(state)
                continue

            # 4. Evaluate consecutive movement segment against the finite counting boundary
            if prev_pos is not None:
                intersects, inter_pt, t_param = segment_intersection(
                    prev_pos, pos, self.p1, self.p2
                )
                if intersects and inter_pt is not None and t_param is not None:
                    opposite_side = -state.last_stable_side
                    # Crossing toward opposite geometric side sets pending_intersection;
                    # crossing back toward original geometric side cancels it.
                    if distance * opposite_side > EPSILON:
                        state.pending_intersection = True
                        state.pending_intersection_point = inter_pt
                        state.pending_intersection_timestamp = prev_ts + t_param * (
                            timestamp_seconds - prev_ts
                        )
                    elif distance * state.last_stable_side > EPSILON:
                        self._clear_pending(state)

            state.last_position = pos
            state.last_seen_frame = frame_index
            state.last_seen_timestamp = timestamp_seconds

            # 5. State transitions based on current hysteresis zone
            if current_side == 0:
                # Inside tolerance zone: retain last_stable_side and pending_intersection
                self._clear_candidate(state)
                continue

            if current_side == state.last_stable_side:
                # Returned to (or stayed on) original stable side: cancel any pending crossing
                self._clear_pending(state)
                self._clear_candidate(state)
                state.last_stable_position = pos
                continue

            # Reached the opposite stable side (`current_side == -state.last_stable_side`)
            if state.candidate_side == current_side:
                state.candidate_frames += 1
            else:
                state.candidate_side = current_side
                state.candidate_frames = 1

            if state.candidate_frames < self.min_stable_frames:
                continue

            if state.pending_intersection:
                direction = self._map_direction(state.last_stable_side, current_side)
                self._event_seq += 1
                event = CrossingEvent(
                    event_id=f"event_{self._event_seq:03d}",
                    track_id=obs.track_id,
                    direction=direction,
                    frame_index=frame_index,
                    timestamp_seconds=timestamp_seconds,
                    position=pos,
                    intersection_timestamp_seconds=state.pending_intersection_timestamp,
                )
                self._events.append(event)
                new_events.append(event)
                state.last_crossing_frame = frame_index

            # Always update stable side once confirmed on opposite side (including walk-arounds)
            state.last_stable_side = current_side
            state.last_stable_position = pos
            self._clear_pending(state)
            self._clear_candidate(state)

        return new_events
