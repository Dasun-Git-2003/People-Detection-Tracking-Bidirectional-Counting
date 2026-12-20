"""Deterministic synthetic-trajectory unit tests for BidirectionalCounter."""

from __future__ import annotations

import pytest

from app.core.counter import BidirectionalCounter, TrackObservation
from app.core.geometry import Point


def run_trajectory(
    counter: BidirectionalCounter,
    track_id: int,
    points: list[Point],
    start_frame: int = 0,
    fps: float = 30.0,
) -> None:
    """Feed a single-track sequence of anchor points into `counter`."""
    for offset, pt in enumerate(points):
        frame = start_frame + offset
        counter.update(frame, frame / fps, [TrackObservation(track_id=track_id, anchor=pt)])


def make_horizontal_counter(**kwargs) -> BidirectionalCounter:
    defaults = dict(
        p1=(200.0, 360.0),
        p2=(1000.0, 360.0),
        entry_side="positive",
        tolerance_pixels=15.0,
        max_track_age_frames=45,
        max_jump_distance=250.0,
    )
    defaults.update(kwargs)
    return BidirectionalCounter(**defaults)


def test_single_completed_entry() -> None:
    counter = make_horizontal_counter()
    # y=300 (negative side) -> tolerance zone -> y=420 (positive side) => IN
    run_trajectory(counter, 1, [(500, 300), (500, 330), (500, 355), (500, 370), (500, 400)])
    assert counter.in_count == 1
    assert counter.out_count == 0
    assert counter.total_crossings == 1
    assert counter.events[0].direction == "IN"
    assert counter.events[0].track_id == 1


def test_single_completed_exit() -> None:
    counter = make_horizontal_counter()
    # positive side -> negative side => OUT
    run_trajectory(counter, 1, [(500, 420), (500, 390), (500, 365), (500, 350), (500, 310)])
    assert counter.in_count == 0
    assert counter.out_count == 1
    assert counter.events[0].direction == "OUT"


def test_same_person_enters_and_exits() -> None:
    counter = make_horizontal_counter()
    pts = [
        (500, 300), (500, 350), (500, 370), (500, 410),  # IN
        (500, 400), (500, 365), (500, 350), (500, 300),  # OUT
    ]
    run_trajectory(counter, 7, pts)
    assert counter.in_count == 1
    assert counter.out_count == 1
    assert [e.direction for e in counter.events] == ["IN", "OUT"]


def test_person_enters_twice_and_exits_once() -> None:
    counter = make_horizontal_counter()
    pts = [
        (500, 300), (500, 360), (500, 410),  # IN #1
        (500, 390), (500, 355), (500, 310),  # OUT #1
        (500, 330), (500, 370), (500, 420),  # IN #2
    ]
    run_trajectory(counter, 3, pts)
    assert counter.in_count == 2
    assert counter.out_count == 1
    assert [e.direction for e in counter.events] == ["IN", "OUT", "IN"]


def test_person_approaches_and_turns_back() -> None:
    counter = make_horizontal_counter()
    # Enters tolerance zone, even touches/slightly crosses line, then returns to negative side
    pts = [(500, 300), (500, 340), (500, 358), (500, 365), (500, 355), (500, 330), (500, 290)]
    run_trajectory(counter, 1, pts)
    assert counter.in_count == 0
    assert counter.out_count == 0


def test_person_remains_near_boundary_jitter() -> None:
    counter = make_horizontal_counter()
    pts = [
        (500, 310),  # stable negative
        (500, 355), (500, 365), (500, 356), (500, 364),
        (500, 358), (500, 362), (500, 359), (500, 361),
    ]
    run_trajectory(counter, 1, pts)
    assert counter.in_count == 0
    assert counter.out_count == 0


def test_person_first_appears_in_tolerance_zone() -> None:
    counter = make_horizontal_counter()
    # Starts inside tolerance zone and leaves to positive side -> establishes starting side only
    pts = [(500, 358), (500, 362), (500, 370), (500, 400)]
    run_trajectory(counter, 1, pts)
    assert counter.in_count == 0
    assert counter.out_count == 0

    # Once established on positive side, crossing to negative side counts as OUT
    run_trajectory(counter, 1, [(500, 370), (500, 355), (500, 310)], start_frame=4)
    assert counter.in_count == 0
    assert counter.out_count == 1


def test_fast_valid_crossing_between_consecutive_frames() -> None:
    counter = make_horizontal_counter()
    # Jumps directly from negative stable side to positive stable side in 1 frame (100px < 250px)
    run_trajectory(counter, 1, [(500, 310), (500, 410)])
    assert counter.in_count == 1
    assert counter.out_count == 0


def test_two_people_entering_simultaneously() -> None:
    counter = make_horizontal_counter()
    frames = [
        [TrackObservation(1, (350, 310)), TrackObservation(2, (750, 310))],
        [TrackObservation(1, (350, 360)), TrackObservation(2, (750, 365))],
        [TrackObservation(1, (350, 410)), TrackObservation(2, (750, 415))],
    ]
    for idx, obs in enumerate(frames):
        counter.update(idx, idx / 30.0, obs)
    assert counter.in_count == 2
    assert counter.out_count == 0
    assert {e.track_id for e in counter.events} == {1, 2}


def test_two_people_moving_in_opposite_directions() -> None:
    counter = make_horizontal_counter()
    frames = [
        [TrackObservation(1, (400, 300)), TrackObservation(2, (600, 420))],
        [TrackObservation(1, (400, 365)), TrackObservation(2, (600, 355))],
        [TrackObservation(1, (400, 420)), TrackObservation(2, (600, 300))],
    ]
    for idx, obs in enumerate(frames):
        counter.update(idx, idx / 30.0, obs)
    assert counter.in_count == 1
    assert counter.out_count == 1
    by_id = {e.track_id: e.direction for e in counter.events}
    assert by_id == {1: "IN", 2: "OUT"}


def test_person_crosses_outside_line_endpoints() -> None:
    counter = make_horizontal_counter()  # x in [200, 1000]
    # Crosses y=360 at x=100 (left of P1) and x=1100 (right of P2)
    run_trajectory(counter, 1, [(100, 300), (100, 360), (100, 420)])
    run_trajectory(counter, 2, [(1100, 420), (1100, 360), (1100, 300)])
    assert counter.in_count == 0
    assert counter.out_count == 0


def test_person_walks_around_boundary_endpoint() -> None:
    counter = make_horizontal_counter()  # P1=(200,360), P2=(1000,360)
    # Starts above middle, walks left around x=150, goes below, returns under middle
    pts = [
        (500, 300),
        (350, 300),
        (150, 320),
        (150, 400),
        (350, 420),
        (500, 420),
    ]
    run_trajectory(counter, 1, pts)
    assert counter.in_count == 0
    assert counter.out_count == 0
    # Stable side should now be updated to +1 without emitting an event
    assert counter.tracks[1].last_stable_side == 1


def test_person_jitters_then_walks_around_endpoint_not_counted() -> None:
    counter = make_horizontal_counter()
    # Touches opposite side of line inside tolerance zone, returns across line inside tolerance zone,
    # then walks around P1=(200, 360)
    pts = [
        (300, 300),
        (300, 364),  # crosses line slightly into tolerance zone
        (300, 355),  # crosses back to original geometric side inside tolerance zone
        (180, 355),
        (150, 360),
        (150, 410),  # reaches +1 without crossing finite segment
    ]
    run_trajectory(counter, 1, pts)
    assert counter.in_count == 0
    assert counter.out_count == 0


def test_crossing_landing_exact_on_boundary_line() -> None:
    counter = make_horizontal_counter()
    pts = [(500, 300), (500, 360), (500, 420)]
    run_trajectory(counter, 1, pts)
    assert counter.in_count == 1
    assert counter.out_count == 0


def test_reversed_entry_direction() -> None:
    counter = make_horizontal_counter(entry_side="negative")
    # -1 -> +1 should now be OUT
    run_trajectory(counter, 1, [(500, 300), (500, 360), (500, 420)])
    # +1 -> -1 should now be IN
    run_trajectory(counter, 2, [(600, 420), (600, 360), (600, 300)])
    assert counter.in_count == 1
    assert counter.out_count == 1
    by_id = {e.track_id: e.direction for e in counter.events}
    assert by_id == {1: "OUT", 2: "IN"}


def test_vertical_counting_boundary() -> None:
    # P1=(640, 100), P2=(640, 620): left side (x<640) is positive (+1), right side (x>640) is negative (-1)
    counter = BidirectionalCounter(
        p1=(640.0, 100.0),
        p2=(640.0, 620.0),
        entry_side="positive",
        tolerance_pixels=15.0,
    )
    # Moving right-to-left (-1 -> +1) => IN
    run_trajectory(counter, 1, [(700, 350), (650, 350), (630, 350), (580, 350)])
    # Moving left-to-right (+1 -> -1) => OUT
    run_trajectory(counter, 2, [(580, 400), (635, 400), (655, 400), (700, 400)])
    assert counter.in_count == 1
    assert counter.out_count == 1


def test_diagonal_counting_boundary() -> None:
    counter = BidirectionalCounter(
        p1=(200.0, 200.0),
        p2=(800.0, 600.0),
        entry_side="positive",
        tolerance_pixels=15.0,
    )
    # Crosses diagonal line near midpoint (500, 400) from upper-right (negative) to lower-left (positive)
    run_trajectory(counter, 1, [(560, 320), (510, 390), (490, 415), (440, 480)])
    assert counter.in_count == 1
    assert counter.out_count == 0


def test_unrealistic_tracking_jump_rejected() -> None:
    counter = make_horizontal_counter(max_jump_distance=200.0)
    # Single-frame teleport of 400px across boundary
    run_trajectory(counter, 1, [(500, 160), (500, 560)])
    assert counter.in_count == 0
    assert counter.out_count == 0


def test_min_stable_frames_confirmation() -> None:
    counter = make_horizontal_counter(min_stable_frames=2)
    # Needs 2 stable frames to initialize on -1, then crosses and needs 2 stable frames on +1
    run_trajectory(
        counter,
        1,
        [(500, 300), (500, 305), (500, 365), (500, 410)],  # only 1 frame on +1 so far
    )
    assert counter.in_count == 0
    # Second stable frame on +1 confirms crossing
    counter.update(4, 4 / 30.0, [TrackObservation(1, (500, 420))])
    assert counter.in_count == 1
    assert counter.events[0].frame_index == 4


def test_fresh_video_reset() -> None:
    counter = make_horizontal_counter()
    run_trajectory(counter, 1, [(500, 300), (500, 360), (500, 420)])
    assert counter.in_count == 1

    counter.reset()
    assert counter.in_count == 0
    assert counter.out_count == 0
    assert counter.total_crossings == 0
    assert counter.events == []
    assert counter.tracks == {}


def test_invalid_counter_configuration_raises() -> None:
    with pytest.raises(ValueError):
        BidirectionalCounter(p1=(100, 100), p2=(100, 100))
    with pytest.raises(ValueError):
        BidirectionalCounter(p1=(100, 100), p2=(200, 100), tolerance_pixels=-5)
    with pytest.raises(ValueError):
        BidirectionalCounter(p1=(100, 100), p2=(200, 100), smoothing_alpha=0.0)


def test_ema_trajectory_smoothing_preserves_valid_crossing_and_blocks_jitter() -> None:
    counter = make_horizontal_counter(smoothing_alpha=0.65)
    # Jitter near boundary should stay blocked
    run_trajectory(
        counter,
        1,
        [(500, 310), (500, 355), (500, 365), (500, 354), (500, 363), (500, 355)],
    )
    assert counter.in_count == 0
    assert counter.out_count == 0

    # Valid smoothed crossing completes accurately
    run_trajectory(
        counter,
        2,
        [(500, 300), (500, 335), (500, 365), (500, 395), (500, 425)],
        start_frame=10,
    )
    assert counter.in_count == 1
    assert counter.out_count == 0
