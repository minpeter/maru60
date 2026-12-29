# Maru60 `3pc-Core208-PrinterOnly` Bottom Case

A **100% 3D-printer-only** drop-in bottom case for the Maru60 `v7.18` housing (`6095-trimode` PCB, `LUBAN 32 mm` ball catches, `CANOT M2 OD3.5 × L3` heat-set inserts).

It eliminates **all extra steel bars, extra screws/nuts, glue, and print supports**, printing all **13 parts** (3 housing modules + 4 Chigiri wedge keys + 2 Z-lock keys + 4 Z-lock filler plugs) flat on **one Bambu Lab X2D `256 × 256 mm` Textured PEI plate** in a single `T0` nozzle run.

> **Physical status**: **Unprinted CAD.** Exact `manifold3d` boolean verification, full 6-DOF assembly kinematics, positive `-Z'` cheek retention, pure inward Chigiri pull verification, full-Z zero-sliver spline audit, `v7.18` drop-in compatibility checks, distinct 8-bore CANOT audits, and live Bambu Studio X2D bead-level G-code audits all pass, but physical fit, typing feel, and long-term preload retention have **not** been tested on a printed unit yet. Always print the expanded 12-part calibration coupon first.

## Why 3-Piece `Core208` Instead of 2-Piece Center-Split

| Design trade-off | `v7.18` 2-piece center split | `3pc-Core208-PrinterOnly` |
| --- | --- | --- |
| Seam position | Near midspan (`X = 0` / high spacebar bending moment) | **`X = ±104.0 mm`** (`208.0 mm` monolithic core + two `42.05 mm` end-cheeks) |
| Top-case seam stagger | Close to top-case seams (`X = -2.9 / +28.0 mm`) | Staggered **`76–101 mm`** away from top-case seams |
| `LUBAN 32 mm` ball catches | Split across halves | All 4 catches stay inside the single monolithic `core` (`\|X\| ≤ 69.85 mm`) |
| Extra purchased hardware | Optional weight plate / fasteners | **0 extra SKUs** (reuses only existing `v7.18` parts) |
| Glue / supports | Glue or support on USB bridge | **0 g glue, 0.0 g support** (`47°/48.5°` skirt chamfer above `0.36 mm` vertical base land; **`0.0 mm`** bead-level L2-over-brim overlap) |
| X2D bed layout | 1–2 plates | **1 flat plate** (**13 parts**: `Core + 2 Cheeks + 4 Chigiri (2×0, 2×+) + 2 Z-Lock Keys + 4 Z-Lock Plugs (2×0, 2×+)`, `0°` grain parity) |

## Hardware Required (Zero Extra SKUs)

Only the parts already owned for a `v7.18` Maru60 build:

- Existing `v7.18` top case (`6095-trimode` / `LUBAN 32 mm` / `CANOT` inserts)
- `6095-trimode` PCB + gasket plate + 12 silicone gasket caps
- 4× `LUBAN 32 mm` ball catches + 8× `CANOT M2 OD3.5 × L3` inserts & M2 screws
- `3M SJ5012` Ø12.7 mm silicone bumpons: 4 corners (plus optional 5th center pocket, **left empty by default**)

> **Scope & Intentional Omissions (vs. stock `v7.18` bottom case)**:
> - **No battery bay**: Designed for wired builds (or slim under-PCB packs that clear `FLOOR_ZP` without a floor cutout); the stock `140 × 45 × 4.5 mm` battery recess is omitted to keep the `208 mm` core floor unbroken and stiff.
> - **No underside weight-plate recess**: The entire underside is a solid Textured PEI plate with zero external fastener holes or decorative plate cutouts.
> - **Underside seam cosmetic note**: `0.10 mm` first-layer elephant-foot compensation produces a subtle `~0.2 mm` micro-groove along the two straight `X = ±104.0 mm` seams on the desk-facing underside, plus small `0.40 × 2.0 mm` recessed staggered seam-relief notches along the seam line (purely cosmetic and hidden underneath).

## Joinery & Structural Features

### 1. Positive 6-DOF Dry Printed Interlock at `X = ±104.0 mm`

Each seam carries six cooperating printed features that positively restrain the end-cheeks along all 6 degrees of freedom (`±X`, `±Y`, `±Z'`, roll/pitch/yaw) within printing clearances (`0.10–0.12 mm` nominal mating gaps; approx. `0.29 mm` nominal vertical `-Z'` slip before positive trapezoidal Z-lock engagement), with zero supports and zero opposing Z-seams on the flush mating plane:

1. **Staggered Z-seam relief troughs (`0` opposing flush mating seams)**:
   - Recessed `0.40 mm` deep × `2.0 mm` wide `45°`-beveled vertical seam troughs are staggered `≥ 4.0 mm` apart in Y between `Core` (`Y_w = 98.5, 155.5, 179.0 mm`) and `Cheeks` (`Y_w = 94.5, 151.0, 183.0 mm`), with seam blockers (`paint_seam="8"`) painted across all flush `X = ±104.0 mm` mating faces, exterior walls, and joinery.
   - Live X2D G-code audit verifies **`0` opposing Core/Cheek Z-seams** on both `1plate` (`3` isolated non-opposing flush-plane starts: `1` Core / `2` Cheeks) and `coupon` (`4` isolated non-opposing flush-plane starts: `4` Core / `0` Cheeks), **`0` Chigiri shoulder seams**, and **`0` Z-lock plug wedge-wall seams** (key/plug seams are forced onto their flat `-X` non-contacting ends).
2. **Front & Mid blind-underside `35°` ramped sliding dovetails** (`Y_w = 108.0 mm`, `3.0 mm` projection; `Y_w = 138.0 mm`, `4.5 mm` projection):
   - `R0.50` head fillets, exact `0.0998 mm` uniform Euclidean normal clearance on both dovetails, continuous `46.4°` ramp above an unbroken `0.80 mm` PEI floor.
3. **Front & rear rail vertical alignment splines (full-Z zero-sliver)**:
   - `front-rail-spline` (`Y_p = -88.67..-86.27 mm`, tongue capped at exact Layer 57 `Z' = 9.16 mm` below `CAP_SEAT_ZP`) and `rear-rail-spline` (`Y_p = -192.05..-189.70 mm`, tongue capped at exact Layer 124 `Z' = 19.88 mm` below `CAP_SEAT_ZP`), `47.2°` ramps, `2.4 mm` projection, `0.12 mm` clearance.
   - Layer-by-layer Bambu Studio midplane audit from ramp onset (`L11` / `L74`) up to the last full rail layer below the `6°` sloped top-rim staircase confirms **`0` slivers `< 1.20 mm`**: `front` (`L11..L67`, `Z' = 1.65..10.60 mm`) socket walls **`1.999 mm`** (inner) / **`1.248 mm`** (at V-groove apex `L11`, `X = 104.001`) / **`1.556 mm`** (outer); `rear` (`L74..L138`, `Z' = 11.65..22.00 mm`) socket walls **`1.258 mm`** (inner, `L127`) / **`2.280 mm`** (at V-groove apex `L129`) / **`2.555 mm`** (outer). *(Top-rim staircase note: the single final sloped rim step feathers to `0.455 mm` at front `L68` (`Z' = 10.84 mm`) and `1.182 mm` at rear `L139` (`Z' = 22.20 mm`), non-structural.)*
4. **X-sliding `45°` trapezoidal Z-lock key + 3-grade `1:12` self-locking filler plug** at `Y_w = 122.3 mm`:
   - Floor sits at exact **Layer 10 (`Z' = 1.64 mm`)**, verified **`100% solid`** in live X2D G-code on both Core and Cheek sides (`zlock_floor_sparse_infill_layers_le_1p65mm = []` — 5 bottom + 5 top solid shells).
   - `18.0 mm` trapezoidal key (`10.8 mm` bottom / `5.2 mm` top, `Z' = 1.76..4.56 mm`, `0.12 mm` normal clearance on `45°` slopes, with **dual `1.60 × 0.85 mm` top pull-back grip notches** for easy retraction) drops into the `19.0 mm` core entry window (`|X| ∈ [76.0..95.0]`, clearing `LUBAN` catch pockets by **`6.15 mm`** and catch bodies by **`6.45 mm`**) and slides outward across `|X| = 104.0` (`9.0 mm` core + `9.0 mm` cheek).
   - `1:12` (`4.76°` Morse self-locking) tapered drop-in filler plugs (`|X| ∈ [76.25..94.80]`, `Z' = 2.60..5.48 mm`, **`0.96 mm` stroke reserve** above the `1.64 mm` solid floor, **`2.2 × 4.4 × 1.40 mm` stepped pry pocket** with zero knife-edge) come in **3 debossed clearance grades**:
     - **`-` (Loose)**: `+0.05 mm` @ ref → contacts walls at `-0.60 mm` drop (`0.36 mm` reserve before floor)
     - **`0` (Nominal)**: `+0.01 mm` @ ref → contacts walls at `-0.12 mm` drop (`0.84 mm` reserve before floor)
     - **`+` (Tight)**: `-0.03 mm` @ ref → contacts walls at `+0.36 mm` proud (`1.32 mm` reserve; clears `PCB + 0.8 mm`)
   - **Positively locks both cheeks in `-Z'`** (`14.21 / 14.00 mm³` engagement at `-0.50 mm`, `4.66 mm³` plug back-out stop at `-0.60 mm`) against gasket-cap downward push and lifting the keyboard by the top case.
5. **Inward-pulling `1:14` (`4.09°`) `45°`-shouldered Chigiri butterfly wedge key** at `Y_w = 167.0 mm`:
   - Pocket outer `±X` end walls are relieved **`+0.45 mm`** (`|X_rel| ∈ [7.60..10.45 mm]`) so outer end-wall push-apart is **`0.000 mm³`** even at full `-1.20 mm` press (`0.384 mm` end-wall clearance). On press-in, **both the `45°` locking shoulders (`11.24 mm` perimeter at `Z' = 5.5 mm`) and the pure `±Y` lateral flank walls (`7.80 mm` at `Z' = 5.5 mm`)** engage; because pure `±Y` flanks contribute zero X force, net X clamping projection is **`100%` inward** (`6.40 mm` inward X-pull vs `0.00 mm` outward X-push), pulling `Core` and `Cheeks` tightly together.
   - Pocket floor sits at exact **Layer 9 (`Z' = 1.48 mm`)** (`1.52 mm` stroke reserve below `Z'_ref = 3.00 mm`, closing `0.109 mm/wall` before bottoming); top face has a **`2.2 × 4.0 × 1.60 mm` stepped pry pocket** (zero knife-edge). Clears **`PCB + 0.8 mm` by `1.639 mm`** even on the tightest `+` grade (`+0.28 mm` proud), and clears the `6095-trimode` USB-C cutout by `2.30 mm` (inner pocket) / `2.67 mm` (rear opening) in X and `4.84 mm` in Y.
   - Three debossed clearance grades (all three wedge solidly well before bottoming on the `1.48 mm` floor):
     - **`-` (Loose)**: `+0.06 mm` @ ref → wall contact at `-0.84 mm` drop (`0.68 mm` reserve)
     - **`0` (Nominal)**: `+0.02 mm` @ ref → wall contact at `-0.28 mm` drop (`1.24 mm` reserve)
     - **`+` (Tight)**: `-0.02 mm` @ ref → wall contact at `+0.28 mm` proud (`1.80 mm` reserve)
6. **Print-horizontal `6095-trimode` USB-C arch roof & chamfered outlet lip**:
   - The USB-C ceiling is flat in the **print frame** at exact **Layer 125 (`Z' = 20.04 mm`)** — placing the first bridge layer at **Layer 126 (`z_mid = 20.12 mm`)**, strictly below `cap[3]`'s left-pillar notch — with unbroken full-depth **`1.00 mm × 45°`** upper-corner corbels across the entire rear wall (`usb_open_y .. Y_BACK`, `12.75 mm` flat ceiling `> 12.35 mm` plug width, `1.58–2.31 mm` / 10–14 solid layers bridge thickness).
   - Paired with `bridge_angle = 0` and `top_one_wall_type = not apply`, every Layer 126 strand runs straight pillar-to-pillar in X with **zero mid-air U-turns** (10× `Overhang wall` strands at `25 mm/s` + 7× `Bridge` strands anchored `2.6–3.6 mm` on solid pillars, `0` fast unbacked `Gap infill`; `Outer wall = 0.00 mm`, `Inner wall = 0.00 mm`, `Gap infill = 0.00 mm` on `1plate`).
   - Direct CAD clearance to the `12.35 × 6.50 mm` USB-C cable plug: **`0.469 mm` minimum vertical AND `0.469 mm` 3D shortest distance** (`0.474 mm` flat ceiling at `Y_BACK`, `0.000 mm³` collision across `dz ∈ [-0.45..+0.80 mm]`).
   - An upward-facing `45°` chamfer along the USB-C lower outlet lip removes the stock `0.06–0.33 mm` feather knife-edge with `0.0 mm²` overhang.

Because dovetail pockets stop `0.80 mm` above the bed, Chigiri stops `1.48 mm` above the bed, and Z-lock stops `1.64 mm` above the bed, the underside shows **zero screw holes and zero joinery cutouts** — only two straight hairline seams on a uniform Textured PEI surface.

### 2. Zero L2-Over-Brim Base Land (`0.36 mm`)

All housing lower skirt chamfers (`47°/48.5°`), Chigiri key bottom lead-ins, and Z-lock plug lead-ins start strictly above **`BASE_LAND_Z_MM = 0.36 mm`** (exact Layer 1 `0.20 mm` + Layer 2 `0.16 mm`), and the Z-lock key tapers strictly inward from `Z = 0` (`0.0 mm²` L1→L2 outward growth across all 10 parts). Paired with `elefant_foot_compensation = 0.10 mm` (`< brim_object_gap = 0.14 mm`), live Shapely bead-level G-code audits verify **`0.0 mm` L2-over-brim overlap** and **`0.0 mm` unbacked L2 overhang** across all 3 sliced profiles.

### 3. Optional 5th Center Touch-Stop Bumpon (`1.80 mm` Deep — Leave Empty by Default)

- 4 corner pockets at `(±130.0, 96.15)` and `(±130.0, 170.76)`: `Ø13.6 × 1.50 mm` (`2.00 mm` protrusion, coplanar with the `v7.18` wrist-rest bumpons).
- 5th center pocket at `(0.0, 96.15)` under the spacebar row: `Ø13.6 × 1.80 mm` (**`+0.30 mm` nominal / `0.32 mm` = 2 layers at `0.16 mm` layer height**, leaving `1.087 mm` minimum solid floor above the front edge).
- **Default recommendation**: **leave the center pocket empty** so the keyboard rests cleanly on its 4 corners with zero rocking risk across print/bumpon tolerances; install a 5th `3M SJ5012` only if you notice center flex under heavy spacebar typing.

## Recommended Print Order & Live X2D Slice Audits

All published 3MFs were sliced and bead-level G-code audited live via stock-first Bambu Studio CLI (`Bambu Lab X2D 0.4 nozzle`, `0.16mm High Quality @BBL X2D`, `5` walls, `5/5` symmetric top/bottom shells, `20%` **`cubic`** sparse infill, `0°` `alignedrectilinear` solid skins, **`bridge_angle = 0`**, **`top_one_wall_type = not apply`**, **`xy_hole_compensation = 0`**, **`elefant_foot_compensation = 0.10`**, `4 mm` `outer_only` brim with `0.14 mm` gap, `enable_support = 0`, `first_x_layer_fan_speed = 0` + `additional_cooling_fan_speed = 0` + `M106 P2 S0` → **`0` aux fan ON commands** across the entire print; all settings verified directly against `Metadata/plate_1.gcode`'s `; CONFIG_BLOCK_START`):

| Step | Published 3MF | Filament recipe | Live time | Weight | Support | Max unsupported (`0.5 mm` grid: seg / cont) | L2-over-brim / Opposing seams | CANOT distinct bores & ID |
| --- | --- | --- | ---: | ---: | ---: | --- | --- | --- |
| **1. Calibrate first (12 parts)** | [`maru60-bottomcase-3pc-coupon.3mf`](../models/bottomcase-3pc-core208-printer-only/maru60-bottomcase-3pc-coupon.3mf) | `Bambu PLA Matte` (default) | **2.21 h** (132.8 min) | **44.9 g** | `0.0 g` | **`12.50 / 12.50 mm`** (`Bridge 12.50`, `Ovh 12.02`, `Outer 0.25 / 6.64*`, `Inner 0.00`, `Gap 0.00`) | **`0.0 mm`** / **`0`** (`4` Core / `0` Cheek) | **`1×`** (`3.193–3.210 mm`) |
| **2. Full 1-plate (13 parts)** | [`maru60-bottomcase-3pc-1plate.3mf`](../models/bottomcase-3pc-core208-printer-only/maru60-bottomcase-3pc-1plate.3mf) | `Bambu PLA Matte` (default) | **7.26 h** (435.4 min) | **205.2 g** | `0.0 g` | **`12.95 / 12.95 mm`** (`Bridge 12.95`, `Ovh 11.53`, `Outer 0.00 / 0.06`, `Inner 0.00`, `Gap 0.00`) | **`0.0 mm`** / **`0`** (`1` Core / `2` Cheek) | **`8×`** (`3.193–3.210 mm`) |
| **Optional upgrade (13 parts)** | [`maru60-bottomcase-3pc-1plate.3mf`](../models/bottomcase-3pc-core208-printer-only/maru60-bottomcase-3pc-1plate.3mf) | `Bambu PET-CF` (higher stiffness/creep margin) | **11.38 h** (683.1 min) | **199.4 g** | `0.0 g` | **`12.95 / 12.95 mm`** (`Bridge 12.95`, `Ovh 11.53`, `Outer 0.00 / 0.06`, `Inner 0.00`, `Gap 0.00`) | **`0.0 mm`** / **`0`** (`1` Core / `2` Cheek) | **`8×`** (`3.193–3.210 mm`) |

> **Span transparency**: The `0.5 mm` all-feature G-code grid audits both per-segment AND connected continuous-path unbacked runs across `Bridge`, `Overhang wall`, `Outer wall`, `Inner wall`, `Gap infill`, `Internal solid infill`, and `Top surface` (`~0.5 mm` quantization accounts for the small coupon vs. 1plate difference). The only `> 7.1 mm` runs are the `Ø13.6 mm` bumpon ceilings (`12.50–12.95 mm` `Bridge` @ `25 mm/s`) and the Layer 126 straight-X USB-C roof (`11.53–12.02 mm` `Overhang wall` @ `25 mm/s`, zero mid-air U-turns). Fast (`>100 mm/s`) unbacked `Gap infill` count is **`0`**. *(On `coupon`, `Outer 6.64*` reflects an `Overhang wall` transition that touches a `0.25 mm` `Outer wall` segment without crossing backed cells.)* Outside stock bumpons and USB-C, non-stock `<35°` overhangs are `≤ 15.9 mm²` (`Core`) / `≤ 7.3 mm²` (`Cheeks`, exclusively the self-supporting Z-lock/Chigiri/spline transitions).

### Expanded Calibration Coupon Workflow (`2.21 h / 44.9 g`, 12 parts)

1. Print `maru60-bottomcase-3pc-coupon.3mf` with the exact same spool and `0.16mm High Quality` profile (`20% cubic`, `5` walls, `bridge_angle = 0`, `top_one_wall_type = not apply`, `xy_hole_compensation = 0`, `elefant_foot_compensation = 0.10`, `first_x_layer_fan_speed = 0`) you will use for the full case.
2. **Deburr brim remnants first**: Peel the `4 mm` outer brim cleanly off the small keys and filler plugs (run a fingernail or deburring blade lightly along the bottom edge so no brim burr distorts the fit check).
3. **Front + Mid pair (`CouponFrontCore` + `CouponFrontCheek`, `Y_w = 82..149 mm`)**: drop Core straight down (`-Z'`) onto Cheek (verifying **front rail spline + BOTH front `108` AND mid `138` `35°` dovetails** simultaneously). Drop `CouponZLockKey` into the `19.0 mm` core entry window, slide outward across the seam (use the top grip notches to verify easy retraction too), and test all three debossed Z-lock filler plugs (**`-`**, **`0`**, **`+`**) — pick the grade that wedges snugly before bottoming (holds upside down; verifies positive `-Z'` cheek retention).
4. **Rear pair (`CouponRearCore` + `CouponRearCheek`)**: mate the rear rail spline, press the three debossed Chigiri wedge keys (**`-`**, **`0`**, **`+`**) straight down into the `1:14` inward-pulling pocket with firm thumb pressure — pick the grade that pulls the seam flush and locks solid before bottoming — and **inspect the underside of the Layer 126 USB-C roof bridge for clean sag-free bridging AND test your actual USB-C cable plug through the real cutout & chamfered lower lip** on `CouponRearCheek` as a required pass gate before printing the full plate. The full 13-part `1plate.3mf` includes **2× `0` + 2× `+`** Chigiri keys and **2× `0` + 2× `+`** Z-lock plugs; print `maru60-bottomcase-3pc-chigiri-keys-pack.3mf` (7 parts) if you need `-` grades or spares.
5. **Heat-set insert lug (`CouponCanotLug`)**: press one real `CANOT M2 OD3.5 × L3` insert into the volcano-relieved `Ø3.20 mm` bore to verify soldering-iron temp and flush seating before touching the full case.

## 4-Step Dry Assembly

1. **Deburr & place the two end-cheeks flat** (`CheekLeft`, `CheekRight`) on a clean table with their cavity faces up.
2. **Drop `Core` straight down (`-Z'`)** onto both end-cheeks so all 4 `35°` floor dovetails and 4 rail splines seat simultaneously. Confirm the underside seams sit flush.
3. **Slide & plug both Z-locks (`Y_w = 122.3 mm`)**: drop each `45°` trapezoidal Z-lock key straight into its core entry window, slide outward across `X = ±104.0 mm` until seated against the cheek stop, and press your selected `1:12` tapered filler plug (`0` or `+`) straight down into the vacated entry window until snugly wedged (locks both cheeks against `-Z'` pullout).
4. **Press both Chigiri wedge keys (`Y_w = 167.0 mm`)** (`0` or `+`) straight down (`-Z'`) with firm thumb pressure until the `45°` shoulders pull the seam flush and lock solid. Install your 8× `CANOT` inserts, 4× `LUBAN 32 mm` catches, 4 corner bumpons (leave the `1.80 mm` center pocket empty by default), PCB/plate, and snap on the `v7.18` top case.

### Disassembly & PLA Creep Maintenance

Under continuous static stress over months, bare PLA wedge preload can relax slightly. Because the Chigiri pocket sits inside the open cavity with `1.52 mm` downward stroke reserve and a stepped `2.2 × 4.0 × 1.60 mm` pry pocket, you can press the existing key slightly deeper or pry it upward using a **small hex key or flathead screwdriver** and swap in the next tighter grade (`0` → `+`) without reprinting the housing. Likewise, pry the Z-lock filler plug upward from its `2.2 × 4.4 × 1.40 mm` stepped pry pocket with a small hex key/flathead, then hook the Z-lock key's top pull-back grip notches to slide it inward and lift it out. For higher long-term stiffness and creep resistance, print the same `1plate.3mf` in `Bambu PET-CF`.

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
