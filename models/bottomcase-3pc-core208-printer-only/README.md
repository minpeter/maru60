# Maru60 `3pc-Core208-PrinterOnly` Bottom Case — Print Files

100% 3D-printer-only drop-in bottom case for the Maru60 `v7.18` housing (`6095-trimode` / `LUBAN 32 mm` / `CANOT M2 OD3.5 × L3`). Zero extra hardware SKUs, zero glue, zero print supports (`0.0 g`), single flat Bambu Lab X2D plate (**11 parts**).

See [`docs/bottomcase-3pc-core208-printer-only.md`](../../docs/bottomcase-3pc-core208-printer-only.md) for the full design rationale, 4-step dry assembly guide, and caveats (**unprinted CAD** — print the expanded calibration coupon first).

## Files

| File | Purpose | Live X2D (`PLA Matte`) |
| --- | --- | --- |
| `maru60-bottomcase-3pc-coupon.3mf` | **Print first (10 parts)**: front seam pair (front rail spline + `35°` dovetail + Z-lock channel/window), rear seam pair (`1:14` Chigiri + rear rail spline), real `CANOT M2` insert lug, 3× Chigiri keys (`-` `+0.06`, `0` `+0.02`, `+` `-0.02`), 1× Z-lock key & 1× filler plug | **1.67 h** (100.0 min), **31.3 g**, `0.0 g` support, `0.0 mm` L2 overhang |
| `maru60-bottomcase-3pc-1plate.3mf` | **Full bottom case on 1 X2D plate (11 parts)**: `Core` (`208 mm`) + `CheekRight` + `CheekLeft` + 2× `0` & 2× `+` Chigiri keys + 2× Z-lock keys + 2× Z-lock plugs, all `0°` PEI grain parity | **7.39 h** (443.2 min), **214.2 g**, `0.0 g` support (`PET-CF`: 11.51 h, 208.1 g) |
| `maru60-bottomcase-3pc-chigiri-keys-pack.3mf` | Standalone replacement hardware pack: all 3 Chigiri grades (`-`, `0`, `+`) + 1× Z-lock key + 1× Z-lock plug | — |
| `maru60-bottomcase-3pc-core.3mf` | Standalone `Core` (`208.0 mm` center module) | — |
| `maru60-bottomcase-3pc-cheek-left.3mf` | Standalone `CheekLeft` (`X > +104 mm`, USB-C side) | — |
| `maru60-bottomcase-3pc-cheek-right.3mf` | Standalone `CheekRight` (`X < -104 mm`) | — |
| `verification.json` | Full `manifold3d` 6-DOF kinematics, Z-lock `-Z'` retention, exact dovetail normal clearance, Chigiri real wedging, CANOT 8-bore audit, non-stock overhang cap, `v7.18` compatibility & 3MF reload report (`ALL_PASSED`) | — |
| `manifest.json` | SHA-256 checksums and full parametric geometry specification | — |
| `slice-audit-*.json` | Live Bambu Studio X2D G-code audits (`1plate pla-matte`, `coupon pla-matte`, `1plate petcf`) with `CONFIG_BLOCK` parity, `1.0 mm` bridge/overhang audit, and input 3MF SHA-256 | — |

## Key X2D Slicer Settings

- Printer / Plate: `Bambu Lab X2D 0.4 nozzle`, `Textured PEI Plate`, single nozzle (`T0`), `enable_support = 0`
- Process: `0.16mm High Quality @BBL X2D` with `wall_loops = 5`, `top_shell_layers = 5`, `bottom_shell_layers = 5`, `sparse_infill_density = 20%`, **`sparse_infill_pattern = cubic`** (`CONFIG_BLOCK` verified), `infill_direction = 0`, `alignedrectilinear` solid layers, `xy_hole_compensation = 0.06`, `outer_only` `4 mm` brim, `M106 P2 S0` aux fan OFF.
- Do not rotate individual housing parts relative to each other — keeping all three parts at `0°` keeps Textured PEI grain and wall sheen matched across both seams.
