"""Maru60 100% 3D-printer-only bottom case (`3pc-Core208-PrinterOnly`).

Zero steel bars, zero extra screws, zero glue, zero supports (0.0 g), single-plate Bambu Lab X2D.
Drops directly onto the v7.18 `6095-trimode / LUBAN 32 mm / CANOT M2` top case using only
already-owned parts (4x LUBAN 32 mm catches, 8x CANOT M2 OD3.5xL3 inserts, 3M SJ5012 bumpons).
"""
from .geometry import (
    BOARD,
    BUMPON_CENTER_TOUCHSTOP_MM,
    BUMPON_D,
    BUMPON_R,
    CHIGIRI_SPEC,
    KEY_GRADES,
    SEAM_X_ABS,
    PrinterOnlyBuildResult,
    build_fit_coupon,
    build_printer_only_bottomcase,
    place_coupon_plate_hot_center,
    place_single_plate_hot_center,
    write_single_object_painted_3mf,
)
from .verify import verify_printer_only

__all__ = [
    "BOARD",
    "BUMPON_CENTER_TOUCHSTOP_MM",
    "BUMPON_D",
    "BUMPON_R",
    "CHIGIRI_SPEC",
    "KEY_GRADES",
    "SEAM_X_ABS",
    "PrinterOnlyBuildResult",
    "build_fit_coupon",
    "build_printer_only_bottomcase",
    "place_coupon_plate_hot_center",
    "place_single_plate_hot_center",
    "verify_printer_only",
    "write_single_object_painted_3mf",
]
