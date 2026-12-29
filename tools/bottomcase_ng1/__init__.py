"""NG1 (3pc-Core208-TripleSpar) zero-glue, zero-outsourced-baseplate bottom case for Maru60.

Drop-in compatible with the v7.18 6095-trimode / LUBAN 32 mm / CANOT insert top case.
"""
from .geometry import (
    NG1BuildResult,
    build_ng1_bottomcase,
    place_single_plate_hot_center,
    write_single_plate_painted_3mf,
)
from .verify import verify_ng1

__all__ = [
    "NG1BuildResult",
    "build_ng1_bottomcase",
    "place_single_plate_hot_center",
    "verify_ng1",
    "write_single_plate_painted_3mf",
]
