# FlowTrack AI — Custom Bidirectional Counting Algorithm

## 1. Detection vs. Tracking vs. Counting

- **Object Detection (YOLO11n)**: Locates people (`COCO class 0`) independently on each video frame, outputting bounding boxes `(x1, y1, x2, y2)` and confidence scores. Detection alone has no memory across frames.
- **Multi-Object Tracking (ByteTrack)**: Associates detections across consecutive frames using Kalman-filter motion prediction and IoU matching (including low-confidence detections down to `conf=0.1` to bridge partial occlusions), assigning each person a persistent integer `track_id`.
- **Bidirectional Counting (`BidirectionalCounter`)**: Maintains an independent geometric state machine for every `track_id` to determine when a tracked person completes a genuine crossing across a user-defined finite boundary segment `P1 → P2`.

## 2. Tracking Anchor Selection

For each tracked bounding box `(x1, y1, x2, y2)`:

- **Bottom-Center Anchor (default)**: `((x1 + x2) / 2, y2)`. Approximates the person's ground contact point (feet), minimizing perspective parallax for angled CCTV and doorway cameras.
- **Box-Center Anchor (optional)**: `((x1 + x2) / 2, (y1 + y2) / 2)`. Better suited for top-down / overhead cameras where the head and torso center represent the true location.

## 3. Mathematical Foundations

### 3.1 Boundary Normalization & Validation

User-drawn boundaries are transmitted as normalized coordinates `P1_norm, P2_norm ∈ [0, 1]²` and converted into native pixel coordinates:

$$
P_1 = (x_1, y_1) = (u_1 W, v_1 H), \quad P_2 = (x_2, y_2) = (u_2 W, v_2 H)
$$

Zero-length segments (`L = hypot(x2 - x1, y2 - y1) <= 1e-6`) and out-of-range/non-finite coordinates are rejected.

### 3.2 Signed Perpendicular Distance

For any tracking anchor `A = (x, y)`, the signed perpendicular distance to the directed line `P1 → P2` is:

$$
d(A) = \frac{(x_2 - x_1)(y - y_1) - (y_2 - y_1)(x - x_1)}{\sqrt{(x_2 - x_1)^2 + (y_2 - y_1)^2}}
$$

The unit normal vector pointing toward the positive side (`d > 0`) is:

$$
\hat{n} = \left( -\frac{y_2 - y_1}{L}, \; \frac{x_2 - x_1}{L} \right)
$$

Both the frontend SVG preview (`frontend/src/utils/geometry.ts`) and backend OpenCV annotator (`backend/app/core/geometry.py`) use this exact formula so IN/OUT arrows always agree.

### 3.3 Hysteresis Tolerance Zones

Using a configurable margin `m >= 0` (default `15 px` at 720p):

$$
\text{side}(d) = \begin{cases}
+1 & \text{if } d > m \quad \text{(Positive stable side)} \\
-1 & \text{if } d < -m \quad \text{(Negative stable side)} \\
0 & \text{if } |d| \le m \quad \text{(Neutral hysteresis tolerance zone)}
\end{cases}
$$

Hysteresis ensures that bounding-box jitter or a person hovering near the line (`|d| <= m`) never oscillates between sides and never emits repeated counts.

### 3.4 Finite Line-Segment Intersection

To reject crossings across the *infinite extension* of `P1 → P2` and curved trajectories walking *around* an endpoint, every consecutive observed step `S = (A_{t-1} → A_t)` is tested against the finite boundary `B = (P_1 → P_2)` using 2D parametric cross-products:

Let $\vec{r} = A_t - A_{t-1}$, $\vec{s} = P_2 - P_1$, and $\vec{qp} = P_1 - A_{t-1}$. When $\vec{r} \times \vec{s} \neq 0$:

$$
t = \frac{\vec{qp} \times \vec{s}}{\vec{r} \times \vec{s}}, \qquad u = \frac{\vec{qp} \times \vec{r}}{\vec{r} \times \vec{s}}
$$

The segments intersect if and only if $0 \le t \le 1$ and $0 \le u \le 1$. Collinear overlapping segments are handled separately via 1D interval projection. The parameter $t$ also provides an interpolated physical intersection timestamp:

$$
t_{\text{intersect}} = \tau_{\text{prev}} + t \cdot (\tau_{\text{curr}} - \tau_{\text{prev}})
$$

## 4. Per-Track State Machine

Each active `track_id` maintains a `TrackState`:

- `last_stable_side`: `-1`, `+1`, or `None` (not yet confirmed on a stable side)
- `last_position`: previous observed anchor `(x, y)`
- `last_stable_position`: last confirmed stable anchor
- `last_seen_frame` & `last_seen_timestamp`
- `candidate_side` & `candidate_frames`: optional multi-frame confirmation (`min_stable_frames`, default `1`)
- `pending_intersection`: `bool` recording whether the current transition crossed the *finite* boundary toward the opposite side
- `pending_intersection_point` & `pending_intersection_timestamp`
- `last_crossing_frame`

### State Transition Pseudocode

```text
function update(frame_index, timestamp, observations):
    purge all tracks where (frame_index - state.last_seen_frame) > max_track_age_frames

    for each obs in observations:
        d = signed_perpendicular_distance(obs.anchor, P1, P2)
        side = classify_side(d, tolerance_pixels)

        if obs.track_id not in tracks:
            initialize TrackState(last_stable_side = side if side != 0 and min_stable_frames == 1 else None)
            continue

        # Reject unrealistic teleport jumps (e.g. sudden ID swap across scene)
        if euclidean(prev_pos, obs.anchor) > max_jump_distance * gap_multiplier:
            clear pending_intersection and candidate state
            reset last_stable_side to current stable side (without emitting event)
            continue

        # Person first appeared inside tolerance zone: wait for initial stable side without counting
        if state.last_stable_side is None:
            confirm initial stable side once candidate_frames >= min_stable_frames
            continue

        # Check consecutive trajectory step against finite boundary [P1, P2]
        if segment_intersection(prev_pos, obs.anchor, P1, P2) hits:
            if d * (-state.last_stable_side) > EPSILON:
                state.pending_intersection = True
                store intersection point and interpolated timestamp
            else if d * state.last_stable_side > EPSILON:
                state.pending_intersection = False   # crossed back inside tolerance zone

        if side == 0:
            # Neutral hysteresis zone: preserve last_stable_side and pending_intersection
            reset candidate_frames
        else if side == state.last_stable_side:
            # Returned to original stable side (turnback): cancel pending crossing
            state.pending_intersection = False
            reset candidate_frames
        else:
            # Reached opposite stable side (-state.last_stable_side)
            increment candidate_frames
            if candidate_frames >= min_stable_frames:
                if state.pending_intersection:
                    direction = map_direction(state.last_stable_side, side, entry_side)
                    emit CrossingEvent(direction, frame_index, timestamp, obs.anchor)
                # Always update stable side (including walk-arounds without emitting event)
                state.last_stable_side = side
                clear pending_intersection and candidate_frames
```

## 5. Entry Direction Mapping, EMA Smoothing & Duplicate Prevention

- When `entry_side = "positive"`: `-1 → +1` emits **`IN`** and `+1 → -1` emits **`OUT`**.
- When `entry_side = "negative"`: `+1 → -1` emits **`IN`** and `-1 → +1` emits **`OUT`**.
- **Optional EMA Trajectory Smoothing (`smoothing_alpha = 0.65`)**: When enabled (e.g., High Accuracy or Custom mode), consecutive anchor positions inside the normal movement envelope (`step_distance <= max_allowed`) are smoothed via $A_t^{\text{smooth}} = \alpha A_t + (1 - \alpha) A_{t-1}^{\text{smooth}}$. This dampens single-frame bounding-box edge jitter without delaying genuine crossings or masking teleport jumps.
- **Separation of Untracked Detections**: Raw YOLO person detections that have not yet been confirmed with a persistent tracker ID are kept strictly separate from `BidirectionalCounter` (visualized in Amber only when Detection Debug Mode is enabled) so tentative/untracked detections never fabricate crossing events.
- **No `counted_ids` set**: Instead of permanently blocking a `track_id` after one crossing, the state machine immediately updates `last_stable_side` upon confirming a crossing. Thus the same person can enter (`IN`), exit (`OUT`), and re-enter (`IN`) accurately while preventing duplicate counts during boundary jitter.

## 6. Example Trajectories

| Trajectory Scenario | State Machine Behavior | Result |
|---|---|---|
| `-1 → 0 → +1` through `[P1, P2]` | Intersection sets `pending_intersection=True`; confirming `+1` emits crossing and sets `last_stable_side=+1`. | **1 IN** |
| `-1 → 0 (crosses line) → -1` (turnback) | Returning to `last_stable_side=-1` cancels `pending_intersection`. | **0** |
| `-1 → 0 → 0 → 0` (hovering/jitter) | `side == 0` retains `last_stable_side=-1`, never confirms opposite side. | **0** |
| Starts at `0 → +1` | `last_stable_side` was `None`; reaching `+1` initializes starting side only. | **0** |
| `-1 → walk around P1 → +1` | No consecutive segment intersects `[P1, P2]`, so `pending_intersection=False`; `last_stable_side` updates silently to `+1`. | **0** |
| `-1 → 10-frame occlusion → +1` | Gap `10 <= max_track_age_frames (45)` retains state; reappearance segment intersects `[P1, P2]` within `max_jump_distance * gap_multiplier`. | **1 IN** |
| `-1 → 50-frame absence → +1` | Track expires (`50 > 45`), purged before update; reappearance initializes fresh state on `+1`. | **0** |

## 7. Known Failure Modes & Limitations

1. **ByteTrack ID Switches**: ByteTrack does not guarantee permanent identity preservation under severe prolonged occlusion or dense overlapping crowds. If a person switches from ID `4` to ID `19` *while inside the tolerance zone*, ID `19` initializes without a prior stable side and may miss that crossing. Conversely, if an ID jumps instantaneously onto another person on the opposite side of the line, the `max_jump_distance` filter suppresses large jumps, though close-range swaps right next to the boundary can still occasionally cause a missed or spurious event.
2. **Perspective Distortion**: In steep-angle footage where feet are occluded by furniture or other people, the bounding box bottom edge may jump upward, shifting the `bottom_center` anchor across the line. Switching to `center` anchor or increasing `tolerance_pixels` mitigates this.
3. **Very Fast Motion Blur**: If YOLO11n fails to detect a sprinting person for multiple consecutive frames exceeding `max_track_age_frames`, the track expires and the crossing cannot be attributed.
