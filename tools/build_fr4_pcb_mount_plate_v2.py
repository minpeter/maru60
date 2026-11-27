"""Build, independently verify in staging, and atomically publish the Maru60 v2.1 FR4 Switch Plate.

Usage:
    uv run python tools/build_fr4_pcb_mount_plate_v2.py
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from plate_v2.export import export_all, witness_clip_polygons
from plate_v2.geometry import build_v2_plate_geometry
from plate_v2.silkscreen import build_silkscreen
from plate_v2.verify import verify_artifacts

OUT_DIR = ROOT / "models/fr4-hhkb-full-pcb-mount-v2-20261127"
NAME = "maru60-hhkb-pcb-mount-plate-v2"


def build_readme(report: dict[str, object], artifacts: dict[str, object]) -> str:
    sp = report["spacebar_7u"]
    st2 = report["stabilizers_2p25u"]
    cu = report["copper_readback"]
    sk = report["silkscreen_readback"]
    return f"""# Maru60 v2.1 HHKB PCB-Mount 1.6 mm FR4 Switch Plate

## Fabrication Target (JLCPCB)
- **Board:** 2-layer FR4, **1.6 mm** nominal thickness, **HASL (Lead-Free or Leaded)**.
- **Color Pairing (choose one):**
  - **Black Soldermask + White Silkscreen** *(Recommended — clean dark contrast under blue PLA top case)*
  - **White Soldermask + Black Silkscreen** *(JLCPCB requires Black silkscreen on White mask)*
- **Order Number Marking:** JLCPCB retired automatic order numbers in May 2026 (defaults to **no marking**); no `JLCJLCJLCJLC` token is present in `GBO`.
- **Required JLCPCB Order Remarks (copy-paste into Order Remarks):**
  > `Mechanical keyboard switch plate only — NO drill file (0 drilled holes). All 62 internal cutouts are non-plated milled slots on GKO. Please use a <= 1.0 mm routing bit to preserve R0.50 mm MX switch cutout corners and hold 14.00 mm MX cutouts as tightly as possible (+/-0.10 mm precision routing if available).`
- **Pre-Order Physical Gate:** Print `{Path(str(artifacts['fit_coupon_3mf_path'])).name}` (`{artifacts['fit_coupon_size_mm']}` mm, 3 witness pieces: full 7U spacebar + front-center gasket tab + 6 R4 switches, LShift + left blocker + left-front tab, Enter + right edge) on X2D with XY hole compensation, and verify against the physical `6095-trimode` PCB, Geon Designer PCB-mount stabilizers, switches, Monstargear HHKB foam, and silicone gasket caps before ordering.

## Key Geometry & Verified Metrics (`{report['status']}`)
- **Outer Profile:** Bit-identical to verified Maru60 `plate_gas` (`285.90 × 105.45 mm`, 6 gasket tabs, `0.0 mm³` LUBAN 32 mm ball-catch interference).
- **HHKB Layout:** 60 keys (`1u+1u` split backspace, `1.75u+1u` RShift, universal `18.77 mm` stepped+normal CapsLock, `7u` spacebar, no flex-cut), **both bottom-corner blocker holes closed solid** (`solid_fill_pct = {report['solid_fill_pct']}%`).
- **7U Spacebar (Separated PCB-Mount):** Standalone `14.00 × 14.00 mm` (`R0.50`) center switch + two independent `7.80 × 17.30 mm` (`Y = [-7.80, +9.50]`, `R0.55` exact arcs) stabilizer slots → **`{sp['solid_bridge_to_stabs_mm']} mm` solid FR4 bridges**, **`{sp['stabilizer_slots'][0]['front_rail_mm']} mm` front rail**, **`{sp['stabilizer_slots'][0]['min_web_to_neighbor_mm']} mm` R4 web**.
- **2.25U LShift & Enter:** Analytical 24-vertex exact bulged-arc H-bone cutout (flush `Y = ±7.00 mm` switch clip shelf, symmetric `7.80 × 18.00 mm` `Y = [-9.00, +9.00]` stab lobes, zero fragile teeth) → **`{st2['lshift_2p25u']['min_web_to_outer_mm']} / {st2['enter_2p25u']['min_web_to_outer_mm']} mm` outer webs**, **`{st2['lshift_2p25u']['min_web_to_neighbor_mm']} mm` neighbor web**.
- **Copper Pour:** Single contiguous 2-layer plane (`{cu['measured_min_pullback_mm']} mm` pullback, **`0.0 mm²` copper in gasket tabs** for thinner cap seating, `0` micro-segments).
- **Silkscreen (Board-Agnostic, Single Character Signature):** Front left blocker = single `minpeter` character mark (`13.2 mm`, filled `G36/G37` + eye cutouts); front right blocker = bold `MARU60 / H H K B`; spacebar bridges clean; mirrored back `GBO` = `USB-C ^` + `MARU60 / HHKB 7U` + `FR4 1.6MM / PCB-MOUNT` (`{sk['measured_min_ink_edge_clearance_mm']} mm` ink-to-edge clearance, `{sk['min_char_ink_gap_mm']} mm` min inter-glyph gap, zero `GTO` text inside visible keycap field, no `6095` lock-in).
- **Gerber ZIP:** `{Path(str(artifacts['gerber_zip_path'])).name}` (`{artifacts['gerber_zip_bytes']}` bytes, SHA-256 `{artifacts['gerber_zip_sha256']}`).
"""


def main() -> None:
    geom = build_v2_plate_geometry()
    silk = build_silkscreen(geom.plate_poly)
    clips = witness_clip_polygons()

    # Stage inside sibling directory on the SAME filesystem for clean directory-level swap after PASS!
    OUT_DIR.parent.mkdir(parents=True, exist_ok=True)
    stage_dir = Path(tempfile.mkdtemp(prefix=f".{OUT_DIR.name}.stage.", dir=OUT_DIR.parent))
    backup_dir: Path | None = None
    try:
        stage_artifacts = export_all(geom, silk, stage_dir, NAME, thickness_mm=1.60)
        report = verify_artifacts(
            zip_path=Path(str(stage_artifacts["gerber_zip_path"])),
            dxf_path=Path(str(stage_artifacts["dxf_path"])),
            silk_meta={"min_char_ink_gap_mm": silk.min_char_ink_gap_mm, "labels": silk.labels_meta},
            closed_blocker_boxes=geom.closed_blocker_boxes,
            witness_clips=clips,
        )
        assert report["status"] == "PASS"

        final_artifacts = dict(stage_artifacts)
        for k in ("dxf_path", "gerber_zip_path", "visual_stl_path", "fit_coupon_3mf_path"):
            final_artifacts[k] = str(OUT_DIR / Path(str(stage_artifacts[k])).name)
        report["artifacts"] = final_artifacts

        (stage_dir / "plate-v2-report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
        (stage_dir / "README.md").write_text(build_readme(report, final_artifacts))

        # Directory-level swap (backup old -> rename stage -> remove backup) so partial releases never occur
        if OUT_DIR.exists():
            backup_dir = Path(tempfile.mkdtemp(prefix=f".{OUT_DIR.name}.bak.", dir=OUT_DIR.parent))
            backup_dir.rmdir()
            OUT_DIR.rename(backup_dir)
        stage_dir.rename(OUT_DIR)
        if backup_dir is not None and backup_dir.exists():
            shutil.rmtree(backup_dir)
    except Exception:
        if stage_dir.exists():
            shutil.rmtree(stage_dir, ignore_errors=True)
        if backup_dir is not None and backup_dir.exists() and not OUT_DIR.exists():
            backup_dir.rename(OUT_DIR)
        raise

    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
