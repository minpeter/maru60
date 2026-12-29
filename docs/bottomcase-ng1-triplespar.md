# Maru60 NG1 Bottom Case Engineering Study (`3pc-Core208-TripleSpar`)

## 1. Design Goal

Replace glued multi-tier or outsourced CNC/FR4 baseplate concepts with a **100% home-printable, zero-glue, zero-outsourced-plate, single-plate Bambu Lab X2D** bottom case that drops directly onto the existing `v7.18` `6095-trimode / LUBAN 32 mm / CANOT M2 insert` top case — while exceeding the bending stiffness and desk flatness of glued metal/FR4 baseplate architectures.

## 2. Architecture Overview

- **Symmetric 3-Piece Transverse Split (`X = ±104.0 mm`)**:
  - `core` (`208.0 mm`) holds **all four LUBAN 32 mm ball catches** (`X ∈ [-69.9, +69.2]`) and **100% of the 7U spacebar span** in one uncut monolithic block.
  - `cheek-left` & `cheek-right` (`42.05 mm` each) carry only the outer wings (moving the seam out to `±104 mm`, away from peak midspan bending moment) and pack cleanly beside `core` on **one 256×256 X2D plate**.
  - `0.40 mm` vertical exterior V-grooves on front and rear walls frame both symmetric joints cleanly; internal 45° self-supporting V-tongue keys (`Y_w = [95..102]`, `[138..143]`) register Z alignment without support.
- **47° Self-Supporting Chamfered Skirt**:
  - Replaces sharp 90° exterior overhang ledges strictly below `TRAY_BOTTOM_ZP = 20.01 mm` (including 47° diagonal rear-corner bevels) so the entire plate prints with **`0.0 g` support** and **`0` toolchanges** while keeping `0.000 mm³` interference with the `v7.18` top case.
- **Zero-Glue, Zero-Drill Dry-Clamped Triple-Spar Steel Skeleton**:
  1. **Front chord**: `SUS304 272 × 8.0 × 4.0T` at `Y_w = 108.0`, `Z' = [0.80, 4.80]` — spans `X = ±136` directly over both front bumpons (`±130`).
  2. **Mid chord**: `MGN9-250` linear rail (`250 × 9.0 × 6.5`, `EI ≈ 41.2 N·m²`) at `Y_w = 128.0`, `Z' = [1.00, 7.50]` — bridges the alpha/spacebar belly without touching `PCB + 0.8 mm` travel.
  3. **Rear chord**: `SUS304 270 × 25.0 × 5.0T` at `Y_w = 156.5`, `Z' = [2.40, 7.40]` — spans `X = ±135` directly over both rear bumpons (`±130`), providing mass and rear-beam rigidity.
- **100% Sealed Zero-Hole Stealth Underside**:
  - All 17 clamp nuts (`DIN 562 M2` / `M2.5` square nuts) slide laterally from the steel bar bay walls into captive pockets **above `1.44–2.40 mm` of unbroken PEI desk floor** before dropping the steel bars in.
  - Slicing the underside at `Z' = 0.24 mm` verifies **exactly 4 holes** — strictly the four `Ø13.6 × 1.50 mm` recessed `3M SJ5012` bumpon pockets (`2.00 mm` protrusion matching the `v7.18` wrist rest to `0.000 mm`).

## 3. DFM Hardening & Mechanical Clearance Invariants

Every hardware solid (all 3 steel bars, all 17 clamp screws & fender washers, all 17 `DIN 562` clamp nuts, both `M3×18` tie-bolts + washers, and both `DIN 562 M3` tie-nuts) is verified at **`0.000 mm³`** collision against the printed shell, `PCB + 0.8 mm` max gasket compression, USB-C plug `+0.8 mm`, and all 4 bumpons:

1. **Flat Step-Clamp Counterbores (`bar_top - 0.15 mm`)**: Because the cavity floor slopes at `6°` (`FLOOR_Z' = 5.55 / 7.70 / 11.51 mm` at the three clamp rows vs bar tops `4.80 / 7.50 / 7.40 mm`), every clamp station cuts a flat upward-opening cylindrical counterbore down to `bar_top - 0.15 mm`. This guarantees positive machinist toe-clamp preload onto the steel bar top even at `-0.10 mm` steel thickness tolerance while giving `0.835 / 1.134 / 1.435 mm` washer-on-bar bite and `+0.59 / +0.29 / +3.10 mm` headroom under `PCB + 0.8 mm`.
2. **Exact Screw-Tip Relief & Nut Stack**:
   - Front: `M2 × 4` + `Ø7.6 × 0.6` washer → tip at `Z' = 1.40 mm` inside `DIN 562 M2` (`1.44..2.88 mm`), blind relief to `1.12 mm` (`7` solid bottom layers).
   - Mid: `M2.5 × 6` ultra-low wafer head (`≤ 0.60 mm`) + `Ø8.4 × 0.6` washer → tip at `Z' = 2.10 mm` inside `DIN 562 M2.5` (`2.08..3.88 mm`), blind relief to `1.60 mm` (`10` solid bottom layers).
   - Rear: `M2.5 × 6` ISO 7380 button head + `Ø8.8 × 0.8` washer → tip at `Z' = 2.20 mm` inside `DIN 562 M2.5` (`2.40..4.20 mm`), blind relief to `1.76 mm` (`11` solid bottom layers).
3. **Inward Core-Trench `M3 × 18` Rear-Wedge Tie-Bolts (`X = ±104.0, Y_w = 179.2, Z' = 5.50`)**:
   - Placing the `21.5 mm` open bolt-drop & ball-end hex-key trench (`6.40 mm` wide, sized for `M3 × 18` DIN 912 socket head + `DIN 433 / ISO 7092 M3` narrow `Ø6.0 × 0.5 mm` washer) inside `core` (`|X| ∈ [74.5, 96.0]`) and the top-dropped `DIN 562 M3` nut slot in each cheek (`|X| = 111.0`, blind tip end `|X| = 114.0`) gives unobstructed top-down bolt installation and clears the `6095-trimode` USB-C inner relief pocket (`X ∈ [116.75, 132.25]`) by `2.75 mm`, rear clamps (`X = ±117.5`) by `2.23 mm`, and the 47° rear skirt bevel by `2.23 mm`.
4. **Volcano-Relieved `CANOT M2` LUBAN Insert Bores**:
   - All 8 catch bores include a `Ø4.60 × 0.24 mm` flash-relief entrance annulus and a sealed internal melt-escape sump (`Z_p = 19.45 mm`, `0.56 mm` solid floor above `TRAY_BOTTOM_ZP`), plus Bauer-2 CCS micro-stops clear of stock gasket caps.

## 4. Quantitative Benchmark (Coupled 3D Hex8 FEA & Bambu X2D Slicing)

Comparison from the zero-glue architecture study (4 zero-glue candidates vs earlier glued-baseplate controls, evaluated with coupled thermo-mechanical 3D Hex8 PARDISO FEA and real Bambu Studio `2.9.2.62` X2D slicing):

| Architecture | Glue / Ext. Plate | X2D Plates (Support) | PET-CF Time / Mass | Initial / 1-yr Stiffness | 40 N Palm Sag (1-yr) | As-Printed / Caul Flatness | 4-Foot Rock | 10 N Seam Step |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **NG1 `3pc-Core208-TripleSpar` (Selected)** | **None / None** | **1 plate (`0.0 g`)** | **`11.27 h` / `186.5 g`** (`7.42 h` PLA-CF) | **`222.6` / `217.9 N/mm`** | **`254.9 μm`** | `0.159` / **`0.032 mm`** | **`0.0014 mm`** | **`6.47 μm`** |
| NG2 `2pc-Blade70-TwinBar` | None / None | 1 plate (`0.0 g`) | `10.95 h` / `184.4 g` | `191.9` / `187.5 N/mm` | `294.7 μm` | `0.219` / `0.044 mm` | `0.0018 mm` | `0.62 μm` |
| NG3 `2pc-Braun-ThroughLine` | None / None | 1 plate (`0.0 g`) | `10.93 h` / `184.5 g` | `189.2` / `184.9 N/mm` | `298.6 μm` | `0.220` / `0.044 mm` | `0.0021 mm` | `19.20 μm` |
| NG4 `3pc-PurePolymer-PETCF-Box` | None / None | 2 plates (`0.0 g`) | `14.12 h` / `219.9 g` | `66.0` / `54.8 N/mm` | `848.7 μm` | `0.200` / `0.040 mm` | `0.0023 mm` | `13.40 μm` |
| Legacy Glued `1.6 mm` FR4 Plate | 3M 468MP + JLCPCB | 1–2 plates | — | `143.2 N/mm` | — | `0.222 mm` | — | — |
| Legacy Glued `1.6 mm` Al-MCPCB Plate | 3M 468MP + JLCPCB | 1–2 plates | — | `172.0 N/mm` | — | — | — | — |

## 5. Printing, Post-Print Flattening & Long-Term Preload Retention

- **Default Material — Bambu PET-CF**: Bare PLA-CF dry clamps lose ~40–65% bolt preload over 3–12 months via viscoelastic creep; PET-CF (`Tg ≈ 80–90 °C`, low creep) retains >97% composite stiffness (`222.6 → 217.9 N/mm` at 1 yr) and prints on the stock `0.4 mm` hardened X2D nozzle with `0.0 g` support.
- **Symmetric `5/5` Skins + `0°` Alignment**: Equal top/bottom solid shells (`top_shell_layers = 5`, `bottom_shell_layers = 5`) eliminate asymmetric bimetallic curl, while `wall_loops = 5` and `0°` `Aligned Rectilinear` skins maximize longitudinal bending modulus along X.
- **Thermal Soak & Aux Fan Off**: `M190 S100` + `G4 P600000` (10-min bed soak) + `M106 P2 S0` (aux fan OFF) eliminates thermal-draft corner lifting across the 210 mm core.
- **Optional 15-Min Bed Caul Flattening**: After removing the 4 mm outer brim, warm the X2D PEI bed to `80–85 °C` (PET-CF) or `55–60 °C` (PLA-CF), press the printed parts under a flat float-glass caul (~2 kg) for 15 minutes, and allow slow natural cooling to room temperature before bolting the steel skeleton (`~0.16 mm → ~0.03 mm` peak-to-valley flatness).

## 6. Reproducing & Verifying

```sh
# 1. Build STL/3MF outputs and run full v7.18 + hardware + 3MF reload verification
uv run python tools/bottomcase_ng1/build_and_export.py --publish

# 2. Slice & strictly audit single-plate Bambu Lab X2D G-code (PET-CF default, optional PLA-CF)
uv run python tools/bottomcase_ng1/slice_x2d.py --filament petcf --publish-audit
uv run python tools/bottomcase_ng1/slice_x2d.py --filament placf --publish-audit

# 3. Run automated regression tests
uv run python -m unittest tests/test_bottomcase_ng1.py -v
```
