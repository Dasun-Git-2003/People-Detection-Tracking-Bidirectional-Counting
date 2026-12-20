"""2D geometric primitives for boundary validation, signed distance, and finite-segment intersection."""

from __future__ import annotations

import math

Point = tuple[float, float]

EPSILON = 1e-9


def euclidean_distance(p1: Point, p2: Point) -> float:
    """Return Euclidean distance between two 2D points."""
    return math.hypot(p2[0] - p1[0], p2[1] - p1[1])


def validate_boundary(p1: Point, p2: Point) -> float:
    """Validate that boundary endpoints are finite and non-identical; return segment length."""
    for coord in (p1[0], p1[1], p2[0], p2[1]):
        if not math.isfinite(coord):
            raise ValueError("Invalid counting boundary: coordinates must be finite numbers.")
    length = euclidean_distance(p1, p2)
    if length <= 1e-6:
        raise ValueError("Invalid counting boundary: start and end points must not be identical.")
    return length


def validate_normalized_point(point: Point) -> None:
    """Validate that a normalized coordinate lies within [0.0, 1.0]."""
    x, y = point
    if not (math.isfinite(x) and math.isfinite(y)):
        raise ValueError("Boundary coordinates must be finite numbers.")
    if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
        raise ValueError("Normalized boundary coordinates must be between 0.0 and 1.0.")


def normalized_to_pixel(point: Point, width: int, height: int) -> Point:
    """Convert normalized [0..1] coordinates into pixel coordinates for the given frame size."""
    validate_normalized_point(point)
    if width <= 0 or height <= 0:
        raise ValueError("Frame width and height must be positive integers.")
    return (point[0] * width, point[1] * height)


def signed_perpendicular_distance(point: Point, p1: Point, p2: Point) -> float:
    """
    Compute the signed perpendicular distance from `point` to the directed line `p1 -> p2`.

    Formula:
        d = ((x2 - x1) * (y - y1) - (y2 - y1) * (x - x1)) / hypot(x2 - x1, y2 - y1)

    In image coordinates (+x right, +y down), for a horizontal line drawn left-to-right,
    points below the line have positive distance and points above have negative distance.
    """
    length = validate_boundary(p1, p2)
    x, y = point
    x1, y1 = p1
    x2, y2 = p2
    return ((x2 - x1) * (y - y1) - (y2 - y1) * (x - x1)) / length


def line_normal_vector(p1: Point, p2: Point) -> Point:
    """
    Return the unit normal vector pointing toward the positive signed-distance side of `p1 -> p2`.

    Matches `signed_perpendicular_distance`: moving along `n` increases signed distance by +1.
    """
    length = validate_boundary(p1, p2)
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    return (-dy / length, dx / length)


def classify_side(distance: float, margin: float) -> int:
    """
    Classify signed perpendicular distance into stable/neutral zones.

    Returns:
        +1 if distance > margin  (positive stable side)
        -1 if distance < -margin (negative stable side)
         0 otherwise             (neutral hysteresis tolerance zone)
    """
    if margin < 0:
        raise ValueError("Tolerance margin must be non-negative.")
    if distance > margin:
        return 1
    if distance < -margin:
        return -1
    return 0


def scale_tolerance(
    base_tolerance_720p: float,
    width: int,
    height: int,
    reference_short_side: float = 720.0,
) -> float:
    """Scale a 720p reference tolerance margin proportionally to the video resolution."""
    if base_tolerance_720p <= 0:
        return 0.0
    short_side = min(width, height)
    if short_side <= 0:
        return base_tolerance_720p
    return max(2.0, base_tolerance_720p * (short_side / reference_short_side))


def _cross_2d(v1: Point, v2: Point) -> float:
    return v1[0] * v2[1] - v1[1] * v2[0]


def segment_intersection(
    a1: Point,
    a2: Point,
    b1: Point,
    b2: Point,
    eps: float = EPSILON,
) -> tuple[bool, Point | None, float | None]:
    """
    Determine whether finite line segment `a1 -> a2` intersects finite segment `b1 -> b2`.

    Returns:
        (intersects, intersection_point, t)
        where `t` in [0.0, 1.0] is the parametric position along `a1 -> a2`.
    """
    r = (a2[0] - a1[0], a2[1] - a1[1])
    s = (b2[0] - b1[0], b2[1] - b1[1])
    qp = (b1[0] - a1[0], b1[1] - a1[1])

    rxs = _cross_2d(r, s)
    qpxr = _cross_2d(qp, r)

    # Non-parallel segments
    if abs(rxs) > eps:
        t = _cross_2d(qp, s) / rxs
        u = qpxr / rxs
        if -eps <= t <= 1.0 + eps and -eps <= u <= 1.0 + eps:
            t_clamped = min(1.0, max(0.0, t))
            inter_pt = (a1[0] + t_clamped * r[0], a1[1] + t_clamped * r[1])
            return True, inter_pt, t_clamped
        return False, None, None

    # Parallel and non-collinear
    if abs(qpxr) > eps:
        return False, None, None

    # Collinear: check 1D overlap along the movement segment `a1 -> a2`
    r_dot_r = r[0] * r[0] + r[1] * r[1]
    if r_dot_r <= eps:
        # Degenerate movement segment (stationary point a1 == a2) on the line of b1 -> b2
        s_dot_s = s[0] * s[0] + s[1] * s[1]
        if s_dot_s <= eps:
            if euclidean_distance(a1, b1) <= eps:
                return True, a1, 0.0
            return False, None, None
        u = ((a1[0] - b1[0]) * s[0] + (a1[1] - b1[1]) * s[1]) / s_dot_s
        if -eps <= u <= 1.0 + eps:
            return True, a1, 0.0
        return False, None, None

    t0 = ((b1[0] - a1[0]) * r[0] + (b1[1] - a1[1]) * r[1]) / r_dot_r
    t1 = ((b2[0] - a1[0]) * r[0] + (b2[1] - a1[1]) * r[1]) / r_dot_r
    t_low = max(0.0, min(t0, t1))
    t_high = min(1.0, max(t0, t1))
    if t_low <= t_high + eps:
        t_mid = min(1.0, max(0.0, 0.5 * (t_low + t_high)))
        inter_pt = (a1[0] + t_mid * r[0], a1[1] + t_mid * r[1])
        return True, inter_pt, t_mid
    return False, None, None


def segments_intersect(a1: Point, a2: Point, b1: Point, b2: Point) -> bool:
    """Return True if finite segment `a1 -> a2` intersects finite segment `b1 -> b2`."""
    intersects, _, _ = segment_intersection(a1, a2, b1, b2)
    return intersects
