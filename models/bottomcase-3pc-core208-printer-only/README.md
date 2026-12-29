# Maru60 `3pc-Core208-PrinterOnly` Bottom Case — Print Files

100% 3D-printer-only drop-in bottom case for the Maru60 `v7.18` housing (`6095-trimode` / `LUBAN 32 mm` / `CANOT M2 OD3.5 × L3`; **no battery bay, no underside weight-plate recess**). Zero extra hardware SKUs, zero glue, zero print supports (`0.0 g`), single flat Bambu Lab X2D plate (**13 parts**).

See [`docs/bottomcase-3pc-core208-printer-only.md`](../../docs/bottomcase-3pc-core208-printer-only.md) for the full design rationale, 4-step dry assembly guide, and caveats (**unprinted CAD** — print the expanded 12-part calibration coupon first).

## Files

| File | Purpose | Live X2D (`PLA Matte`) |
| --- | --- | --- |
| `maru60-bottomcase-3pc-coupon.3mf` | **Print first (12 parts)**: front+mid seam pair (`Y_w = 82..149 mm`: front rail spline + **BOTH front `108` & mid `138` `35°` dovetails** + solid `1.64 mm` `45°` Z-lock channel & `1:12` entry window), rear seam pair (`1:14` inward-pulling Chigiri + rear rail spline + **Layer 126 straight-X corbelled USB-C roof & chamfered lip**), real `CANOT M2` insert lug, **3× Chigiri keys (`-`, `0`, `+`)**, 1× Z-lock key (with top grip notches) & **3× Z-lock filler plugs (`-`, `0`, `+`)** | **2.21 h** (132.8 min), **44.9 g**, `0.0 g` support, `0.0 mm` L2-over-brim, `0` opposing seams, `0` aux fan ON cmds, `1×` CANOT ID `3.193–3.210 mm` |
| `maru60-bottomcase-3pc-1plate.3mf` | **Full bottom case on 1 X2D plate (13 parts)**: `Core` (`208 mm`) + `CheekRight` + `CheekLeft` + 2× `0` & 2× `+` Chigiri keys + 2× Z-lock keys + 2× `0` & 2× `+` Z-lock plugs, all `0°` PEI grain parity | **7.26 h** (435.4 min), **205.2 g**, `0.0 g` support, `0.0 mm` L2-over-brim, `0` opposing seams, `0` aux fan ON cmds, `8×` CANOT ID `3.193–3.210 mm` (`PET-CF`: **11.38 h**, **199.4 g**) |
| `maru60-bottomcase-3pc-chigiri-keys-pack.3mf` | Standalone replacement hardware pack (**7 parts**): all 3 Chigiri grades (`-`, `0`, `+`) + 1× Z-lock key + all 3 Z-lock plug grades (`-`, `0`, `+`) | — |
| `maru60-bottomcase-3pc-core.3mf` | Standalone `Core` (`208.0 mm` center module) | — |
| `maru60-bottomcase-3pc-cheek-left.3mf` | Standalone `CheekLeft` (`X > +104 mm`, USB-C side) | — |
| `maru60-bottomcase-3pc-cheek-right.3mf` | Standalone `CheekRight` (`X < -104 mm`) | — |
| `verification.json` | Full `manifold3d` 6-DOF kinematics, Z-lock `-Z'` retention, exact dovetail normal clearance, `100%` inward X-pull Chigiri proof, full-Z zero-sliver spline audit, CANOT 8-bore audit, `0.0 mm²` L2 base-land proof, `v7.18` compatibility & 3MF reload report (`ALL_PASSED`) | — |
| `manifest.json` | SHA-256 checksums and full parametric geometry specification | — |
| `slice-audit-*.json` | Live Bambu Studio X2D G-code audits (`1plate pla-matte`, `coupon pla-matte`, `1plate petcf`) with `CONFIG_BLOCK` parity, Shapely bead-level L2-over-brim check, `0.5 mm` per-segment & continuous-path unsupported span audit, distinct XY-clustered CANOT bore counts, 1plate+coupon Z-seam audit, Core+Cheek Z-lock solid floor check, `0` aux fan ON command check, and input 3MF SHA-256 | — |

## Key X2D Slicer Settings

- Printer / Plate: `Bambu Lab X2D 0.4 nozzle`, `Textured PEI Plate`, single nozzle (`T0`), `enable_support = 0`
- Process: `0.16mm High Quality @BBL X2D` with `wall_loops = 5`, `top_shell_layers = 5`, `bottom_shell_layers = 5`, `sparse_infill_density = 20%`, **`sparse_infill_pattern = cubic`** (`CONFIG_BLOCK` verified), `infill_direction = 0`, `alignedrectilinear` solid layers, **`bridge_angle = 0`**, **`top_one_wall_type = not apply`** (straight pillar-to-pillar L126 USB-C roof bridge, zero mid-air U-turns), **`xy_hole_compensation = 0`** (true `3.193–3.210 mm` CANOT G-code ID), **`elefant_foot_compensation = 0.10`** (`< brim_object_gap = 0.14` → `0.0 mm` L2-over-brim overlap), `outer_only` `4 mm` brim, `first_x_layer_fan_speed = 0` + `additional_cooling_fan_speed = 0` + `M106 P2 S0` (**`0` aux fan ON commands**).
- Deburr outer brim cleanly off the small keys and filler plugs before test fitting; do not rotate individual housing parts relative to each other so Textured PEI grain and wall sheen stay matched across both seams.
