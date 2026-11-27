# Maru60 v2.1 HHKB PCB-Mount 1.6 mm FR4 Switch Plate

## Fabrication Target (JLCPCB)
- **Board:** 2-layer FR4, **1.6 mm** nominal thickness, **HASL (Lead-Free or Leaded)**.
- **Color Pairing (choose one):**
  - **Black Soldermask + White Silkscreen** *(Recommended — clean dark contrast under blue PLA top case)*
  - **White Soldermask + Black Silkscreen** *(JLCPCB requires Black silkscreen on White mask)*
- **Order Number Marking:** JLCPCB retired automatic order numbers in May 2026 (defaults to **no marking**); no `JLCJLCJLCJLC` token is present in `GBO`.
- **Required JLCPCB Order Remarks (copy-paste into Order Remarks):**
  > `Mechanical keyboard switch plate only — NO drill file (0 drilled holes). All 62 internal cutouts are non-plated milled slots on GKO. Please use a <= 1.0 mm routing bit to preserve R0.50 mm MX switch cutout corners and hold 14.00 mm MX cutouts as tightly as possible (+/-0.10 mm precision routing if available).`
- **Pre-Order Physical Gate:** Print `maru60-hhkb-pcb-mount-plate-v2-fit-coupon-1p6mm.3mf` (`[150.9, 97.2, 1.6]` mm, 3 witness pieces: full 7U spacebar + front-center gasket tab + 6 R4 switches, LShift + left blocker + left-front tab, Enter + right edge) on X2D with XY hole compensation, and verify against the physical `6095-trimode` PCB, Geon Designer PCB-mount stabilizers, switches, Monstargear HHKB foam, and silicone gasket caps before ordering.

## Key Geometry & Verified Metrics (`PASS`)
- **Outer Profile:** Bit-identical to verified Maru60 `plate_gas` (`285.90 × 105.45 mm`, 6 gasket tabs, `0.0 mm³` LUBAN 32 mm ball-catch interference).
- **HHKB Layout:** 60 keys (`1u+1u` split backspace, `1.75u+1u` RShift, universal `18.77 mm` stepped+normal CapsLock, `7u` spacebar, no flex-cut), **both bottom-corner blocker holes closed solid** (`solid_fill_pct = 55.2%`).
- **7U Spacebar (Separated PCB-Mount):** Standalone `14.00 × 14.00 mm` (`R0.50`) center switch + two independent `7.80 × 17.30 mm` (`Y = [-7.80, +9.50]`, `R0.55` exact arcs) stabilizer slots → **`46.25 mm` solid FR4 bridges**, **`2.3 mm` front rail**, **`2.55 mm` R4 web**.
- **2.25U LShift & Enter:** Analytical 24-vertex exact bulged-arc H-bone cutout (flush `Y = ±7.00 mm` switch clip shelf, symmetric `7.80 × 18.00 mm` `Y = [-9.00, +9.00]` stab lobes, zero fragile teeth) → **`3.169 / 5.668 mm` outer webs**, **`3.049 mm` neighbor web**.
- **Copper Pour:** Single contiguous 2-layer plane (`0.505 mm` pullback, **`0.0 mm²` copper in gasket tabs** for thinner cap seating, `0` micro-segments).
- **Silkscreen (Board-Agnostic, Single Character Signature):** Front left blocker = single `minpeter` character mark (`13.2 mm`, filled `G36/G37` + eye cutouts); front right blocker = bold `MARU60 / H H K B`; spacebar bridges clean; mirrored back `GBO` = `USB-C ^` + `MARU60 / HHKB 7U` + `FR4 1.6MM / PCB-MOUNT` (`0.841 mm` ink-to-edge clearance, `0.185 mm` min inter-glyph gap, zero `GTO` text inside visible keycap field, no `6095` lock-in).
- **Gerber ZIP:** `maru60-hhkb-pcb-mount-plate-v2-fr4-gerber.zip` (`43223` bytes, SHA-256 `e1c77b2478b27f38dfcb4d18d32597900c5439684fd23dc16d798921bccfec61`).
