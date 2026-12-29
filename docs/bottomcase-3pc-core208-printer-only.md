# Maru60 `3pc-Core208-PrinterOnly` Bottom Case

A **100% 3D-printer-only** drop-in bottom case for the Maru60 `v7.18` housing (`6095-trimode` PCB, `LUBAN 32 mm` ball catches, `CANOT M2 OD3.5 × L3` heat-set inserts).

It eliminates **all extra steel bars, extra screws/nuts, glue, and print supports**, printing the entire bottom case and its locking keys flat on **one Bambu Lab X2D `256 × 256 mm` Textured PEI plate** in a single `T0` nozzle run.

> **Physical status**: **Unprinted CAD.** Exact `manifold3d` boolean verification, swept vertical assembly kinematics, `v7.18` drop-in compatibility checks, and live Bambu Studio X2D G-code audits all pass, but physical fit, typing feel, and long-term preload retention have **not** been tested on a printed unit yet. Always print the `~1 h` calibration coupon first.

## Why 3-Piece `Core208` Instead of 2-Piece Center-Split

| Design trade-off | `v7.18` 2-piece center split | `3pc-Core208-PrinterOnly` |
| --- | --- | --- |
| Seam position | Near midspan (`X = 0` / high spacebar bending moment) | **`X = ±104.0 mm`** (`208.0 mm` monolithic core + two `42.2 mm` end-cheeks) |
| Top-case seam stagger | Close to top-case seams (`X = -2.9 / +28.0 mm`) | Staggered **`76–101 mm`** away from top-case seams |
| `LUBAN 32 mm` ball catches | Split across halves | All 4 catches stay inside the single monolithic `core` (`\|X\| ≤ 69.85 mm`) |
| Extra purchased hardware | Optional weight plate / fasteners | **0 extra SKUs** (reuses only existing `v7.18` parts) |
| Glue / supports | Glue or support on USB bridge | **0 g glue, 0.0 g support** (`47°` self-supporting skirt chamfer) |
| X2D bed layout | 1–2 plates | **1 flat plate** (`Core + 2 Cheeks + 4 Chigiri keys`, all `0°` grain parity) |

## Hardware Required (Zero Extra SKUs)

Only the parts already owned for a `v7.18` Maru60 build:

- Existing `v7.18` top case (`6095-trimode` / `LUBAN 32 mm` / `CANOT` inserts)
- `6095-trimode` PCB + gasket plate + 12 silicone gasket caps
- 4× `LUBAN 32 mm` ball catches + 8× `CANOT M2 OD3.5 × L3` inserts & M2 screws
- `3M SJ5012` Ø12.7 mm silicone bumpons: 4 corners + **optional 5th center touch-stop**

## Joinery & Structural Features

### 1. Single-Axis Vertical (`-Z'`) 5-Point Dry Interlock at `X = ±104.0 mm`

Each seam carries five cooperating printed features that all mate strictly along a single vertical drop axis (`0.0000 mm³` swept collision) with zero overhangs steeper than `47°`:

1. **Front blind-underside ramped sliding dovetail** (`Y_w = 108.0 mm`, `3.0 mm` projection, `25°` lock angle, `0.80 mm` unbroken Textured PEI underside floor).
2. **Mid blind-underside ramped sliding dovetail** (`Y_w = 138.0 mm`, `4.5 mm` projection, `25°` lock angle, `0.80 mm` unbroken Textured PEI underside floor).
3. **Front rail vertical alignment spline** (`Y_p = -89.4..-86.6 mm`, `47.2°` self-supporting ramp, `2.4 mm` projection).
4. **Rear rail vertical alignment spline** (`Y_p = -192.8..-189.6 mm`, `47.2°` self-supporting ramp, `2.4 mm` projection — clears the nearest gasket cap at `X = +108.93 mm` by `2.53 mm`).
5. **Tapered `1:14` (`4.09°`) `45°`-shouldered Chigiri butterfly wedge key** at `Y_w = 167.0 mm`:
   - Sits inside the cavity (`2.20 mm` solid PEI bottom floor, `0.80 mm` vertical stroke reserve, `≥ 1.84 mm` below `PCB + 0.8 mm`, clearing `6095-trimode` USB-C by `2.75 mm` in X and `4.84 mm` in Y).
   - Three debossed clearance grades (readable right on the top face):
     - **`-` (Loose)**: `0.18 mm` per-side clearance
     - **`0` (Nominal)**: `0.12 mm` per-side clearance
     - **`+` (Tight)**: `0.06 mm` per-side clearance

Because the dovetail pockets stop `0.80 mm` above the bed and the Chigiri pocket stops `2.20 mm` above the bed, the underside shows **zero screw holes and zero dovetail cutouts** — only two straight hairline seams on a uniform Textured PEI surface.

### 2. Optional 5th Center Touch-Stop Bumpon (`0.12 mm` Recessed)

- 4 corner pockets at `(±130.0, 96.15)` and `(±130.0, 170.76)`: `Ø13.6 × 1.50 mm` (`2.00 mm` protrusion, coplanar with the `v7.18` wrist-rest bumpons).
- 5th center pocket at `(0.0, 96.15)` directly under the spacebar row: `Ø13.6 × 1.62 mm` (**`0.12 mm` recessed**, leaving `1.27 mm` minimum solid floor above the pocket).
- **Behavior**: zero 4-foot rocking when resting unloaded on a desk; under firm spacebar typing, the center bumpon immediately contacts the desk and caps midspan deflection. Leave the center pocket empty if you prefer classic 4-corner support.

## Recommended Print Order & Live X2D Slice Audits

All published 3MFs were sliced and G-code audited live via stock-first Bambu Studio CLI (`Bambu Lab X2D 0.4 nozzle`, `0.16mm High Quality @BBL X2D`, `5` walls, `5/5` symmetric top/bottom shells, `0°` longitudinal `20%` rectilinear infill, `alignedrectilinear` solid infill, `4 mm` `outer_only` brim, `enable_support = 0`, `M106 P2 S0` aux fan OFF):

| Step | Published 3MF | Filament recipe | Live time | Weight | Support | Toolchanges | Max ext. bridge | L1 overlaps |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **1. Calibrate first** | [`maru60-bottomcase-3pc-coupon.3mf`](../models/bottomcase-3pc-core208-printer-only/maru60-bottomcase-3pc-coupon.3mf) | `Bambu PLA Matte` (default) | **1.05 h** (62.7 min) | **19.7 g** | `0.0 g` | `0` | `0.0 mm` | `0` |
| **2. Full 1-plate** | [`maru60-bottomcase-3pc-1plate.3mf`](../models/bottomcase-3pc-core208-printer-only/maru60-bottomcase-3pc-1plate.3mf) | `Bambu PLA Matte` (default) | **7.17 h** (430.2 min) | **210.0 g** | `0.0 g` | `0` | `0.0 mm` | `0` |
| **Optional upgrade** | [`maru60-bottomcase-3pc-1plate.3mf`](../models/bottomcase-3pc-core208-printer-only/maru60-bottomcase-3pc-1plate.3mf) | `Bambu PET-CF` (higher stiffness/creep margin) | **11.17 h** (670.0 min) | **204.0 g** | `0.0 g` | `0` | `0.0 mm` | `0` |

### Calibration Coupon Workflow (`~1 h / 19.7 g`)

1. Print `maru60-bottomcase-3pc-coupon.3mf` with the exact same spool and `0.16mm High Quality` profile you will use for the full case.
2. Slide `CouponCore` straight down (`-Z'`) onto `CouponCheek` — the ramped dovetail should engage smoothly without scraping and stop dead flush on the PEI face.
3. Test the three debossed Chigiri wedge keys (`-`, `0`, `+`) straight down into the butterfly pocket with firm thumb pressure:
   - Ideal fit seats flush (`0.0–0.4 mm` proud before final press) with zero X-pull play.
   - Note which grade (`-`, `0`, or `+`) fits best. The full 1-plate 3MF already includes **2× `0` (Nominal) + 2× `+` (Tight)** keys; if your spool needs `-` (Loose) or spares later, print `maru60-bottomcase-3pc-chigiri-keys-pack.3mf`.

## 3-Step Dry Assembly

1. **Place the two end-cheeks flat** (`CheekLeft`, `CheekRight`) on a clean table with their cavity faces up.
2. **Drop `Core` straight down (`-Z'`)** onto both end-cheeks so all 4 floor dovetails and 4 rail splines seat simultaneously. Check that the underside seams feel flush.
3. **Press one Chigiri wedge key straight down (`-Z'`)** into each rear seam pocket (`X = ±104.0 mm`) with firm thumb pressure (tap gently with a soft mallet handle only if needed) until flush. Install your 8× `CANOT` inserts, 4× `LUBAN 32 mm` catches, bumpons, PCB/plate, and snap on the `v7.18` top case.

### Maintenance Note (PLA Creep)

Under continuous static stress over months, bare PLA wedge preload can relax slightly. Because the Chigiri pocket sits inside the open cavity with a top pry bevel and `0.80 mm` downward reserve, you can either press the existing key slightly deeper or pry it out and swap in the next tighter grade (`0` → `+`) in seconds without reprinting the housing. For higher long-term stiffness and creep resistance, print the same `1plate.3mf` in `Bambu PET-CF`.

## Reproduce, Verify & Slice

```sh
# Rebuild all STLs, 3MFs, verification report, and manifest (add --publish to update models/)
uv run python tools/bottomcase_printer_only/build_and_export.py

# Run regression unit tests
uv run python -m unittest tests/test_bottomcase_printer_only.py

# Slice & audit live on local Bambu Studio CLI (X2D)
uv run python tools/bottomcase_printer_only/slice_x2d.py --target coupon --filament pla-matte
uv run python tools/bottomcase_printer_only/slice_x2d.py --target 1plate --filament pla-matte
uv run python tools/bottomcase_printer_only/slice_x2d.py --target 1plate --filament petcf
```

Published files and raw audit artifacts live in [`models/bottomcase-3pc-core208-printer-only/`](../models/bottomcase-3pc-core208-printer-only/README.md).
