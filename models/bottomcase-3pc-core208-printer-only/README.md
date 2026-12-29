# Maru60 `3pc-Core208-PrinterOnly` Bottom Case — Print Files

100% 3D-printer-only drop-in bottom case for the Maru60 `v7.18` housing (`6095-trimode` / `LUBAN 32 mm` / `CANOT M2 OD3.5 × L3`). Zero extra hardware SKUs, zero glue, zero print supports (`0.0 g`), single flat Bambu Lab X2D plate.

See [`docs/bottomcase-3pc-core208-printer-only.md`](../../docs/bottomcase-3pc-core208-printer-only.md) for the full design rationale, assembly guide, and caveats (**unprinted CAD** — print the calibration coupon first).

## Files

| File | Purpose | Live X2D (`PLA Matte`) |
| --- | --- | --- |
| `maru60-bottomcase-3pc-coupon.3mf` | **Print first**: exact `X = +104` seam crop (`CouponCore + CouponCheek`) + all 3 debossed Chigiri wedge keys (`-` `0.18 mm`, `0` `0.12 mm`, `+` `0.06 mm`) | **1.05 h** (62.7 min), **19.7 g**, `0.0 g` support |
| `maru60-bottomcase-3pc-1plate.3mf` | **Full bottom case on 1 X2D plate**: `Core` (`208 mm`) + `CheekRight` + `CheekLeft` + 2× `0` (Nominal) + 2× `+` (Tight) keys, all `0°` PEI grain parity | **7.17 h** (430.2 min), **210.0 g**, `0.0 g` support (`PET-CF`: 11.17 h, 204.0 g) |
| `maru60-bottomcase-3pc-chigiri-keys-pack.3mf` | Standalone replacement pack of all 3 Chigiri key grades (`-`, `0`, `+`) | — |
| `maru60-bottomcase-3pc-core.3mf` | Standalone `Core` (`208.0 mm` center module) | — |
| `maru60-bottomcase-3pc-cheek-left.3mf` | Standalone `CheekLeft` (`X > +104 mm`, USB-C side) | — |
| `maru60-bottomcase-3pc-cheek-right.3mf` | Standalone `CheekRight` (`X < -104 mm`) | — |
| `verification.json` | Full `manifold3d` collision, swept `-Z'` kinematics, `v7.18` compatibility, 5-foot bumpon & 3MF reload report (`ALL_PASSED`) | — |
| `manifest.json` | SHA-256 checksums and full parametric geometry specification | — |
| `slice-audit-*.json` | Live Bambu Studio X2D G-code audits (`1plate pla-matte`, `coupon pla-matte`, `1plate petcf`) | — |

## Key X2D Slicer Settings

- Printer / Plate: `Bambu Lab X2D 0.4 nozzle`, `Textured PEI Plate`, single nozzle (`T0`), `enable_support = 0`
- Process: `0.16mm High Quality @BBL X2D` with `wall_loops = 5`, `top_shell_layers = 5`, `bottom_shell_layers = 5`, `sparse_infill_density = 20%`, `sparse_infill_pattern = rectilinear`, `infill_direction = 0`, `alignedrectilinear` solid layers, `xy_hole_compensation = 0.06`, `outer_only` `4 mm` brim, `M106 P2 S0` aux fan OFF.
- Do not rotate individual housing parts relative to each other — keeping all three parts at `0°` keeps Textured PEI grain and wall sheen matched across both seams.
