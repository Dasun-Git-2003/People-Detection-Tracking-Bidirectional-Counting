"""Unit tests for 2D boundary geometry, signed distance, and finite segment intersection."""

import math
import pytest

from app.core.geometry import (
    classify_side,
    line_normal_vector,
    normalized_to_pixel,
    scale_tolerance,
    segment_intersection,
    segments_intersect,
    signed_perpendicular_distance,
    validate_boundary,
    validate_normalized_point,
)


def test_validate_boundary_rejects_zero_length() -> None:
    with pytest.raises(ValueError, match="identical"):
        validate_boundary((100.0, 200.0), (100.0, 200.0))


def test_validate_boundary_rejects_non_finite() -> None:
    with pytest.raises(ValueError, match="finite"):
        validate_boundary((float("nan"), 0.0), (100.0, 100.0))
    with pytest.raises(ValueError, match="finite"):
        validate_boundary((0.0, 0.0), (float("inf"), 100.0))


def test_validate_normalized_point_bounds() -> None:
    validate_normalized_point((0.0, 0.0))
    validate_normalized_point((1.0, 1.0))
    validate_normalized_point((0.25, 0.75))

    with pytest.raises(ValueError):
        validate_normalized_point((-0.01, 0.5))
    with pytest.raises(ValueError):
        validate_normalized_point((0.5, 1.05))


def test_normalized_to_pixel_conversion() -> None:
    assert normalized_to_pixel((0.5, 0.25), 1280, 720) == (640.0, 180.0)


def test_signed_perpendicular_distance_horizontal() -> None:
    p1, p2 = (100.0, 360.0), (1180.0, 360.0)
    assert signed_perpendicular_distance((500.0, 390.0), p1, p2) == pytest.approx(30.0)
    assert signed_perpendicular_distance((500.0, 330.0), p1, p2) == pytest.approx(-30.0)
    assert signed_perpendicular_distance((500.0, 360.0), p1, p2) == pytest.approx(0.0)


def test_signed_perpendicular_distance_vertical() -> None:
    p1, p2 = (640.0, 100.0), (640.0, 620.0)
    assert signed_perpendicular_distance((600.0, 300.0), p1, p2) == pytest.approx(40.0)
    assert signed_perpendicular_distance((680.0, 300.0), p1, p2) == pytest.approx(-40.0)


def test_signed_perpendicular_distance_diagonal() -> None:
    p1, p2 = (0.0, 0.0), (100.0, 100.0)
    d = signed_perpendicular_distance((0.0, 100.0), p1, p2)
    assert d == pytest.approx(100.0 / math.sqrt(2))


def test_line_normal_vector_matches_positive_side() -> None:
    p1, p2 = (100.0, 200.0), (500.0, 400.0)
    nx, ny = line_normal_vector(p1, p2)
    assert math.hypot(nx, ny) == pytest.approx(1.0)
    mid = (300.0, 300.0)
    stepped = (mid[0] + nx * 25.0, mid[1] + ny * 25.0)
    assert signed_perpendicular_distance(stepped, p1, p2) == pytest.approx(25.0)


def test_classify_side_with_hysteresis() -> None:
    assert classify_side(16.0, 15.0) == 1
    assert classify_side(-16.0, 15.0) == -1
    assert classify_side(15.0, 15.0) == 0
    assert classify_side(-15.0, 15.0) == 0
    assert classify_side(0.0, 15.0) == 0


def test_scale_tolerance() -> None:
    assert scale_tolerance(15.0, 1280, 720) == pytest.approx(15.0)
    assert scale_tolerance(15.0, 1920, 1080) == pytest.approx(22.5)
    assert scale_tolerance(15.0, 640, 360) == pytest.approx(7.5)


def test_finite_segment_intersection_cases() -> None:
    b1, b2 = (200.0, 300.0), (600.0, 300.0)

    # Clear crossing through middle
    hit, pt, t = segment_intersection((400.0, 250.0), (400.0, 350.0), b1, b2)
    assert hit is True
    assert pt == pytest.approx((400.0, 300.0))
    assert t == pytest.approx(0.5)

    # Crossing infinite extension outside finite endpoints
    assert segments_intersect((150.0, 250.0), (150.0, 350.0), b1, b2) is False
    assert segments_intersect((650.0, 250.0), (650.0, 350.0), b1, b2) is False

    # Parallel non-intersecting
    assert segments_intersect((200.0, 290.0), (600.0, 290.0), b1, b2) is False

    # Endpoint touching
    assert segments_intersect((200.0, 250.0), (200.0, 350.0), b1, b2) is True
