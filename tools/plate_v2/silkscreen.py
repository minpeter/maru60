"""Filled-polygon (G36/G37) + vector-stroke silkscreen generator for Maru60 v2.2 (GTO & GBO).

Design (Option 3 — Minimal Character Signature, board-agnostic, no 6095 lock-in):
- Front (`GTO`):
  * Left HHKB blocker: single minpeter character mark (13.2 mm, filled white silhouette + 2 dark eye cutouts)
  * Right HHKB blocker: bold `MARU60` + clean bar + wide-tracked `H H K B`
  * Spacebar 46.25 mm bridges: completely clean (zero clutter)
- Back (`GBO`, X-mirrored in Gerber coordinates so it reads upright when flipped):
  * Top-left rim (above USB-C): `USB-C ^` vector stroke orientation mark (0.20 mm width)
  * Rear blockers: clean board-agnostic `MARU60 / HHKB 7U` and `FR4 1.6MM / PCB-MOUNT` (no duplicate face logo)
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from shapely.geometry import LineString, Polygon
from shapely.geometry.polygon import orient

from plate_v2.artwork_data import BOT_FILLED_POLYGONS, TOP_FILLED_POLYGONS

STROKE_WIDTH_MM = 0.20
MIN_INK_EDGE_CLEARANCE_MM = 0.60
MIN_CHAR_INK_GAP_MM = 0.15

# Minimal vector glyphs used only for the small `USB-C ^` orientation mark on GBO
GLYPHS: dict[str, list[list[tuple[float, float]]]] = {
    "B": [[(0, 0), (0, 1), (0.75, 1), (0.95, 0.82), (0.95, 0.62), (0.75, 0.5), (0, 0.5)],
          [(0.75, 0.5), (1, 0.36), (1, 0.16), (0.78, 0), (0, 0)]],
    "C": [[(1, 0.82), (0.78, 1), (0.25, 1), (0, 0.78), (0, 0.22), (0.25, 0), (0.78, 0), (1, 0.18)]],
    "S": [[(1, 0.84), (0.78, 1), (0.22, 1), (0, 0.82), (0, 0.62), (0.22, 0.5), (0.78, 0.5), (1, 0.36), (1, 0.16), (0.78, 0), (0.22, 0), (0, 0.16)]],
    "U": [[(0, 1), (0, 0.22), (0.22, 0), (0.78, 0), (1, 0.22), (1, 1)]],
    "-": [[(0.15, 0.5), (0.85, 0.5)]],
    "^": [[(0.1, 0.55), (0.5, 1.0), (0.9, 0.55)], [(0.5, 1.0), (0.5, 0.05)]],
    " ": [],
}


@dataclass(frozen=True)
class SilkscreenPlan:
    top_polygons: list[Polygon]
    top_polylines: list[list[tuple[float, float]]]
    bot_polygons: list[Polygon]
    bot_polylines: list[list[tuple[float, float]]]
    labels_meta: list[dict[str, object]]
    min_char_ink_gap_mm: float


def _load_baked_polygons(raw: list[dict[str, list]]) -> list[Polygon]:
    polys = []
    for item in raw:
        p = orient(Polygon(item["ext"], item["holes"]), sign=1.0)
        assert p.is_valid and p.area > 0.01
        polys.append(p)
    return polys


def render_text_polylines(
    text: str,
    cx: float,
    cy: float,
    height: float,
    mirror_x: bool = False,
    aspect: float = 0.58,
    spacing: float = 0.40,
) -> tuple[list[list[tuple[float, float]]], float]:
    char_w = height * aspect
    step = height * (aspect + spacing)
    n = len(text)
    total_w = (n - 1) * step + char_w if n > 0 else 0.0
    x_start = cx - total_w / 2.0
    y_start = cy - height / 2.0
    min_ink_gap = (height * spacing) - STROKE_WIDTH_MM if n > 1 else 999.0

    lines: list[list[tuple[float, float]]] = []
    for idx, ch in enumerate(text.upper()):
        strokes = GLYPHS.get(ch)
        if strokes is None:
            raise ValueError(f"Unsupported silkscreen glyph: {ch!r}")
        gx0 = x_start + idx * step
        for stroke in strokes:
            pts = []
            for nx, ny in stroke:
                x = gx0 + nx * char_w
                y = y_start + ny * height
                if mirror_x:
                    x = 2.0 * cx - x
                pts.append((round(x, 4), round(y, 4)))
            if len(pts) >= 2:
                lines.append(pts)
    return lines, min_ink_gap


def _min_polygon_gap(polys: list[Polygon]) -> float:
    md = 999.0
    for i in range(len(polys)):
        for j in range(i + 1, len(polys)):
            d = float(polys[i].distance(polys[j]))
            if d > 1e-6:
                md = min(md, d)
    return md


def build_silkscreen(plate_poly: Polygon) -> SilkscreenPlan:
    """Assemble verified Top (GTO) and Bottom (GBO) silkscreen artwork."""
    top_polys = _load_baked_polygons(TOP_FILLED_POLYGONS)
    bot_polys = _load_baked_polygons(BOT_FILLED_POLYGONS)

    # Bottom orientation mark right above USB-C (X=18.45, Y=100.40, X-mirrored for GBO)
    usbc_lines, usbc_gap = render_text_polylines("USB-C ^", 18.45, 100.40, height=1.15, mirror_x=True)
    assert usbc_gap >= MIN_CHAR_INK_GAP_MM

    min_gap = min(usbc_gap, _min_polygon_gap(top_polys), _min_polygon_gap(bot_polys))
    assert min_gap >= MIN_CHAR_INK_GAP_MM, f"Silkscreen inter-glyph gap too tight: {min_gap:.3f} mm"

    # Verify ink-edge clearance on ALL filled polygons and strokes
    safe_poly = plate_poly.buffer(-MIN_INK_EDGE_CLEARANCE_MM)
    safe_stroke = plate_poly.buffer(-(MIN_INK_EDGE_CLEARANCE_MM + STROKE_WIDTH_MM / 2.0))
    for layer_name, polys in (("GTO", top_polys), ("GBO", bot_polys)):
        for p in polys:
            if not safe_poly.contains(p):
                clr = float(plate_poly.boundary.distance(p))
                raise AssertionError(f"Filled silkscreen on {layer_name} violates {MIN_INK_EDGE_CLEARANCE_MM} mm clearance ({clr:.3f} mm)")
    for st in usbc_lines:
        ls = LineString(st)
        if not safe_stroke.contains(ls):
            clr = float(plate_poly.boundary.distance(ls)) - STROKE_WIDTH_MM / 2.0
            raise AssertionError(f"Vector silkscreen on GBO violates {MIN_INK_EDGE_CLEARANCE_MM} mm clearance ({clr:.3f} mm)")

    meta = [
        {"layer": "GTO", "element": "character_mark (single, 13.2 mm)", "center": [16.55, 15.65]},
        {"layer": "GTO", "element": "MARU60 / H H K B (filled bold)", "center": [269.36, 15.65]},
        {"layer": "GBO", "element": "USB-C ^ (mirrored stroke)", "center": [18.45, 100.40], "mirrored": True},
        {"layer": "GBO", "element": "MARU60 / HHKB 7U (mirrored bold)", "center": [16.55, 15.65], "mirrored": True},
        {"layer": "GBO", "element": "FR4 1.6MM / PCB-MOUNT (mirrored bold)", "center": [269.36, 15.65], "mirrored": True},
    ]

    return SilkscreenPlan(
        top_polygons=top_polys,
        top_polylines=[],
        bot_polygons=bot_polys,
        bot_polylines=usbc_lines,
        labels_meta=meta,
        min_char_ink_gap_mm=round(min_gap, 3),
    )


def gerber_silkscreen_layer(
    polygons: Iterable[Polygon],
    polylines: Iterable[list[tuple[float, float]]],
    stroke_w: float = STROKE_WIDTH_MM,
) -> list[str]:
    """Emit modern RS-274X Gerber G36/G37 filled polygons (with clear holes) + vector strokes."""
    def g(v: float) -> str:
        return str(round(v * 1e6))

    out = [f"%ADD11C,{stroke_w:.6f}*%", "D11*", "G01*"]
    for poly in polygons:
        poly = orient(poly, sign=1.0)
        # Emit exterior dark region, then immediately clear its own interior holes (disjoint shapes!)
        for polarity, ring in [("D", poly.exterior)] + [("C", h) for h in poly.interiors]:
            pts = list(ring.coords)
            out.append(f"%LP{polarity}*%")
            out.append("G36*")
            out.append(f"X{g(pts[0][0])}Y{g(pts[0][1])}D02*")
            for x, y in pts[1:]:
                out.append(f"X{g(x)}Y{g(y)}D01*")
            out.append("G37*")
    out.append("%LPD*%")
    for pts in polylines:
        if len(pts) < 2:
            continue
        out.append(f"X{g(pts[0][0])}Y{g(pts[0][1])}D02*")
        for x, y in pts[1:]:
            out.append(f"X{g(x)}Y{g(y)}D01*")
    return out
