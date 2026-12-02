"""Render per-block crops of the schematic PDF for visual review (outputs/renders/sch_<block>.png).

Usage: python scripts/render_crops.py [block ...]
"""
from __future__ import annotations

import sys
from pathlib import Path

import pymupdf

import schematic_layout as L

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / "outputs" / "UAV_Actuator_schematic_PROTOTYPE.pdf"
OUT = ROOT / "outputs" / "renders"
MM2PT = 72 / 25.4


def main() -> None:
    want = set(sys.argv[1:])
    doc = pymupdf.open(PDF)
    page = doc[0]
    for name, (x0, y0, x1, y1) in L.FRAMES.items():
        if want and name not in want:
            continue
        rect = pymupdf.Rect(x0 * 2.54 * MM2PT, y0 * 2.54 * MM2PT, x1 * 2.54 * MM2PT, y1 * 2.54 * MM2PT)
        pix = page.get_pixmap(clip=rect, dpi=220)
        path = OUT / f"sch_{name}.png"
        pix.save(path)
        print(path.relative_to(ROOT), pix.width, "x", pix.height)


if __name__ == "__main__":
    main()
