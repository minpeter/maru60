# Maru60 HHKB top case — measurements and evidence

Source data behind [`build_topcase_draft.py`](../../build_topcase_draft.py) and the
checks behind the published files. All measurements were taken by the owner
on the stock Rule 60 V3 HHKB top case with a digital vernier caliper
(±0.01 mm display; hand-measurement error of a few hundredths is expected).

`Z_p` is the print-frame height: 0 at the top face (on the build plate),
increasing toward the skirt lip.

## Physical build 02 (2026-11-13)

The owner designated v7.15 with the 6095 tri-mode PCB, stock catches and CANOT
inserts as the second physical build. The [build record](../../docs/print-history.md)
links the exact print pair, its hashes, CAD checks and final render. On
2026-11-14 the owner reported printing complete. The highest central joint's
thin orange socket end flexed and carried little load; v7.16 transfers that
end to the blue half, as recorded in the [follow-up changes](../../docs/print-history.md).
This revised geometry has not yet been physically printed or stiffness-tested.

## Caliper measurements

| Quantity | Value (mm) | Source | Used as |
| --- | --- | --- | --- |
| Top-case height, top face to skirt lip | 20.01 | [IMG_0333](photos/IMG_0333.jpg) | `SKIRT_H`, `JUNC_H` |
| Bottom-case seat floor (pocketed 10.32 deep from the lip) | 9.69 | [IMG_0334](photos/IMG_0334.jpg) | `Z_FLOOR` |
| Silicone-cap seat level | 6.30 | owner, message 2026-10-28 | `Z_GASKET`, `Z_RELIEF` |
| Ball-catch strike pocket floor | 5.55 | [IMG_0337](photos/IMG_0337.jpg) | `Z_STRIKE` |
| Top-face bezel, left/right sides | 5.65 | owner, message 2026-10-29 | `BEZEL_SIDE` |
| Top-face bezel, back | 10.90 | owner, message 2026-10-29 | `BEZEL_BACK` |
| Top-face bezel, front (outside the HHKB blockers) | 11.02 | owner, message 2026-10-29 | `BEZEL_FRONT` |
| HHKB blocker, from the outer edge | H 30 × W 34.34 | owner, message 2026-10-29 | H checked (30.02); W follows the plate layout |
| Skirt wall, front | 2.80 | owner, message 2026-10-29 | `FRONT_WALL` |
| Skirt wall, sides and back | 2.85 | owner, message 2026-10-29 | `SKIRT_WALL` |
| Short-side underside steps from the outer edge (wall / 9.69 ledge / 6.30 strip) | 2.85 / 4.90 / 5.66 | owner, message 2026-10-29 | `RIM_SEAT_W` = 2.05; checked by `short_side_steps_2p85_4p90_5p66` |
| Previous wrist-rest print length (same printer, PETG, settings; design 295.0) | 295.0 | owner, message 2026-10-29 | shrinkage check |

## Full-print fit results

| Version | Finding (owner) | Change |
| --- | --- | --- |
| v6.2 | USB-C notch on the wrong side; outer back gasket tabs ~9.5 mm off their pockets ([0374](photos/IMG_0374.jpg), [0375](photos/IMG_0375.jpg)) | v7.0: the whole model was mirrored; plate X now mirrored into the underside print frame. Pocket offset was 10.12 mm. |
| v6.2 | Front-back length right, but the stock bottom case stood ~2.3 mm off at the pocket corners ([0370](photos/IMG_0370.jpg)–[0373](photos/IMG_0373.jpg)) | v7.1: pocket corners R5.0 → R2.0 (stock corner ≈ R5.0 − 2.3 = R2.7) |
| v6.2 | Stock USB-C notch smaller with rounded corners ([0378](photos/IMG_0378.jpg), [0379](photos/IMG_0379.jpg): stock top case lip-to-lip on the print) | v7.2: 12.8 wide, R1.5 closed-end corners; width scaled from the printed 14.2 mm notch (stock 12.6 / 12.75) |
| — | Outer corners looked too round against R2.0 inside (owner request) | v7.3: outer R8.0 → R4.85, concentric (uniform 2.85 mm wall) |
| v7.3 | Assembles; USB-C connector hit the notch until it was cut ~3 mm deeper by hand | v7.4: notch 5.7 → 8.7 mm deep from the lip; left half unchanged |
| v7.4 | Right half (the only changed part) printed; no major issues reported | — |
| v7.4 | Both halves printed and assembled; joints fit well. The wrist rest feels slightly raised and creaks when pressed (owner, 2026-10-30), likely the ~2 mm the stock bottom-case feet lift the keyboard (estimated, not measured). Fix chosen: 3M Bumpon SJ5302 (hemispherical, transparent, Ø7.9 × 2.2 mm) under the wrist rest, but a centred one hung ~1 mm past the 6 mm pads | v7.5 (not printed): the 8 pads run 11 mm in (6 mm full height + 45° corbel) |
| — | Owner also bought 3M Bumpon SJ5012 (cylindrical, flat top, Ø12.7 × 3.5 mm; same shape as SJ5312 transparent and SJ5412 true white) and asked for the pads to take that type instead, for stability | v7.6: 16 × 16 mm pads with a Ø13.6 × 1.5 mm pocket square to the desk plane (2.0 mm proud, the estimated gap); `bumpon_pockets_sj5012` checks an Ø13.2 mm bumpon fits each pocket, bears on its whole floor with ≥ 1 mm of material under it, and keeps ≥ 1 mm of wall (1.2 mm) to every pad edge |
| v7.4 | USB-C cable plugs in, but the connector first looked off the notch centre toward the Esc-side edge; the owner asked to move the notch about 2 mm outward, judged by eye (2026-10-31) | v7.7 (not printed): notch centre plate X 19.35 → 17.35 (print X 123.60 → 125.60) |
| v7.4 | Re-inspected: the connector looks nearly or exactly centred in the stock-position notch (owner, 2026-10-31) | v7.8 (not printed): notch back at plate X 19.35 |
| — | Owner: design from public PCB data only, not from fits on his own board | v7.9: default board `6095-trimode` (6095 tri-mode kit PCB, top-side photos, plate X 18.45 ±0.3), 0.9 mm toward the Esc-side edge of the stock notch; the owner-fit board entry is removed from spec/boards.json |
| — | Owner, reviewing the underside with the printed bottom case: too many bumpons (14). The wrist rest's back row stood 24 mm in front of the bottom case's front row (2026-10-31) | v7.10: back pad row removed (pads, hollow notches, undercuts, pockets); 4 front pads + 4 bottom-case corners. A rigid-body load share (self weight, two wrists, typing at the centre and the Esc corner) leaves every one of the 8 loaded |
| — | Owner: build around the PH60 Rev.3 Multi (five boards assembled at JLCPCB) and keep a cheaper board as an option (2026-11-02) | v7.12: default board `ph60-rev3` (KiCad file, USB-C footprint centre at plate X 18.65), 0.2 mm right of the 6095 position; the `6095-trimode` top-case right half and bottom-case left half stay published as the cheaper option |
| — | Owner: three bumpons under the wrist rest instead of four, the middle one on the joint (2026-11-11) | v7.13 (not printed): the two inner front pads (X ±30) are replaced by one on the X = 0 seam, its Ø13.6 pocket cut half in each half (2.1 mm from the front dovetail socket); outer pads unchanged at X ±119. 3 front pads + 4 bottom-case corners. With both wrists down the same rigid-body load share gives 3.4–7.3 N on each of the 7 (3.7–5.6 N on 8). The front edge spans 119 mm between pads instead of 89 mm: stiffness under a wrist not checked |

Readings not used:

| Photo | Reading | Note |
| --- | --- | --- |
| [IMG_0335](photos/IMG_0335.jpg) | 7.98 | Level around the gasket area. The owner later asked for the cap pockets and plate relief to be cut straight to the 6.30 level. |
| [IMG_0336](photos/IMG_0336.jpg) | 6.05 | Location not recorded. |
| [IMG_0340](photos/IMG_0340.jpg) | 10.12 | Location not recorded. |
| [IMG_0341](photos/IMG_0341.jpg) | 6.17 | Location not recorded. |

## Photo-derived values

| Quantity | Value | Method |
| --- | --- | --- |
| Strike positions (plate frame) | BL 89.85, BR 196.70, FL 90.22, FR 196.28 | Homography of [IMG_0201](photos/IMG_0201.jpg) on the 8 top-mount holes of the DWG `6095(top)` plate, RMS 0.13 mm ([ball-catch-analysis.json](analysis/ball-catch-analysis.json)) |
| Strike plate | ~20.5 × 6.55 mm, M2 at 13.0 mm pitch, tongue 3.55 × ~5.7 mm | Same analysis plus two-view silhouette fit of IMG_0218 / IMG_0222 |
| Strike pocket "mushroom" end reliefs | 7.25 wide, 4.1 lobe 4.55 past the plate end, end wall 2.15 past, R0.85 shoulder | Two-view ray-cast silhouette fit, IMG_0218 + IMG_0222 (13 mm-eq. ultra-wide, f = 1485 px) ([fit](analysis/strike-pocket-fit-v7.10.png)) |
| Back strike distance from the inner back wall | BL 4.15, BR 4.30 | Same fit; kept when the measured outline moved the wall |
| Front strike distance from the inner front wall | 4.26 | **Not measured**: centred between the front wall and the plate edge |
| Silicone gasket cap | 8.3 × 5.5 × 4.5 free; 8.2 × 4.0 footprint (the pocket basis). The part itself is the Keebox cap, 8.0 × 5.0 × 5.0 with a 6.5 × 2.8 × 1.2 slot (listing drawing; the owner confirmed it as the stock cap, 2026-11-01) | Rectified underside photo, 28 px/mm ([annotated](analysis/underside-photo-annotated.jpg)) |

The plate outline and tab positions come from the `6095(gas)` drawing in INKC
STUDIO's `rule60-v3.dwg`, obtained from [minjunkim0205/Hobby-CustomKeyboard @ ecf3575](https://github.com/minjunkim0205/Hobby-CustomKeyboard/tree/ecf3575e9fb844d32f57b42ce6f7f23f30294396/keyboards/housings/Rule60)
(file hashes in [dwg-source-manifest.json](analysis/dwg-source-manifest.json)).
The drawing is redistributed in [third_party/inkc-rule60-v3](../../third_party/inkc-rule60-v3/README.md);
[spec/rule60-v3-outlines.json](../../spec/rule60-v3-outlines.json) holds the
outlines extracted from it, and [spec/rule60-v3.json](../../spec/rule60-v3.json)
the values on this page in machine-readable form.

## Still to measure

2026-11-15 correction: the owner confirms the stock lower catch screws are centred
on the catch/strike axis. The former 1.575 mm outward offset inferred from the
upper-pocket relief lobes was removed. This confirms row alignment; the 25.5 mm
pitch and body dimensions below remain photo-derived.
See the [geometry audit and corrected exports](../../rendering/bottom-catch-centered-20261115/README.md).

Values the design uses that no caliper has confirmed yet, grouped by the
[product line](../../docs/housing.md) that depends on them and in the order
they matter. Each one names what to measure and what it would change.

| Line | Part | Measure | Now (source) | Sets |
| --- | --- | --- | --- | --- |
| Stock-compatible | Stock bottom case | Rail outline length and width; rail corner radius | Top-case pocket less 0.15 mm per side; ~R2.7 (v6.2 print fit) | How the stock bottom case nests in the top-case pocket |
| Both | Stock bottom case | Cap-seat level, ball-catch notch depth, catch screw pitch | Derived from the top case; pitch 25.5 (photos read 25.5–26.8) | Gasket preload, catch engagement, catch pilots |
| Both | Stock ball catch and strike | Catch width, length and height; strike plate size and screw pitch | 6.7 × 31.8 × 7.7, 20.5 × 6.55, 13 (photo, ±0.4–0.6); the catch gauge sits 0.02 mm into the plate edge at the front catches | Strike pockets, catch notches |
| Both | Stock top case | Front strike distance from the inner front wall; outer corner radius | 4.26 (centred, not measured); R4.85 (concentric with the fitted R2.0 pocket) | Front strike pockets; outer corners |
| Both | Gasket plate and caps | Plate outline and tab positions against the DWG; cap size | DWG assumed; caps photo-derived | Cap pockets (front caps clear their pocket wall by 0.07 mm) |
| Both | Stock keyboard on its feet | Gap between the desk and the top-case skirt lip | ~2.0 (estimated, `desk.gap`) | How far the wrist-rest and bottom-case bumpons stand proud |
| Both | CANOT M2 OD3.5 × L3 insert | Heat-set coupon at Ø3.0 / 3.1 / 3.2 in the print material | Ø3.2 trial bore | `--strike-inserts` and `--catches luban32` bores |
| Maru | LUBAN 32 mm catch | Widest catch width and its width 3 mm below the top; strike width and thickness; engaged height; barrel length | 7.2 / 7.2 / 2.0 / 11.0 / 20.6 assumed (`ball_catch.luban32`; seller box 8.0) | Whether `--catches luban32` fits beside the gasket plate; seats and pocket width |
| Maru | Weight plate (stock steel or purchased Weight Stack A), out of the case | Hole centres from the nearer short end (two per end) and from the straight back edge; hole thread and depth; plate thickness | 9.45 / 39.5 from the end, 4.7 / 24.8 from the back edge, M2, blind (IMG_0760 rectified on the plate outline reads 9.7 / 39.5, ±0.3; the owner's rough reading of the outer holes is ~9.2, so they take the midpoint; IMG_0463). Fit-checked 2026-11-09: the [overlay coupon](../../tools/build_weight_plate_coupon.py) matches the plate outline and an M2 screw threads through all four d3.0 holes. Thickness 2.88 (caliper, 2026-11-09; drawing 3.0). Still open: hole depth | Bottom-case screw holes (`bottom.weight_plate_holes`, 0.5 mm float per side, could shrink), M2 × 4 length, recess depth 2.3 |
| Maru | Maru60 RP2350A PCB | Outline, tallest bottom-side part, USB-C position | GH60 envelope with 2.0 mm parts | Cavity and USB slot clearance |

## Photos

Original resolution and image data (decoded pixels identical to the camera
files). All metadata removed losslessly: EXIF (location, time, camera,
MakerNotes, thumbnail), XMP, JFIF and the embedded HDR gain-map image. Only
the orientation flag and the colour profile are kept so the photos display
upright and in their original colours.

| Photos | Content |
| --- | --- |
| [0201](photos/IMG_0201.jpg), [0202](photos/IMG_0202.jpg) | Stock top-case underside with the keyboard, flat on the desk (strike/hole calibration) |
| [0215](photos/IMG_0215.jpg), [0216](photos/IMG_0216.jpg), [0217](photos/IMG_0217.jpg), [0218](photos/IMG_0218.jpg), [0220](photos/IMG_0220.jpg), [0222](photos/IMG_0222.jpg) | Strike pockets and back wall at an angle (two-view fit). 0215, 0216, 0218, 0220 and 0222 arrived incomplete; the flat grey areas are missing image data. |
| [0313](photos/IMG_0313.jpg)–[0317](photos/IMG_0317.jpg) | v4.6 printed corner coupon (white) fitted to the stock case: strike plate in its pocket, bottom-case nesting from the side |
| [0318](photos/IMG_0318.jpg), [0319](photos/IMG_0319.jpg) | Same coupon on the assembled keyboard |
| [0333](photos/IMG_0333.jpg)–[0337](photos/IMG_0337.jpg), [0340](photos/IMG_0340.jpg), [0341](photos/IMG_0341.jpg) | Caliper readings (table above) |
| [0370](photos/IMG_0370.jpg)–[0373](photos/IMG_0373.jpg) | v6.2 left half with the stock bottom case pushed in: stuck ~2.3 mm short at the R5.0 corners |
| [0374](photos/IMG_0374.jpg), [0375](photos/IMG_0375.jpg) | v6.2 left half with the gasket plate: outer back caps outside their pockets |
| [0378](photos/IMG_0378.jpg), [0379](photos/IMG_0379.jpg) | Stock top case on the v6.2 print, lip to lip: USB-C notch comparison |

The v4.6 coupon test (owner, 2026-10-28) confirmed joint positions, ball-catch
engagement and screw-hole size. It was a front corner, where the gasket tabs and
strikes are nearly symmetric, so it could not reveal the v6.2 mirror image.

## Analysis artefacts

| File | Content |
| --- | --- |
| [underside-photo-annotated.jpg](analysis/underside-photo-annotated.jpg) | Rectified stock underside with gasket caps, strikes and holes marked |
| [outline-overlay-v7.10.png](analysis/outline-overlay-v7.10.png) | v7.10 model edges at their true depth over the rectified photo, coloured by Z_p level; photo − model edge gaps −0.90 to +0.48 mm, largest at the front lip |
| [strike-pocket-fit-v7.10.png](analysis/strike-pocket-fit-v7.10.png) | Two-view strike-pocket silhouette fit (pocket shape fitted on v4.3, unchanged since), redrawn with the v7.10 mesh: Z_p 5.92 sections of the 4 pockets and the BR pocket ray-cast into both photos, 1−R² 0.149 / 0.366 |
| [measurement-guide.png](analysis/measurement-guide.png) / [.svg](analysis/measurement-guide.svg) | Guide sent to the owner for what to measure |
| [bottom-measurement-guide.png](analysis/bottom-measurement-guide.png) / [.svg](analysis/bottom-measurement-guide.svg) | Bottom-case guide; the end section is cut from the draft model |
| [ball-catch-analysis.json](analysis/ball-catch-analysis.json) | Strike/catch positions and hardware size estimates |
| [dwg-source-manifest.json](analysis/dwg-source-manifest.json) | Source URLs and SHA-256 of the downloaded Rule60 drawings |

## Checks (v7.10)

| File | Content |
| --- | --- |
| [../topcase-verification.json](../topcase-verification.json) | `verify_topcase.py` output on the exported halves |
| [../topcase-verification-usb-universal.json](../topcase-verification-usb-universal.json) | Same checks on the `--board universal` build (14.75 mm USB notch, only the right half differs) |
| [../topcase-report.json](../topcase-report.json) | Build report: Z stack, pocket outlines, back seam, dovetails, USB-C notch |
| [checks/as-printed-check.json](checks/as-printed-check.json) | v7.4: same checks on both halves rebuilt at the printed layer heights, plan clearances to the stock parts, slicer estimates. One finding: the wedge-key tip bears after ~0.15 mm of its 0.20 mm vertical glue line. v7.5–v7.10 changed only the wrist-rest bumpon pads and the USB-C notch position, away from every joint. |
| [checks/seams-v7.10.png](checks/seams-v7.10.png) | Historical split line, back-seam plan at the BL strike, and sections through the 3 dovetails and wedge key; predates the v7.15 axis shift and v7.16 open front-joint end |

`as-printed-check.json` and every figure under `analysis/`, `checks/` and
[../bottomcase/](../bottomcase/) were produced during the design session, not
by the build scripts; regenerate them by hand if the geometry changes. The
model figures (outline overlay, strike-pocket fit, seams, bottom-case figures)
were last re-rendered from top case v7.10 (manifold3d build) and bottom case
v0.11; the measurement guides are the ones sent to the owner.
