"""Tests for tracking state lifecycle: brief detection loss, expiration, and reappearance."""

from app.core.counter import BidirectionalCounter, TrackObservation


def test_temporary_detection_loss_retains_state_and_counts_crossing() -> None:
    counter = BidirectionalCounter(
        p1=(200.0, 360.0),
        p2=(1000.0, 360.0),
        entry_side="positive",
        tolerance_pixels=15.0,
        max_track_age_frames=30,
        max_jump_distance=200.0,
    )
    # Person detected on negative side at frames 0..2
    counter.update(0, 0.0, [TrackObservation(10, (500, 310))])
    counter.update(1, 1 / 30.0, [TrackObservation(10, (500, 325))])
    counter.update(2, 2 / 30.0, [TrackObservation(10, (500, 340))])

    # Occluded / missed for 10 frames (< max_track_age_frames=30)
    for f in range(3, 13):
        counter.update(f, f / 30.0, [])

    # Reappears with same track ID on positive side at frame 13
    events = counter.update(13, 13 / 30.0, [TrackObservation(10, (500, 405))])
    assert len(events) == 1
    assert events[0].direction == "IN"
    assert counter.in_count == 1
    assert counter.out_count == 0


def test_expired_track_reappears_without_confirmed_history() -> None:
    counter = BidirectionalCounter(
        p1=(200.0, 360.0),
        p2=(1000.0, 360.0),
        entry_side="positive",
        tolerance_pixels=15.0,
        max_track_age_frames=20,
    )
    # Person seen on negative side at frame 0
    counter.update(0, 0.0, [TrackObservation(5, (500, 300))])

    # Absent for 30 frames (> max_track_age_frames=20)
    for f in range(1, 31):
        counter.update(f, f / 30.0, [])

    assert 5 not in counter.tracks

    # Track ID 5 reappears on positive side -> treated as brand new track, must NOT count
    events = counter.update(31, 31 / 30.0, [TrackObservation(5, (500, 420))])
    assert events == []
    assert counter.in_count == 0
    assert counter.out_count == 0
    assert counter.tracks[5].last_stable_side == 1


def test_expired_track_purged_even_without_intermediate_empty_updates() -> None:
    counter = BidirectionalCounter(
        p1=(200.0, 360.0),
        p2=(1000.0, 360.0),
        entry_side="positive",
        max_track_age_frames=15,
    )
    counter.update(0, 0.0, [TrackObservation(9, (500, 300))])
    # Jump straight to frame 50 (gap = 50 > 15)
    events = counter.update(50, 50 / 30.0, [TrackObservation(9, (500, 420))])
    assert events == []
    assert counter.in_count == 0
    assert counter.out_count == 0


def test_id_switch_on_stable_side_before_crossing_still_counts() -> None:
    """If ByteTrack reassigns an ID while the person is still on the starting stable side,
    the new ID initializes cleanly and counts the subsequent crossing accurately."""
    counter = BidirectionalCounter(
        p1=(200.0, 360.0),
        p2=(1000.0, 360.0),
        entry_side="positive",
        tolerance_pixels=15.0,
    )
    counter.update(0, 0.0, [TrackObservation(1, (500, 290))])
    counter.update(1, 1 / 30.0, [TrackObservation(1, (500, 310))])
    # ID switches 1 -> 12 while still safely on negative stable side (y=325 < 345)
    counter.update(2, 2 / 30.0, [TrackObservation(12, (500, 325))])
    counter.update(3, 3 / 30.0, [TrackObservation(12, (500, 365))])
    events = counter.update(4, 4 / 30.0, [TrackObservation(12, (500, 410))])
    assert len(events) == 1
    assert events[0].track_id == 12
    assert events[0].direction == "IN"


def test_id_switch_inside_tolerance_zone_does_not_fabricate_crossing() -> None:
    """If an ID switch occurs strictly inside the tolerance zone, the new ID has no confirmed
    starting side and initializes on exit without emitting an unverified crossing."""
    counter = BidirectionalCounter(
        p1=(200.0, 360.0),
        p2=(1000.0, 360.0),
        entry_side="positive",
        tolerance_pixels=15.0,
    )
    counter.update(0, 0.0, [TrackObservation(1, (500, 300))])
    counter.update(1, 1 / 30.0, [TrackObservation(1, (500, 355))])
    # ID switches 1 -> 99 inside tolerance zone (y=362 within [345, 375])
    counter.update(2, 2 / 30.0, [TrackObservation(99, (500, 362))])
    events = counter.update(3, 3 / 30.0, [TrackObservation(99, (500, 410))])
    assert events == []
    assert counter.in_count == 0
    assert counter.tracks[99].last_stable_side == 1


def test_id_swap_teleport_across_boundary_rejected_by_jump_guard() -> None:
    """If a tracker ID abruptly swaps onto a distant person across the boundary in 1 frame,
    the jump-distance guard suppresses the spurious crossing."""
    counter = BidirectionalCounter(
        p1=(200.0, 360.0),
        p2=(1000.0, 360.0),
        entry_side="positive",
        tolerance_pixels=15.0,
        max_jump_distance=200.0,
    )
    counter.update(0, 0.0, [TrackObservation(4, (500, 200))])
    events = counter.update(1, 1 / 30.0, [TrackObservation(4, (500, 520))])
    assert events == []
    assert counter.in_count == 0
    assert counter.out_count == 0
