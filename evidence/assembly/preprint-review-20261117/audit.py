"""Read-only geometric review of the frozen final housing (no rebuild or printer I/O).

Run from the repository root: uv run python evidence/assembly/preprint-review-20261117/audit.py
Positive world Z moves the PCB downward into the bottom case. The gauges retain
the existing verifier's assumed dimensions; this does not establish real hardware fit.
"""
from pathlib import Path
import hashlib
import json
import subprocess
import zipfile

import manifold3d as md
import numpy as np
import trimesh

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
FINAL = ROOT / "rendering/final-6095-luban32-inserts-20261117"
PACKAGE = ROOT / "models/final-6095-luban32-inserts-20261117"
(OUT / "audit.json").unlink(missing_ok=True)


def read(path):
    return json.loads(path.read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def solid(mesh):
    return md.Manifold(md.Mesh64(np.asarray(mesh.vertices, dtype=np.float64),
                                np.asarray(mesh.faces, dtype=np.uint64)))


def box(x0, y0, x1, y1, z0, z1):
    return md.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def collision(a, b):
    return max(0.0, float((a ^ b).volume()))


def first_contact(gauge, obstacle, start, direction, maximum=5.0):
    """Bracket the first crossing from a free pose; 0.025 mm search then bisection.

    Volume tolerance is numerical, not an allowed manufacturing interference.
    """
    threshold = 1e-5
    assert collision(gauge.translate([0, 0, start]), obstacle) < threshold
    free = 0.0
    for blocked in np.arange(0.025, maximum + 0.001, 0.025):
        if collision(gauge.translate([0, 0, start + direction * blocked]), obstacle) > threshold:
            break
        free = float(blocked)
    else:
        return None
    for _ in range(16):
        mid = (free + blocked) / 2
        if collision(gauge.translate([0, 0, start + direction * mid]), obstacle) > threshold:
            blocked = mid
        else:
            free = mid
    return round((free + blocked) / 2, 5)


upper = read(FINAL / "geometry/topcase/draft-report.json")
lower = read(FINAL / "geometry/bottomcase/draft-report.json")
verification = read(FINAL / "geometry/bottomcase/verification.json")
manifest = read(FINAL / "package-verification.json")
files = []
for f in manifest["files"]:
    target = PACKAGE / f["file"]
    assert digest(target) == f["sha256"] == digest(ROOT / f["source"])
    with zipfile.ZipFile(target) as archive:
        fine = archive.read("Metadata/layer_config_ranges.xml").decode() if "Metadata/layer_config_ranges.xml" in archive.namelist() else None
        sliced = any(name.endswith(".gcode") for name in archive.namelist())
    mesh = trimesh.load_scene(target).to_geometry()
    assert mesh.is_watertight and mesh.is_winding_consistent and len(mesh.split()) == 1
    files.append({"file": f["file"], "sha256": digest(target), "has_gcode": sliced,
                  "fine_layer_metadata": fine, "closed_single_shell": True})

top_mesh = trimesh.load_scene(FINAL / "geometry/topcase/halves-world.3mf").to_geometry()
bottom_mesh = trimesh.util.concatenate([
    trimesh.load_mesh(FINAL / f"geometry/bottomcase/{name}-world.stl")
    for name in ("bottom-left", "bottom-right")])
top, bottom = solid(top_mesh), solid(bottom_mesh)
case = top + bottom

# Measure skin across the bore footprint, not just at its central axis. Starting
# just inside the blind bottom avoids the bore rim. Results are sampled extrema.
skin = []
for site in read(FINAL / "insert-sites.json"):
    down = site["part"] == "bottom"
    mesh = bottom_mesh if down else top_mesh
    direction = 1 if down else -1
    blind_z = 19.2 if down else 1.8
    xy = [(site["x"], site["y"])]
    for radius in (0.8, 1.59):
        for angle in np.linspace(0, 2 * np.pi, 96, endpoint=False):
            xy.append((site["x"] + radius * np.cos(angle), site["y"] + radius * np.sin(angle)))
    # Boolean-test a complete disk inside the blind floor. Point containment by
    # ray parity is unstable near triangulated coplanar faces of these exports.
    probe = md.Manifold.cylinder(0.02, 1.59, circular_segments=96).translate(
        [site["x"], site["y"], blind_z + (0.005 if down else -0.025)])
    assert float((probe - (bottom if down else top)).volume()) < 1e-7, site["name"]
    origins = np.asarray([[x, y, blind_z + direction * 0.01] for x, y in xy])
    directions = np.tile([0, 0, direction], (len(origins), 1))
    hits, rays, _ = mesh.ray.intersects_location(origins, directions, multiple_hits=False)
    assert len(set(rays)) == len(origins), site["name"]
    thickness = direction * (hits[:, 2] - blind_z)
    assert np.all(thickness > 0), site["name"]
    skin.append({"hole": site["name"], "sample_count": len(origins),
                 "sampled_skin_min_mm": round(float(min(thickness)), 5),
                 "sampled_skin_max_mm": round(float(max(thickness)), 5),
                 "insert_end_to_bore_bottom_mm": 0.2})

# Recreate the existing rectangular gauges independently of the generators.
geom = upper["geometry_mm"]
dx, dy = geom["plate_to_world_offset"]
sx = geom["plate_to_world_x_sign"]
def pw(x, y):
    return sx * (x + dx), y + dy

frame = read(ROOT / "spec/boards.json")["frames"]["pcb_to_plate"]
pcb_x0, pcb_y1 = frame["dx"], frame["y0"]
pcb_y0 = pcb_y1 - 94.6
usb_x = geom["usb_notch"]["x_world"]
(wx0, wy0), (wx1, wy1) = pw(pcb_x0 + 285, pcb_y0), pw(pcb_x0, pcb_y1)
usb_y0, usb_y1 = pcb_y1 - 7.4 + dy, pcb_y1 + 0.6 + dy
zpcb = upper["calibrated_z_stack_mm"]["Z_seated_gasket_plate_top"] + 5.0
pcb = box(wx0, wy0, wx1, wy1, zpcb, zpcb + 1.6)
pcb += box(wx0 + 1, wy0 + 1, wx1 - 1, wy1 - 1, zpcb, zpcb + 3.6)
usb = box(usb_x - 4.5, usb_y0, usb_x + 4.5, usb_y1, zpcb + 1.6, zpcb + 4.86)
zc = zpcb + 1.6 + 1.63
plug = box(usb_x - 12.35 / 2, usb_y1, usb_x + 12.35 / 2, 240, zc - 3.25, zc + 3.25)
seated = verification["gasket"]["symmetric_seated_plate_shift_mm"]
poses = []
for shift in (-0.5, -0.25, 0, seated, 0.8, 1.0, 1.25, 1.5, 2.0, 3.0):
    poses.append({"shift_from_legacy_reference_mm": shift,
                  "shift_from_symmetric_seated_mm": round(shift - seated, 4),
                  "plug_vs_case_mm3": round(collision(plug.translate([0, 0, shift]), case), 6),
                  "usb_body_vs_bottom_mm3": round(collision(usb.translate([0, 0, shift]), bottom), 6),
                  "pcb_envelope_vs_bottom_mm3": round(collision(pcb.translate([0, 0, shift]), bottom), 6)})
contacts = {}
for name, gauge, obstacle in (("plug_vs_case", plug, case), ("usb_body_vs_bottom", usb, bottom),
                              ("pcb_envelope_vs_bottom", pcb, bottom)):
    contacts[name] = {"upward_from_symmetric_seated_mm": first_contact(gauge, obstacle, seated, -1),
                      "downward_from_symmetric_seated_mm": first_contact(gauge, obstacle, seated, 1)}

# Sensitivity example only: 0.20 mm larger in each X/Z direction, not a printer
# tolerance specification or actual cable measurement.
inflated = box(usb_x - 12.35 / 2 - 0.2, usb_y1, usb_x + 12.35 / 2 + 0.2, 240,
               zc - 3.25 - 0.2, zc + 3.25 + 0.2)
inflated_contacts = {"upward_from_symmetric_seated_mm": first_contact(inflated, case, seated, -1),
                     "downward_from_symmetric_seated_mm": first_contact(inflated, case, seated, 1)}

# Scale sensitivity is not a forecast of PETG shrinkage. It shows how small a
# relative dimensional change can consume the assembled XY fit allowance.
center = (bottom_mesh.bounds[0] + bottom_mesh.bounds[1]) / 2
xy_scale = []
for factor in (1.0, 1.001, 1.002, 1.003):
    scaled = bottom.translate([-center[0], -center[1], 0]).scale([factor, factor, 1]).translate([center[0], center[1], 0])
    xy_scale.append({"lower_relative_xy_scale": factor,
                     "case_overlap_mm3": round(collision(scaled, top), 6)})

inputs = [FINAL / "geometry/topcase/halves-world.3mf", FINAL / "geometry/topcase/draft-report.json",
          FINAL / "geometry/bottomcase/draft-report.json", FINAL / "geometry/bottomcase/verification.json",
          FINAL / "geometry/bottomcase/bottom-left-world.stl", FINAL / "geometry/bottomcase/bottom-right-world.stl",
          FINAL / "package-verification.json", FINAL / "insert-sites.json", ROOT / "spec/boards.json"]
result = {
    "reviewed_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
    "inputs_sha256": {str(p.relative_to(ROOT)): digest(p) for p in inputs},
    "script_sha256": digest(Path(__file__)),
    "scope": "Nominal geometry audit only; no thermal, force, shrinkage, slicing, or physical certification.",
    "owner_confirmed": {"coupon_inserts_installed": False, "coupon_catches_screwed_down": False,
                        "final_top_material": "PLA", "final_bottom_material": "PETG"},
    "packaged_files": files,
    "insert_skin": skin,
    "lower_relative_xy_scale_sensitivity": xy_scale,
    "usb_gauges": {"legacy_pcb_top_zp_mm": zpcb, "symmetric_seated_shift_mm": seated,
                   "plug_width_height_mm": [12.35, 6.5], "poses": poses, "first_contacts": contacts,
                   "plug_inflated_0p2_each_side_first_contacts": inflated_contacts,
                   "old_report_caveat": "0.08 is obtained from a bridge clipped at Z=12.4, not a minimum separation. 0.39 uses the general cavity floor and ignores the deeper local USB pocket."},
}
(OUT / "audit.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps({"files_verified": len(files), "insert_skin": skin, "usb_contacts": contacts,
                  "usb_inflated_contacts": inflated_contacts}, indent=2))
