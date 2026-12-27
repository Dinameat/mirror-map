"""Shared MirrorMap and MirrorOverlay invariants, based on Dina Torabi's projects.
Integration 2026-12-27. SPDX-License-Identifier: GPL-3.0-or-later
"""
from decimal import Decimal
from pathlib import Path

ANCHOR_FRACTIONS = (
    ("top_of_head", Decimal("1.000")),
    ("shoulder", Decimal("0.818")),
    ("bust", Decimal("0.720")),
    ("waist", Decimal("0.620")),
    ("hip", Decimal("0.530")),
    ("knee", Decimal("0.285")),
    ("ankle", Decimal("0.039")),
)
SHOULDER_FRACTION = dict(ANCHOR_FRACTIONS)["shoulder"]


def default_root(script_dir: Path, cwd, required: str) -> Path:
    """Prefer a checkout, then local data, then the wheel's bundled examples."""
    for root in (script_dir, cwd if cwd is not None else Path.cwd(), script_dir / "mirror_ui"):
        if (root / "data" / required).is_file():
            return root
    return script_dir
