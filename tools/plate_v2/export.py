"""Exporters for Maru60 v2.1 FR4 plate: modern RS-274X/X2 Gerber ZIP, DXF R12, 3D STL, and X2D witness coupons.

Council Round 1 fixes applied:
- Gerber X2 metadata on all 7 layers: `%TF.FileFunction`, `%TF.FilePolarity` (Negative for GTS/GBS,
  Positive for GKO/GTL/GBL/GTO/GBO), and `%TF.SameCoordinates*%`.
- Explicit `%ADD10C,0.100000*%`, `D10*`, `G01*` in copper/mask layers + separated `G01*` / `X..Y..D01*`
  blocks (no deprecated combined `G01X..D01*` syntax).
- True `ZIP_DEFLATED` compression with deterministic timestamps (fixes `ZipInfo` uncompressed-store bug).
- Strict AC1009 DXF R12 (removed non-R12 `$INSUNITS`) with exact bulged arcs on all 63 loops (outer CCW, holes CW).
- Upgraded X2D 1.60 mm physical fit-test witness kit (3 clean, notch-free witness pieces, >= 1.45 mm seam walls):
    1) Full 7U Spacebar span (both left/right stabs + both 46.25 mm bridges + center switch + COMPLETE
       front-center gasket tab + 5 intact R4 switches, X=[80.0, 214.4], Y=[0.0, 44.2]).
    2) 2.25U LShift + left plate edge + solid HHKB left blocker + complete left-front gasket tab
       (X=[-0.5, 79.95], Y=[0.0, 45.25]).
    3) 2.25U Enter + right plate edge + intact adjacent R3/R2 switches (stepped clip polygon, Y_min=43.25).
"""
from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path
from typing import Any

import manifold3d as m3d
import numpy as np
import trimesh
from shapely.geometry import Polygon, box
from shapely.geometry.polygon import orient

import rule60_spec as spec
from plate_v2.geometry import PlateGeometry
from plate_v2.silkscreen import SilkscreenPlan, gerber_silkscreen_layer


def _g(v: float) -> str:
    return str(round(v * 1e6))


def gerber_x2(function: str, polarity: str, body: list[str]) -> str:
    head = [
        f"%TF.FileFunction,{function}*%",
        f"%TF.FilePolarity,{polarity}*%",
        "%TF.SameCoordinates*%",
        "%FSLAX46Y46*%",
        "%MOMM*%",
        "%LPD*%",
        "G75*",
    ]
    return "\n".join(head + body + ["M02*"]) + "\n"


def gerber_outline_strokes(loops: list[list[list[float]]]) -> list[str]:
    """Emit closed 0.10 mm centerline strokes with exact G01/G02/G03 arcs (separate mode + plot commands)."""
    out = ["%ADD10C,0.100000*%", "D10*"]
    for lp in loops:
        out.append("G01*")
        out.append(f"X{_g(lp[0][0])}Y{_g(lp[0][1])}D02*")
        mode = "G01"
        for k, (x0, y0, b) in enumerate(lp):
            x1, y1, _ = lp[(k + 1) % len(lp)]
            if abs(b) < 1e-9:
                if mode != "G01":
                    out.append("G01*")
                    mode = "G01"
                out.append(f"X{_g(x1)}Y{_g(y1)}D01*")
            else:
                cx, cy, _, theta = spec.bulge_arc(x0, y0, x1, y1, b)
                arc_mode = "G03" if theta > 0 else "G02"
                if mode != arc_mode:
                    out.append(f"{arc_mode}*")
                    mode = arc_mode
                out.append(f"X{_g(x1)}Y{_g(y1)}I{_g(cx - x0)}J{_g(cy - y0)}D01*")
    return out


def gerber_copper_regions(shape: Any) -> list[str]:
    """Emit dark exterior G36/G37 regions and clear hole regions with explicit aperture & modern G01 syntax."""
    out = ["%ADD10C,0.100000*%", "D10*", "G01*"]
    geoms = list(shape.geoms) if hasattr(shape, "geoms") else [shape]
    for poly in geoms:
        poly = orient(poly, sign=1.0)
        for polarity, ring in [("D", poly.exterior)] + [("C", h) for h in poly.interiors]:
            pts = list(ring.coords)
            out.append(f"%LP{polarity}*%")
            out.append("G36*")
            out.append(f"X{_g(pts[0][0])}Y{_g(pts[0][1])}D02*")
            for x, y in pts[1:]:
                out.append(f"X{_g(x)}Y{_g(y)}D01*")
            out.append("G37*")
    out.append("%LPD*%")
    return out


def gerber_empty_mask() -> list[str]:
    """Valid empty Negative-polarity mask layer (full solder-mask coverage, zero openings)."""
    return ["%ADD10C,0.100000*%", "D10*"]


def dxf_r12_mm(loops: list[list[list[float]]]) -> str:
    """Strict AC1009 DXF R12 (millimeter coordinates, exact bulged arcs, no R2000-only header tags)."""
    out = [
        "0", "SECTION", "2", "HEADER",
        "9", "$ACADVER", "1", "AC1009",
        "9", "$MEASUREMENT", "70", "1",
        "0", "ENDSEC",
        "0", "SECTION", "2", "ENTITIES",
    ]
    for lp in loops:
        out += ["0", "POLYLINE", "8", "0", "66", "1", "70", "1"]
        for x, y, b in lp:
            out += ["0", "VERTEX", "8", "0", "10", f"{x:.4f}", "20", f"{y:.4f}", "42", f"{b:.6f}"]
        out += ["0", "SEQEND", "8", "0"]
    return "\n".join(out + ["0", "ENDSEC", "0", "EOF"]) + "\n"


def poly_to_manifold(poly: Polygon, height: float) -> m3d.Manifold:
    geoms = list(poly.geoms) if hasattr(poly, "geoms") else [poly]
    parts = []
    for g in geoms:
        g = orient(g, sign=1.0)
        rings = [np.array(g.exterior.coords[:-1], dtype=np.float64)]
        for hole in g.interiors:
            rings.append(np.array(hole.coords[:-1], dtype=np.float64))
        solid = m3d.Manifold.extrude(m3d.CrossSection(rings), height)
        assert solid.num_tri() > 0 and solid.volume() > 0
        parts.append(solid)
    out = parts[0]
    for p in parts[1:]:
        out = out + p
    return out


def export_stl(solid: m3d.Manifold, path: Path) -> None:
    mesh = solid.to_mesh()
    tm = trimesh.Trimesh(vertices=mesh.vert_properties[:, :3], faces=mesh.tri_verts, process=False)
    tm.export(str(path))


def witness_clip_polygons() -> dict[str, Polygon]:
    """Return the 3 notch-free witness-coupon clip polygons (every interior cutout >= 1.45 mm from seams)."""
    return {
        # Piece 1 (Space7U Full): X=[80.0, 214.4], Y=[0.0, 44.2]
        # -> BOTH 7U stabs, BOTH 46.25 mm bridges, center 14x14 switch, COMPLETE front-center gasket tab, intact R4 switches
        "space_7u_full": box(80.0, 0.0, 214.4, 44.2),
        # Piece 2 (LShift + Left Blocker + Left-Front Tab): X=[-0.5, 79.95], Y=[0.0, 45.25]
        # -> >= 1.53 mm above LShift lobe top (43.72), >= 1.45 mm right of R4 X (78.50), COMPLETE left-front tab
        "lshift_left_blocker": box(-0.5, 0.0, 79.95, 45.25),
        # Piece 3 (Enter + Right Edge): stepped polygon clearing both R3 (224.0) and staggered R2 (238.2),
        # bottom seam Y=43.25 gives >= 1.52 mm below Enter lobe bottom (44.77) and >= 1.53 mm above R4 top (41.72)
        "enter_right_edge": Polygon([
            (224.0, 43.25),
            (286.5, 43.25),
            (286.5, 82.3),
            (238.2, 82.3),
            (238.2, 63.3),
            (224.0, 63.3),
        ]),
    }


def export_all(
    geom: PlateGeometry,
    silk: SilkscreenPlan,
    out_dir: Path,
    name: str,
    thickness_mm: float = 1.60,
) -> dict[str, object]:
    out_dir.mkdir(parents=True, exist_ok=True)
    loops = [geom.outer_verts] + geom.cutout_verts

    # 1. Strict DXF R12 (exact arcs preserved on all 63 loops)
    dxf_path = out_dir / f"{name}.dxf"
    dxf_path.write_text(dxf_r12_mm(loops))

    # 2. JLCPCB 2-layer 1.6 mm FR4 Gerber ZIP (X2 headers, compressed, deterministic timestamps)
    gerber_files = {
        f"{name}.GKO": gerber_x2("Profile,NP", "Positive", gerber_outline_strokes(loops)),
        f"{name}.GTL": gerber_x2("Copper,L1,Top", "Positive", gerber_copper_regions(geom.copper_poly)),
        f"{name}.GBL": gerber_x2("Copper,L2,Bot", "Positive", gerber_copper_regions(geom.copper_poly)),
        f"{name}.GTS": gerber_x2("Soldermask,Top", "Negative", gerber_empty_mask()),
        f"{name}.GBS": gerber_x2("Soldermask,Bot", "Negative", gerber_empty_mask()),
        f"{name}.GTO": gerber_x2("Legend,Top", "Positive", gerber_silkscreen_layer(silk.top_polygons, silk.top_polylines)),
        f"{name}.GBO": gerber_x2("Legend,Bot", "Positive", gerber_silkscreen_layer(silk.bot_polygons, silk.bot_polylines)),
    }
    zip_path = out_dir / f"{name}-fr4-gerber.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for fname, text in gerber_files.items():
            zi = zipfile.ZipInfo(fname, date_time=(2026, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(zi, text.encode("ascii"))

    # 3. Full 1.60 mm visual STL
    full_solid = poly_to_manifold(geom.plate_poly, thickness_mm)
    visual_stl = out_dir / f"{name}-visual-1p6mm.stl"
    export_stl(full_solid, visual_stl)

    # 4. Complete 3-piece X2D physical fit-test witness kit (1.60 mm, zero clipped cutouts, >= 1.45 mm seam walls)
    clips = witness_clip_polygons()
    c_space = geom.plate_poly.intersection(clips["space_7u_full"])
    c_lshift = geom.plate_poly.intersection(clips["lshift_left_blocker"])
    c_enter = geom.plate_poly.intersection(clips["enter_right_edge"])
    assert c_space.geom_type == "Polygon" and c_lshift.geom_type == "Polygon" and c_enter.geom_type == "Polygon"

    # Arrange cleanly on X2D 256 x 256 bed with >= 8 mm inter-piece gap:
    #   Row 0: Space7U (134.4 x 44.2) at X=[0..134.4], Y=[0..44.2]
    #   Row 1: LShift (80.45 x 45.25) at X=[0..80.45], Y=[53..98.25]
    #          Enter  (62.50 x 39.05) at X=[89..151.5], Y=[53..92.05]
    s_space = poly_to_manifold(c_space, thickness_mm).translate([-80.0, 0.0, 0.0])
    s_lshift = poly_to_manifold(c_lshift, thickness_mm).translate([0.5, 53.0, 0.0])
    s_enter = poly_to_manifold(c_enter, thickness_mm).translate([-224.0 + 89.0, 53.0 - 43.25, 0.0])
    coupons = s_space + s_lshift + s_enter

    coupon_stl = out_dir / f"{name}-fit-coupon-1p6mm.stl"
    export_stl(coupons, coupon_stl)

    mesh_c = coupons.to_mesh()
    tm_c = trimesh.Trimesh(vertices=mesh_c.vert_properties[:, :3], faces=mesh_c.tri_verts, process=False)
    b0, b1 = tm_c.bounds
    tm_c.apply_translation([128.0 - (b0[0] + b1[0]) / 2.0, 128.0 - (b0[1] + b1[1]) / 2.0, -b0[2]])
    coupon_3mf = out_dir / f"{name}-fit-coupon-1p6mm.3mf"
    trimesh.Scene({"Maru60V21WitnessKit": tm_c}).export(str(coupon_3mf))

    return {
        "dxf_path": str(dxf_path),
        "gerber_zip_path": str(zip_path),
        "gerber_zip_bytes": zip_path.stat().st_size,
        "gerber_zip_sha256": hashlib.sha256(zip_path.read_bytes()).hexdigest(),
        "gerber_layers": sorted(gerber_files.keys()),
        "visual_stl_path": str(visual_stl),
        "fit_coupon_3mf_path": str(coupon_3mf),
        "fit_coupon_size_mm": [round(float(b1[0] - b0[0]), 1), round(float(b1[1] - b0[1]), 1), thickness_mm],
    }
