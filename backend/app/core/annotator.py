"""OpenCV frame annotation module for FlowTrack AI output videos (normal & detection debug modes)."""

from __future__ import annotations

from collections import deque

import cv2
import numpy as np

from app.core.counter import EntrySide
from app.core.geometry import Point, line_normal_vector
from app.core.tracker import RawDetection, TrackedPerson

# BGR color palette
COLOR_IN_BGR = (153, 211, 52)         # Emerald #34D399
COLOR_OUT_BGR = (250, 165, 96)        # Sky blue #60A5FA
COLOR_BOUNDARY_BGR = (36, 191, 251)   # Amber #FBBF24
COLOR_WHITE_BGR = (252, 250, 248)     # #F8FAFC
COLOR_DARK_BG_BGR = (32, 17, 11)      # #0B1120
COLOR_CARD_BG_BGR = (48, 31, 21)      # #151F30
COLOR_BORDER_BGR = (71, 50, 37)       # #253247
COLOR_MUTED_BGR = (184, 163, 148)     # #94A3B8

# Deterministic, high-contrast BGR palette for distinct tracking IDs
TRACK_PALETTE_BGR: list[tuple[int, int, int]] = [
    (166, 184, 20),   # Teal
    (250, 165, 96),   # Sky blue
    (153, 211, 52),   # Emerald
    (113, 113, 248),  # Coral red
    (250, 139, 167),  # Violet
    (36, 191, 251),   # Amber
    (212, 182, 6),    # Cyan
    (182, 114, 244),  # Pink
    (71, 224, 163),   # Lime
    (60, 146, 251),   # Orange
]


def color_for_track_id(track_id: int) -> tuple[int, int, int]:
    """Return a consistent BGR color derived from a tracking ID."""
    return TRACK_PALETTE_BGR[abs(track_id) % len(TRACK_PALETTE_BGR)]


class FrameAnnotator:
    """Renders bounding boxes, track IDs, optional untracked debug boxes, boundary, and live HUD."""

    def __init__(
        self,
        p1: Point,
        p2: Point,
        entry_side: EntrySide = "positive",
        tolerance_pixels: float = 15.0,
        show_trajectories: bool = False,
        show_confidence: bool = False,
        show_tolerance_zone: bool = True,
        debug_mode: bool = False,
        max_trajectory_length: int = 25,
    ) -> None:
        self.p1 = p1
        self.p2 = p2
        self.entry_side = entry_side
        self.tolerance_pixels = tolerance_pixels
        self.show_trajectories = show_trajectories
        self.show_confidence = show_confidence
        self.show_tolerance_zone = show_tolerance_zone
        self.debug_mode = debug_mode
        self.max_trajectory_length = max_trajectory_length
        self._trajectories: dict[int, deque[tuple[int, int]]] = {}

    def annotate(
        self,
        frame: np.ndarray,
        tracked_people: list[TrackedPerson],
        in_count: int,
        out_count: int,
        untracked_detections: list[RawDetection] | None = None,
        lost_tracks: int = 0,
    ) -> np.ndarray:
        """Return a new annotated copy of `frame` preserving original resolution."""
        canvas = frame.copy()
        height, width = canvas.shape[:2]
        scale = max(0.55, min(1.35, min(width, height) / 720.0))

        # 1. Tolerance zone band + counting boundary + directional arrows
        self._draw_boundary_and_zone(canvas, scale)

        # 2. Optional movement trajectories
        if self.show_trajectories:
            active_ids = {p.track_id for p in tracked_people}
            for person in tracked_people:
                trail = self._trajectories.setdefault(
                    person.track_id, deque(maxlen=self.max_trajectory_length)
                )
                trail.append((int(round(person.anchor[0])), int(round(person.anchor[1]))))
                color = COLOR_IN_BGR if self.debug_mode else color_for_track_id(person.track_id)
                pts = list(trail)
                for idx in range(1, len(pts)):
                    cv2.line(
                        canvas,
                        pts[idx - 1],
                        pts[idx],
                        color,
                        max(1, int(round(2 * scale))),
                        cv2.LINE_AA,
                    )
            if len(self._trajectories) > 120:
                for tid in list(self._trajectories.keys()):
                    if tid not in active_ids:
                        del self._trajectories[tid]

        # 3. Untracked raw person detections (Amber boxes in detection debug mode)
        if self.debug_mode and untracked_detections:
            for det in untracked_detections:
                self._draw_untracked_detection(canvas, det, scale)

        # 4. Confirmed tracked bounding boxes, ID labels, and tracking anchors
        for person in tracked_people:
            self._draw_person(canvas, person, scale)

        # 5. Top-left live counter HUD (synchronized with this exact frame)
        self._draw_hud(canvas, in_count, out_count, scale)

        # 6. Top-right diagnostic HUD in debug mode
        if self.debug_mode:
            untracked_n = len(untracked_detections) if untracked_detections else 0
            raw_n = len(tracked_people) + untracked_n
            self._draw_debug_hud(canvas, raw_n, len(tracked_people), untracked_n, lost_tracks, scale)

        return canvas

    def _draw_boundary_and_zone(self, canvas: np.ndarray, scale: float) -> None:
        nx, ny = line_normal_vector(self.p1, self.p2)
        p1_int = (int(round(self.p1[0])), int(round(self.p1[1])))
        p2_int = (int(round(self.p2[0])), int(round(self.p2[1])))

        if self.show_tolerance_zone and self.tolerance_pixels > 0:
            tol = self.tolerance_pixels
            poly = np.array(
                [
                    [self.p1[0] + nx * tol, self.p1[1] + ny * tol],
                    [self.p2[0] + nx * tol, self.p2[1] + ny * tol],
                    [self.p2[0] - nx * tol, self.p2[1] - ny * tol],
                    [self.p1[0] - nx * tol, self.p1[1] - ny * tol],
                ],
                dtype=np.int32,
            )
            overlay = canvas.copy()
            cv2.fillPoly(overlay, [poly], COLOR_BOUNDARY_BGR)
            cv2.addWeighted(overlay, 0.18, canvas, 0.82, 0, canvas)

        line_thickness = max(2, int(round(3 * scale)))
        cv2.line(canvas, p1_int, p2_int, COLOR_BOUNDARY_BGR, line_thickness, cv2.LINE_AA)
        radius = max(4, int(round(6 * scale)))
        cv2.circle(canvas, p1_int, radius, COLOR_BOUNDARY_BGR, -1, cv2.LINE_AA)
        cv2.circle(canvas, p2_int, radius, COLOR_BOUNDARY_BGR, -1, cv2.LINE_AA)
        cv2.circle(canvas, p1_int, radius, COLOR_DARK_BG_BGR, 1, cv2.LINE_AA)
        cv2.circle(canvas, p2_int, radius, COLOR_DARK_BG_BGR, 1, cv2.LINE_AA)

        mid_x = 0.5 * (self.p1[0] + self.p2[0])
        mid_y = 0.5 * (self.p1[1] + self.p2[1])
        arrow_len = max(28.0, 44.0 * scale)

        in_sign = 1.0 if self.entry_side == "positive" else -1.0
        out_sign = -in_sign

        in_tip = (
            int(round(mid_x + nx * in_sign * arrow_len)),
            int(round(mid_y + ny * in_sign * arrow_len)),
        )
        out_tip = (
            int(round(mid_x + nx * out_sign * arrow_len)),
            int(round(mid_y + ny * out_sign * arrow_len)),
        )
        mid_int = (int(round(mid_x)), int(round(mid_y)))

        arrow_thick = max(2, int(round(2.5 * scale)))
        cv2.arrowedLine(canvas, mid_int, in_tip, COLOR_IN_BGR, arrow_thick, cv2.LINE_AA, tipLength=0.35)
        cv2.arrowedLine(canvas, mid_int, out_tip, COLOR_OUT_BGR, arrow_thick, cv2.LINE_AA, tipLength=0.35)

        self._draw_label_pill(canvas, "IN", in_tip, COLOR_IN_BGR, scale * 0.85)
        self._draw_label_pill(canvas, "OUT", out_tip, COLOR_OUT_BGR, scale * 0.85)

    def _draw_untracked_detection(
        self, canvas: np.ndarray, det: RawDetection, scale: float
    ) -> None:
        x1, y1, x2, y2 = (int(round(v)) for v in det.bbox)
        thickness = max(1, int(round(1.5 * scale)))
        cv2.rectangle(canvas, (x1, y1), (x2, y2), COLOR_BOUNDARY_BGR, thickness, cv2.LINE_AA)

        label = f"DET {det.confidence:.2f}"
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.45 * scale
        text_thick = max(1, int(round(1.2 * scale)))
        (tw, th), baseline = cv2.getTextSize(label, font, font_scale, text_thick)
        pad_x = max(3, int(round(5 * scale)))
        pad_y = max(2, int(round(3 * scale)))

        box_y1 = max(0, y1 - th - 2 * pad_y)
        box_y2 = box_y1 + th + 2 * pad_y
        box_x1 = max(0, x1)
        box_x2 = min(canvas.shape[1] - 1, box_x1 + tw + 2 * pad_x)

        cv2.rectangle(canvas, (box_x1, box_y1), (box_x2, box_y2), COLOR_DARK_BG_BGR, -1)
        cv2.rectangle(canvas, (box_x1, box_y1), (box_x2, box_y2), COLOR_BOUNDARY_BGR, 1)
        cv2.putText(
            canvas,
            label,
            (box_x1 + pad_x, box_y2 - pad_y - baseline // 2),
            font,
            font_scale,
            COLOR_BOUNDARY_BGR,
            text_thick,
            cv2.LINE_AA,
        )

        ax, ay = int(round(det.anchor[0])), int(round(det.anchor[1]))
        cv2.circle(canvas, (ax, ay), max(3, int(round(4 * scale))), COLOR_BOUNDARY_BGR, -1, cv2.LINE_AA)

    def _draw_person(self, canvas: np.ndarray, person: TrackedPerson, scale: float) -> None:
        x1, y1, x2, y2 = (int(round(v)) for v in person.bbox)
        # In debug mode, confirmed tracked people use green boxes to contrast with amber untracked boxes
        color = COLOR_IN_BGR if self.debug_mode else color_for_track_id(person.track_id)
        thickness = max(2, int(round(2 * scale)))

        cv2.rectangle(canvas, (x1, y1), (x2, y2), color, thickness, cv2.LINE_AA)

        label = f"ID {person.track_id}"
        if self.show_confidence or self.debug_mode:
            label = f"{label} ({person.confidence:.2f})"

        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.50 * scale
        text_thick = max(1, int(round(1.5 * scale)))
        (tw, th), baseline = cv2.getTextSize(label, font, font_scale, text_thick)
        pad_x = max(4, int(round(6 * scale)))
        pad_y = max(3, int(round(4 * scale)))

        box_y1 = max(0, y1 - th - 2 * pad_y)
        box_y2 = box_y1 + th + 2 * pad_y
        box_x1 = max(0, x1)
        box_x2 = min(canvas.shape[1] - 1, box_x1 + tw + 2 * pad_x)

        cv2.rectangle(canvas, (box_x1, box_y1), (box_x2, box_y2), COLOR_DARK_BG_BGR, -1)
        cv2.rectangle(canvas, (box_x1, box_y1), (box_x2, box_y2), color, 1)
        cv2.putText(
            canvas,
            label,
            (box_x1 + pad_x, box_y2 - pad_y - baseline // 2),
            font,
            font_scale,
            COLOR_WHITE_BGR,
            text_thick,
            cv2.LINE_AA,
        )

        ax, ay = int(round(person.anchor[0])), int(round(person.anchor[1]))
        anchor_r = max(4, int(round(5 * scale)))
        cv2.circle(canvas, (ax, ay), anchor_r, color, -1, cv2.LINE_AA)
        cv2.circle(canvas, (ax, ay), anchor_r, COLOR_WHITE_BGR, 1, cv2.LINE_AA)

    def _draw_label_pill(
        self,
        canvas: np.ndarray,
        text: str,
        center: tuple[int, int],
        accent_bgr: tuple[int, int, int],
        scale: float,
    ) -> None:
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.5 * scale
        thick = max(1, int(round(1.5 * scale)))
        (tw, th), _ = cv2.getTextSize(text, font, font_scale, thick)
        pad_x = max(4, int(round(6 * scale)))
        pad_y = max(3, int(round(4 * scale)))

        h, w = canvas.shape[:2]
        x1 = max(4, min(w - tw - 2 * pad_x - 4, center[0] - tw // 2 - pad_x))
        y1 = max(4, min(h - th - 2 * pad_y - 4, center[1] - th // 2 - pad_y))
        x2 = x1 + tw + 2 * pad_x
        y2 = y1 + th + 2 * pad_y

        cv2.rectangle(canvas, (x1, y1), (x2, y2), COLOR_DARK_BG_BGR, -1)
        cv2.rectangle(canvas, (x1, y1), (x2, y2), accent_bgr, 1)
        cv2.putText(
            canvas,
            text,
            (x1 + pad_x, y2 - pad_y),
            font,
            font_scale,
            accent_bgr,
            thick,
            cv2.LINE_AA,
        )

    def _draw_hud(
        self,
        canvas: np.ndarray,
        in_count: int,
        out_count: int,
        scale: float,
    ) -> None:
        total = in_count + out_count
        pad = max(10, int(round(14 * scale)))
        card_w = max(210, int(round(275 * scale)))
        card_h = max(62, int(round(78 * scale)))
        x1, y1 = pad, pad
        x2 = min(canvas.shape[1] - pad, x1 + card_w)
        y2 = min(canvas.shape[0] - pad, y1 + card_h)

        overlay = canvas.copy()
        cv2.rectangle(overlay, (x1, y1), (x2, y2), COLOR_CARD_BG_BGR, -1)
        cv2.addWeighted(overlay, 0.82, canvas, 0.18, 0, canvas)
        cv2.rectangle(canvas, (x1, y1), (x2, y2), COLOR_BORDER_BGR, 1)

        col_w = (x2 - x1) // 3
        font = cv2.FONT_HERSHEY_SIMPLEX
        lbl_scale = 0.44 * scale
        val_scale = 0.85 * scale
        lbl_thick = max(1, int(round(1.2 * scale)))
        val_thick = max(2, int(round(2.0 * scale)))

        items = [
            ("IN", str(in_count), COLOR_IN_BGR),
            ("OUT", str(out_count), COLOR_OUT_BGR),
            ("TOTAL", str(total), COLOR_WHITE_BGR),
        ]
        for idx, (title, value, color) in enumerate(items):
            cx = x1 + idx * col_w + col_w // 2
            (lw, _), _ = cv2.getTextSize(title, font, lbl_scale, lbl_thick)
            (vw, _), _ = cv2.getTextSize(value, font, val_scale, val_thick)
            cv2.putText(
                canvas,
                title,
                (cx - lw // 2, y1 + int(22 * scale)),
                font,
                lbl_scale,
                COLOR_MUTED_BGR,
                lbl_thick,
                cv2.LINE_AA,
            )
            cv2.putText(
                canvas,
                value,
                (cx - vw // 2, y2 - int(14 * scale)),
                font,
                val_scale,
                color,
                val_thick,
                cv2.LINE_AA,
            )
            if idx < 2:
                div_x = x1 + (idx + 1) * col_w
                cv2.line(
                    canvas,
                    (div_x, y1 + int(10 * scale)),
                    (div_x, y2 - int(10 * scale)),
                    COLOR_BORDER_BGR,
                    1,
                )

    def _draw_debug_hud(
        self,
        canvas: np.ndarray,
        raw_count: int,
        tracked_count: int,
        untracked_count: int,
        lost_tracks: int,
        scale: float,
    ) -> None:
        pad = max(10, int(round(14 * scale)))
        text = f"DEBUG | RAW:{raw_count} TRK:{tracked_count} UNTRK:{untracked_count} LOST:{lost_tracks}"
        font = cv2.FONT_HERSHEY_SIMPLEX
        f_scale = 0.48 * scale
        thick = max(1, int(round(1.3 * scale)))
        (tw, th), _ = cv2.getTextSize(text, font, f_scale, thick)
        x2 = canvas.shape[1] - pad
        x1 = max(pad, x2 - tw - int(20 * scale))
        y1 = pad
        y2 = y1 + th + int(18 * scale)

        overlay = canvas.copy()
        cv2.rectangle(overlay, (x1, y1), (x2, y2), COLOR_CARD_BG_BGR, -1)
        cv2.addWeighted(overlay, 0.85, canvas, 0.15, 0, canvas)
        cv2.rectangle(canvas, (x1, y1), (x2, y2), COLOR_BOUNDARY_BGR, 1)
        cv2.putText(
            canvas,
            text,
            (x1 + int(10 * scale), y2 - int(8 * scale)),
            font,
            f_scale,
            COLOR_WHITE_BGR,
            thick,
            cv2.LINE_AA,
        )
