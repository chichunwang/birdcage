"""One-off board surgery (Rev 0.2b): move the bottom-side test points that were left at y = 36 mm
(generate_pcb shift bug, fixed: `y >= 36`) to their intended y = 45 mm, and delete copper that
only served their old position (tracks/vias of the same net touching the old pad). The open
connections are then re-routed by fix_unrouted.py. Run with KiCad's Python.
"""
from pathlib import Path

import pcbnew

PCB = Path(__file__).resolve().parents[1] / "hardware" / "UAV_Actuator.kicad_pcb"
REFS = ["TP13", "TP14", "TP16", "TP17", "TP18", "TP19", "TP22", "TP23"]
OFF = (60.0, 50.0)

_ = pcbnew.VECTOR2I(0, 0)      # make sure the SWIG VECTOR2I wrapper is registered (KiCad 10 quirk)
b = pcbnew.LoadBoard(str(PCB))
fps ={f.GetReference(): f for f in b.GetFootprints()}      # snapshot before editing the board
pads = {r: list(fps[r].Pads())[0] for r in REFS}
moved, removed = 0, 0
for ref in REFS:
    f = fps[ref]
    pad = pads[ref]
    net = pad.GetNetCode()
    old = f.GetPosition()
    if abs(pcbnew.ToMM(old.y) - OFF[1] - 36.0) > 0.01:
        continue
    # remove same-net tracks / vias within 1.2 mm of the old pad (its fan-out stub)
    for t in list(b.GetTracks()):
        if t.GetNetCode() != net or t.IsLocked():
            continue
        pts = [t.GetPosition()] if t.Type() == pcbnew.PCB_VIA_T else [t.GetStart(), t.GetEnd()]
        if any((p - old).EuclideanNorm() < pcbnew.FromMM(1.2) for p in pts):
            b.Remove(t)
            removed += 1
    f.SetPosition(old + pcbnew.VECTOR2I(0, pcbnew.FromMM(9.0)))
    moved += 1
b.Save(str(PCB))
print(f"moved {moved} test points, removed {removed} stub items")
