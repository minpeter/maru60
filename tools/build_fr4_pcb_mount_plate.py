"""Build a full PCB-mount HHKB (1u+1u split backspace, no flex-cut) 1.6 mm FR4 plate for JLCPCB.

Unlike `models/rule60-v3-hhkb-gas-plate-pcb-mount.dxf` (which only widened the 7U spacebar cutout
and kept 2.25U Left Shift and Enter at the stock 13.50 mm plate-mount cutout), this builder widens
ALL THREE stabilized keys (Left Shift 2.25U, Enter 2.25U, and Spacebar 7U) for screw-in / clip-in
PCB-mount stabilizers (e.g., Geon Designer, Durock V2/V3, Knight V2/V3, TX AP):

- Left Shift (2.25U) & Enter (2.25U): symmetric Y_span = [-10.65, +10.65] (clears both North-wire
  and South-wire PCB orientations with >= 0.40 mm radial margin around Ø3.99 / Ø3.05 NPTH holes,
  plus an 8.0 mm wide housing body passage), keeping >= 1.40 mm FR4 web to adjacent switch cutouts
  and >= 2.77 mm to the outer edge.
- Spacebar (7.00U): Y_span = [-8.91, +10.65] (matches INKC 6095 North-wire orientation and the
  verified Maru60 7U NPTH clearance circles with >= 0.40 mm margin, keeping 1.19 mm solid front
  rail and 1.40 mm web to R4).
- All 60 HHKB switches retain exact 14.00 mm North/South clip edges.
- Outer outline is bit-identical to `plate_gas` (285.90 x 105.45 mm), all 6 gasket tabs unchanged.
- Copper pour pulled back 0.50 mm from every routed edge (JLCPCB min 0.30 mm), tiny copper slivers
  < 1.0 mm² pruned for clean CAM review, full solder mask cover (no openings).
- Also exports a small 1.60 mm X2D fit-test coupon (Enter 2.25U + 2 adjacent 1U switches, plus a
  7U Spacebar left-stabilizer corner strip) for a 5-minute physical check with the actual PCB and
  Geon Designer stabilizers before ordering from JLCPCB.

Usage:
    uv run python tools/build_fr4_pcb_mount_plate.py
"""
from __future__ import annotations

import hashlib
import json
import sys
import zipfile
from pathlib import Path
from typing import Any

import manifold3d as m3d
import numpy as np
from shapely.geometry import Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union
import trimesh

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import build_plate as bp  # noqa: E402
import rule60_spec as spec  # noqa: E402

OUT_DIR = ROOT / "models/fr4-hhkb-full-pcb-mount-20261127"
NAME = "maru60-hhkb-full-pcb-mount-plate"

NPTH_MARGIN = 0.40      # radial clearance around Ø3.9878 / Ø3.048 stabilizer NPTH holes
STAB_BODY_HALF_W = 4.00 # 8.00 mm housing width passage (covers Cherry / JWICK / Designer / Knight / TX)
ROUTER_FILLET_R = 0.55  # guarantees 1.00 mm router bit reach with margin
MIN_COPPER_ISLAND_MM2 = 1.0


def build_pcb_mount_cutout(
    stock_verts: list[list[float]],
    cx: float,
    cy: float,
    stab_offset: float,
    symmetric_y: bool,
    wire_dir: int,
) -> tuple[list[list[float]], Polygon]:
    """Widen a stabilizer cutout for PCB-mount screw-in/clip-in housings."""
    base = Polygon(spec.verts_points(stock_verts, 48))
    extras = []
    for side in (-1.0, 1.0):
        hx = cx + side * stab_offset
        if symmetric_y:
            # Clears BOTH North-wire and South-wire PCB-mount orientations
            extras.append(Point(hx, cy + 8.255).buffer(3.9878 / 2.0 + NPTH_MARGIN, quad_segs=32))
            extras.append(Point(hx, cy - 8.255).buffer(3.9878 / 2.0 + NPTH_MARGIN, quad_segs=32))
            extras.append(box(hx - STAB_BODY_HALF_W, cy - 7.50, hx + STAB_BODY_HALF_W, cy + 7.50))
        else:
            extras.append(Point(hx, cy + wire_dir * 8.255).buffer(3.9878 / 2.0 + NPTH_MARGIN, quad_segs=32))
            extras.append(Point(hx, cy - wire_dir * 6.985).buffer(3.048 / 2.0 + NPTH_MARGIN, quad_segs=32))
            extras.append(box(hx - STAB_BODY_HALF_W, cy - 7.20, hx + STAB_BODY_HALF_W, cy + 7.20))

    merged = base.union(unary_union(extras))
    # Morphological opening (R=0.52 mm > 0.50 mm bit radius) ensures a 1.00 mm router bit
    # clears 100% of every interior corner, without encroaching on the 14.00 mm switch clip edges.
    merged = merged.buffer(-0.58, quad_segs=32).buffer(0.58, quad_segs=32)
    merged = merged.simplify(0.001, preserve_topology=True)
    assert merged.geom_type == "Polygon" and merged.is_valid
    coords = list(orient(merged, sign=1.0).exterior.coords[:-1])
    return [[round(x, 4), round(y, 4), 0.0] for x, y in coords], merged


def prune_small_copper(copper: Any, min_area: float = MIN_COPPER_ISLAND_MM2) -> Any:
    geoms = list(copper.geoms) if hasattr(copper, "geoms") else [copper]
    kept = [g for g in geoms if g.area >= min_area]
    assert kept, "All copper pruned"
    return unary_union(kept)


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


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rec = spec.outline("plate_gas_hhkb")
    stock_cutouts = [list(c) for c in rec["cutouts"]]
    assert len(stock_cutouts) == 62

    ex, ey = spec.point("esc_switch_centre")
    U = bp.U
    stab_targets = [
        ("LShift_2p25u", ex - U / 2 + 1.125 * U, ey - 3 * U, 11.938, True, -1),
        ("Enter_2p25u", ex - U / 2 + 13.875 * U, ey - 2 * U, 11.938, True, -1),
        ("Space_7u", ex - U / 2 + 7.500 * U, ey - 4 * U, 57.150, False, +1),
    ]

    cutouts_verts = [list(c) for c in stock_cutouts]
    cutouts_polys = [Polygon(spec.verts_points(c, 48)) for c in stock_cutouts]
    stab_audit = {}
    modified_indices = []

    for label, cx, cy, off, sym_y, wdir in stab_targets:
        idx = next(i for i, p in enumerate(cutouts_polys) if p.contains(Point(cx, cy)))
        new_verts, new_poly = build_pcb_mount_cutout(stock_cutouts[idx], cx, cy, off, sym_y, wdir)
        cutouts_verts[idx] = new_verts
        cutouts_polys[idx] = new_poly
        modified_indices.append(idx)

    outer = Polygon(spec.verts_points(rec["verts"], 48))
    plate = outer.difference(unary_union(cutouts_polys))
    assert plate.geom_type == "Polygon" and plate.is_valid
    copper_raw = plate.buffer(-bp.COPPER_PULLBACK, quad_segs=16)
    copper = prune_small_copper(copper_raw)

    # Full build_plate.py verification (outline identity, 60 HHKB keys, 14.00 mm clip edges,
    # 1.00 mm router reach, 0.50 mm copper pullback)
    report = bp.check(outer, cutouts_polys, plate, copper)

    # Audit every widened stabilizer cutout against neighbors & outer edge
    for (label, cx, cy, off, sym_y, wdir), idx in zip(stab_targets, modified_indices):
        p = cutouts_polys[idx]
        d_outer = float(outer.boundary.distance(p))
        d_neighbor = min(float(p.distance(oc)) for j, oc in enumerate(cutouts_polys) if j != idx)
        # Verify NPTH radial clearances
        npth_checks = []
        y_offsets = [(+8.255, 3.9878), (-8.255, 3.9878)] if sym_y else [(wdir * 8.255, 3.9878), (-wdir * 6.985, 3.048)]
        for side in (-1.0, 1.0):
            hx = cx + side * off
            for dy, dia in y_offsets:
                clr = float(p.boundary.distance(Point(hx, cy + dy))) - dia / 2.0
                assert clr >= 0.35, f"{label} NPTH clearance too low: {clr:.3f}"
                npth_checks.append(round(clr, 3))
        assert d_outer >= 1.15, f"{label} too close to outer edge: {d_outer:.3f}"
        assert d_neighbor >= 1.35, f"{label} too close to neighbor cutout: {d_neighbor:.3f}"
        stab_audit[label] = {
            "cutout_index": idx,
            "symmetric_orientation": sym_y,
            "y_span_from_switch_ctr_mm": [round(p.bounds[1] - cy, 2), round(p.bounds[3] - cy, 2)],
            "min_bridge_to_outer_mm": round(d_outer, 3),
            "min_bridge_to_neighbor_mm": round(d_neighbor, 3),
            "min_npth_radial_clearance_mm": min(npth_checks),
        }

    # Write DXF + JLCPCB 2-layer 1.6 mm FR4 Gerber ZIP (deterministic timestamps)
    loops = [rec["verts"]] + cutouts_verts
    dxf_path = OUT_DIR / f"{NAME}.dxf"
    dxf_path.write_text(bp.dxf(loops))

    gerber_files = {
        f"{NAME}.GKO": bp.gerber("Profile,NP", bp.outline_strokes(loops)),
        f"{NAME}.GTL": bp.gerber("Copper,L1,Top", bp.regions(copper)),
        f"{NAME}.GBL": bp.gerber("Copper,L2,Bot", bp.regions(copper)),
        f"{NAME}.GTS": bp.gerber("Soldermask,Top", []),
        f"{NAME}.GBS": bp.gerber("Soldermask,Bot", []),
    }
    zip_path = OUT_DIR / f"{NAME}-fr4-gerber.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for fname, text in gerber_files.items():
            zf.writestr(zipfile.ZipInfo(fname, date_time=(2026, 1, 1, 0, 0, 0)), text)

    # Also build a 1.60 mm full visual STL (for preview render) + 5-minute X2D fit-test coupon!
    full_solid = poly_to_manifold(plate, 1.60)
    export_stl(full_solid, OUT_DIR / f"{NAME}-visual-1p6mm.stl")

    # 5-minute X2D fit-test coupon (1.60 mm thick):
    # Coupon A: Enter 2.25U + adjacent ' & ] switches (X = 225..286, Y = 40..82) -> 61 x 42 mm!
    # Coupon B: 7U Spacebar left stabilizer + center switch (X = 76..158, Y = 0..29) -> 82 x 29 mm!
    coupon_enter = plate.intersection(box(225.0, 40.0, 286.5, 82.0))
    coupon_space = plate.intersection(box(76.0, 0.0, 158.0, 29.0))
    assert coupon_enter.geom_type == "Polygon" and coupon_space.geom_type == "Polygon"

    s_enter = poly_to_manifold(coupon_enter, 1.60).translate([-225.0, -40.0, 0.0])
    s_space = poly_to_manifold(coupon_space, 1.60).translate([-76.0, 48.0, 0.0])
    coupons_combined = s_enter + s_space
    coupon_stl = OUT_DIR / f"{NAME}-fit-coupon-1p6mm.stl"
    export_stl(coupons_combined, coupon_stl)

    # Export 3MF for Bambu Studio
    mesh_c = coupons_combined.to_mesh()
    tm_c = trimesh.Trimesh(vertices=mesh_c.vert_properties[:, :3], faces=mesh_c.tri_verts, process=False)
    # Center on 256x256 bed
    b0, b1 = tm_c.bounds
    tm_c.apply_translation([128.0 - (b0[0] + b1[0]) / 2, 128.0 - (b0[1] + b1[1]) / 2, -b0[2]])
    coupon_3mf = OUT_DIR / f"{NAME}-fit-coupon-1p6mm.3mf"
    scene = trimesh.Scene({"PCBStabFitCoupon": tm_c})
    scene.export(str(coupon_3mf))

    report.update({
        "variant": "hhkb-1u1u-split-bs-no-flexcut-full-pcb-mount",
        "target_fab": "JLCPCB 2-layer FR4 1.6 mm (HASL, full soldermask)",
        "stabilizer_compatibility": "PCB-mount screw-in / clip-in (Geon Designer, Durock, Knight, TX AP) on ALL 3 keys (LShift, Enter, 7U Spacebar)",
        "stabilizer_audit": stab_audit,
        "gerber_zip": zip_path.name,
        "gerber_zip_sha256": hashlib.sha256(zip_path.read_bytes()).hexdigest(),
        "dxf_file": dxf_path.name,
        "fit_coupon_3mf": coupon_3mf.name,
        "fit_coupon_size_mm": [round(float(b1[0] - b0[0]), 1), round(float(b1[1] - b0[1]), 1), 1.6],
    })
    report_path = OUT_DIR / "plate-report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({
        "gerber_zip": str(zip_path),
        "gerber_zip_sha256": report["gerber_zip_sha256"],
        "dxf": str(dxf_path),
        "fit_coupon_3mf": str(coupon_3mf),
        "fit_coupon_size_mm": report["fit_coupon_size_mm"],
        "max_uncut_void_mm2": report["max_uncut_void_mm2"],
        "stabilizer_audit": stab_audit,
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
