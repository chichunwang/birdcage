"""Render PCB layer views to PNG for review (outputs/renders/pcb_<name>.png).

Uses kicad-cli to plot PDFs of selected layers, then crops the board area with PyMuPDF.
Usage: python scripts/render_pcb.py
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
PCB = ROOT / "hardware" / "UAV_Actuator.kicad_pcb"
OUT = ROOT / "outputs" / "renders"
TMP = ROOT / ".tmp" / "render_pcb"
OFF = (60.0, 50.0)          # board top-left on the sheet (generate_pcb.SHEET_OFFSET)
W, H = 83.0, 65.0
MM2PT = 72 / 25.4

VIEWS = {
    "top_copper": "F.Cu,F.Fab,Edge.Cuts",
    "bottom_copper": "B.Cu,B.Fab,Edge.Cuts",
    "both_copper": "F.Cu,B.Cu,Edge.Cuts",
}


def main() -> None:
    TMP.mkdir(parents=True, exist_ok=True)
    for name, layers in VIEWS.items():
        pdf = TMP / f"{name}.pdf"
        args = [CLI, "pcb", "export", "pdf", "--mode-single", "--layers", layers, "-o", str(pdf), str(PCB)]
        if name == "bottom_copper":
            args.insert(-1, "--mirror")
        subprocess.run(args, capture_output=True, check=True)
        page = pymupdf.open(pdf)[0]
        if name == "bottom_copper":
            pw = page.rect.width / MM2PT
            x0 = pw - (OFF[0] + W)
        else:
            x0 = OFF[0]
        clip = pymupdf.Rect((x0 - 1) * MM2PT, (OFF[1] - 1) * MM2PT, (x0 + W + 1) * MM2PT, (OFF[1] + H + 1) * MM2PT)
        pix = page.get_pixmap(clip=clip, dpi=300)
        path = OUT / f"pcb_{name}.png"
        pix.save(path)
        print(path.relative_to(ROOT), pix.width, "x", pix.height)


if __name__ == "__main__":
    main()
