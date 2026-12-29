# Maru60 `3pc-Core208-PrinterOnly` Bottom Case

A **100% 3D-printer-only** drop-in bottom case for the Maru60 `v7.18` housing (`6095-trimode` PCB, `LUBAN 32 mm` ball catches, `CANOT M2 OD3.5 × L3` heat-set inserts).

It eliminates **all extra steel bars, extra screws/nuts, glue, and print supports**, printing all 11 parts (3 housing modules + 4 Chigiri wedge keys + 2 Z-lock keys + 2 Z-lock filler plugs) flat on **one Bambu Lab X2D `256 × 256 mm` Textured PEI plate** in a single `T0` nozzle run.

> **Physical status**: **Unprinted CAD.** Exact `manifold3d` boolean verification, full 6-DOF assembly kinematics, positive `-Z'` cheek retention, `v7.18` drop-in compatibility checks, CANOT 8-bore audits, and live Bambu Studio X2D G-code `CONFIG_BLOCK` audits all pass, but physical fit, typing feel, and long-term preload retention have **not** been tested on a printed unit yet. Always print the expanded calibration coupon first.

## Why 3-Piece `Core208` Instead of 2-Piece Center-Split

| Design trade-off | `v7.18` 2-piece center split | `3pc-Core208-PrinterOnly` |
| --- | --- | --- |
| Seam position | Near midspan (`X = 0` / high spacebar bending moment) | **`X = ±104.0 mm`** (`208.0 mm` monolithic core + two `42.2 mm` end-cheeks) |
| Top-case seam stagger | Close to top-case seams (`X = -2.9 / +28.0 mm`) | Staggered **`76–101 mm`** away from top-case seams |
| `LUBAN 32 mm` ball catches | Split across halves | All 4 catches stay inside the single monolithic `core` (`\|X\| ≤ 69.85 mm`) |
| Extra purchased hardware | Optional weight plate / fasteners | **0 extra SKUs** (reuses only existing `v7.18` parts) |
| Glue / supports | Glue or support on USB bridge | **0 g glue, 0.0 g support** (`47°/48.5°` tray-hugging skirt chamfer; `0.0 mm` L2 overhang) |
| X2D bed layout | 1–2 plates | **1 flat plate** (**11 parts**: `Core + 2 Cheeks + 4 Chigiri + 2 Z-Lock + 2 Plugs`, `0°` grain parity) |

## Hardware Required (Zero Extra SKUs)

Only the parts already owned for a `v7.18` Maru60 build:

- Existing `v7.18` top case (`6095-trimode` / `LUBAN 32 mm` / `CANOT` inserts)
- `6095-trimode` PCB + gasket plate + 12 silicone gasket caps
- 4× `LUBAN 32 mm` ball catches + 8× `CANOT M2 OD3.5 × L3` inserts & M2 screws
- `3M SJ5012` Ø12.7 mm silicone bumpons: 4 corners (plus optional 5th center pocket, **left empty by default**)

## Joinery & Structural Features

### 1. Positive 6-DOF Dry Printed Interlock at `X = ±104.0 mm`

Each seam carries six cooperating printed features that lock the end-cheeks positively along all 6 degrees of freedom (`±X`, `±Y`, `±Z'`, roll/pitch/yaw — reducing front-seam yaw play to `0.033 mm`) with zero overhangs steeper than `45°` outside stock bumpons & USB-C:

1. **Front blind-underside `35°` ramped sliding dovetail** (`Y_w = 108.0 mm`, `3.0 mm` projection, `R0.50` head fillets, exact `0.100 mm` uniform Euclidean normal clearance, continuous `46.4°` ramp with `0.097 mm` normal ramp gap above `0.80 mm` unbroken PEI floor).
2. **Mid blind-underside `35°` ramped sliding dovetail** (`Y_w = 138.0 mm`, `4.5 mm` projection, `R0.50` head fillets, exact `0.100 mm` uniform Euclidean normal clearance, `0.80 mm` unbroken PEI floor).
3. **Front & rear rail vertical alignment splines** (`Y_p = -89.4..-86.6 mm` and `-192.8..-189.6 mm`, `47.2°` self-supporting ramps, `2.4 mm` projection, `0.12 mm` clearance — positively locking both rails against `±Y` shear and clearing the nearest gasket cap by `2.53 mm`).
4. **X-sliding `45°` trapezoidal Z-lock key + `1:16` tapered retention filler plug** at `Y_w = 122.3 mm`:
   - `18.0 mm` trapezoidal key (`10.8 mm` bottom / `5.2 mm` top, `Z' = 2.40..5.20 mm` above `2.28 mm` unbroken PEI floor, `0.12 mm` normal clearance on `45°` slopes) drops into a core entry window (`|X| ∈ [76.6..95.0]`) and slides outward across `|X| = 104.0` (`9.0 mm` core + `9.0 mm` cheek).
   - A `1:16` tapered drop-in filler plug (`|X| ∈ [76.85..94.80]`, `Z' = 2.40..5.40 mm`, top pry bevel) fills the vacated entry window so the Z-lock key cannot back out.
   - **Positively locks both cheeks in `-Z'`** (`13.70 mm³` engagement at `-0.50 mm`) against gasket-cap downward push and lifting the keyboard by the top case, with `0.0 mm²` `<45°` overhangs.
5. **Tapered `1:14` (`4.09°`) `45°`-shouldered Chigiri butterfly wedge key** at `Y_w = 167.0 mm`:
   - Sits above a `1.40 mm` unbroken PEI floor (`1.60 mm` stroke reserve below `Z'_ref = 3.00 mm`, closing `0.114 mm/wall` before bottoming; clears `PCB + 0.8 mm` by `≥ 2.22 mm` even on the tightest `+` grade, and clears `6095-trimode` USB-C by `2.75 mm` in X and `4.84 mm` in Y).
   - Three debossed clearance grades (all three wedge solidly against the pocket walls well before hitting the `1.40 mm` floor):
     - **`-` (Loose)**: `+0.06 mm` @ ref → wall contact at `-0.84 mm` drop (`0.76 mm` reserve)
     - **`0` (Nominal)**: `+0.02 mm` @ ref → wall contact at `-0.28 mm` drop (`1.32 mm` reserve)
     - **`+` (Tight)**: `-0.02 mm` @ ref → wall contact at `+0.28 mm` proud (`1.88 mm` reserve)

Because dovetail pockets stop `0.80 mm` above the bed, Chigiri stops `1.40 mm` above the bed, and Z-lock stops `2.28 mm` above the bed, the underside shows **zero screw holes and zero joinery cutouts** — only two straight hairline seams on a uniform Textured PEI surface.

### 2. Optional 5th Center Touch-Stop Bumpon (`1.80 mm` Deep — Leave Empty by Default)

- 4 corner pockets at `(±130.0, 96.15)` and `(±130.0, 170.76)`: `Ø13.6 × 1.50 mm` (`2.00 mm` protrusion, coplanar with the `v7.18` wrist-rest bumpons).
- 5th center pocket at `(0.0, 96.15)` under the spacebar row: `Ø13.6 × 1.80 mm` (**`+0.30 mm` nominal / `0.32 mm` = 2 layers at `0.16 mm` layer height**, leaving `1.087 mm` minimum solid floor above the front edge).
- **Default recommendation**: **leave the center pocket empty** so the keyboard rests cleanly on its 4 corners with zero rocking risk across print/bumpon tolerances; install a 5th `3M SJ5012` only if you notice center flex under heavy spacebar typing.

## Recommended Print Order & Live X2D Slice Audits

All published 3MFs were sliced and G-code audited live via stock-first Bambu Studio CLI (`Bambu Lab X2D 0.4 nozzle`, `0.16mm High Quality @BBL X2D`, `5` walls, `5/5` symmetric top/bottom shells, `20%` **`cubic`** sparse infill, `0°` `alignedrectilinear` solid skins, `4 mm` `outer_only` brim, `enable_support = 0`, `M106 P2 S0` aux fan OFF; all settings verified directly against `Metadata/plate_1.gcode`'s `; CONFIG_BLOCK_START`):

| Step | Published 3MF | Filament recipe | Live time | Weight | Support | Toolchanges | Max ext. bridge / ovh wall | L2 ovh / L1 ov |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| **1. Calibrate first** | [`maru60-bottomcase-3pc-coupon.3mf`](../models/bottomcase-3pc-core208-printer-only/maru60-bottomcase-3pc-coupon.3mf) | `Bambu PLA Matte` (default) | **1.67 h** (100.0 min) | **31.3 g** | `0.0 g` | `0` | `6.45 mm` (cubic roof) / `0.0 mm` | `0.0 mm` / `0` |
| **2. Full 1-plate (11 parts)** | [`maru60-bottomcase-3pc-1plate.3mf`](../models/bottomcase-3pc-core208-printer-only/maru60-bottomcase-3pc-1plate.3mf) | `Bambu PLA Matte` (default) | **7.39 h** (443.2 min) | **214.2 g** | `0.0 g` | `0` | `12.92 mm` (bumpon) / `15.07 mm` (USB roof) | `0.0 mm` / `0` |
| **Optional upgrade** | [`maru60-bottomcase-3pc-1plate.3mf`](../models/bottomcase-3pc-core208-printer-only/maru60-bottomcase-3pc-1plate.3mf) | `Bambu PET-CF` (higher stiffness/creep margin) | **11.51 h** (690.9 min) | **208.1 g** | `0.0 g` | `0` | `12.92 mm` (bumpon) / `15.07 mm` (USB roof) | `0.0 mm` / `0` |

> **Bridge transparency**: The `1.0 mm` fine G-code grid intentionally reports the two stock self-bridging ceilings present in every `v7.18` bottom case (`Ø13.6 mm` bumpon ceilings up to `12.92 mm` at `Z = 1.64 mm`, and the `6095-trimode` USB-C arch roof up to `15.07 mm` at `Z = 19.56 mm`). Outside those two stock features, non-stock `<35°` overhangs are `≤ 5.1 mm²` per part and Layer-2 brim-fusion overhang is `0.0 mm`.

### Expanded Calibration Coupon Workflow (`1.67 h / 31.3 g`, 10 parts)

1. Print `maru60-bottomcase-3pc-coupon.3mf` with the exact same spool and `0.16mm High Quality` profile (`20% cubic`, `5` walls, `xy_hole_compensation = 0.06`) you will use for the full case.
2. **Front pair (`CouponFrontCore` + `CouponFrontCheek`)**: drop Core straight down (`-Z'`) onto Cheek (verifying front rail spline + front `35°` dovetail). Drop `CouponZLockKey` into the core entry window, slide outward across the seam, and press `CouponZLockPlug` straight down to verify positive `-Z'` cheek retention.
3. **Rear pair (`CouponRearCore` + `CouponRearCheek`)**: mate the rear rail spline, then press the three debossed Chigiri wedge keys (`-`, `0`, `+`) straight down into the `1:14` pocket with firm thumb pressure — pick the grade that locks solid before bottoming (`0.0–0.4 mm` proud or flush with zero X-play). The full 1-plate 3MF includes **2× `0` + 2× `+`** keys; print `maru60-bottomcase-3pc-chigiri-keys-pack.3mf` if you need `-` or spare Z-lock hardware.
4. **Heat-set insert lug (`CouponCanotLug`)**: press one real `CANOT M2 OD3.5 × L3` insert into the volcano-relieved bore to verify soldering-iron temp and flush seating before touching the full case.

## 4-Step Dry Assembly

1. **Place the two end-cheeks flat** (`CheekLeft`, `CheekRight`) on a clean table with their cavity faces up.
2. **Drop `Core` straight down (`-Z'`)** onto both end-cheeks so all 4 `35°` floor dovetails and 4 rail splines seat simultaneously. Confirm the underside seams sit flush.
3. **Slide & plug both Z-locks (`Y_w = 122.3 mm`)**: drop each `45°` trapezoidal Z-lock key straight into its core entry window, slide outward across `X = ±104.0 mm` until seated against the cheek stop, and press the `1:16` tapered retention filler plug straight down into the vacated entry window (locks both cheeks against `-Z'` pullout).
4. **Press both Chigiri wedge keys (`Y_w = 167.0 mm`)** straight down (`-Z'`) with firm thumb pressure until locked solid. Install your 8× `CANOT` inserts, 4× `LUBAN 32 mm` catches, 4 corner bumpons (leave the `1.80 mm` center pocket empty by default), PCB/plate, and snap on the `v7.18` top case.

### Maintenance Note (PLA Creep)

Under continuous static stress over months, bare PLA wedge preload can relax slightly. Because the Chigiri pocket sits inside the open cavity with a top pry bevel and `1.60 mm` downward stroke reserve, you can press the existing key slightly deeper or pry it out and swap in the next tighter grade (`0` → `+`) in seconds without reprinting the housing. Similarly, the Z-lock filler plug has a top pry bevel for tool-free disassembly. For higher long-term stiffness and creep resistance, print the same `1plate.3mf` in `Bambu PET-CF`.

## Reproduce, Verify & Slice

```sh
# Rebuild all STLs, 3MFs, verification report, and manifest (add --publish to update models/)
uv run python tools/bottomcase_printer_only/build_and_export.py

# Run regression & mutation-hardened unit tests
uv run python -m unittest tests/test_bottomcase_printer_only.py

# Slice & audit live on local Bambu Studio CLI (X2D)
uv run python tools/bottomcase_printer_only/slice_x2d.py --target coupon --filament pla-matte
uv run python tools/bottomcase_printer_only/slice_x2d.py --target 1plate --filament pla-matte
uv run python tools/bottomcase_printer_only/slice_x2d.py --target 1plate --filament petcf
```

Published files and raw audit artifacts live in [`models/bottomcase-3pc-core208-printer-only/`](../models/bottomcase-3pc-core208-printer-only/README.md).
