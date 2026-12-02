"""Export review / manufacturing outputs with kicad-cli.

Current stage (schematic): PDF, netlist, grouped BOM (marked PROTOTYPE).
PCB outputs (Gerber, drill, CPL, STEP, renders) will be added in Phase 7.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
SCH = ROOT / "hardware" / "UAV_Actuator.kicad_sch"
OUT = ROOT / "outputs"


def cli(*args: str) -> None:
    r = subprocess.run([CLI, *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(("OK  " if r.returncode == 0 else "ERR ") + " ".join(args[:3]))
    if r.returncode:
        print(r.stdout, r.stderr)
        raise SystemExit(r.returncode)


def main() -> None:
    (OUT / "reports").mkdir(parents=True, exist_ok=True)
    (OUT / "assembly").mkdir(parents=True, exist_ok=True)
    cli("sch", "export", "pdf", "-o", str(OUT / "UAV_Actuator_schematic_PROTOTYPE.pdf"), str(SCH))
    cli("sch", "export", "netlist", "--format", "kicadsexpr", "-o", str(OUT / "reports" / "UAV_Actuator.net"),
        str(SCH))
    cli("sch", "export", "bom",
        "--fields", "Reference,Value,Footprint,MPN,Manufacturer,Rating,${QUANTITY},${DNP},Verified",
        "--labels", "Refs,Value,Footprint,MPN,Manufacturer,Rating,Qty,DNP,Verified",
        "--group-by", "Value,Footprint,MPN,${DNP}",
        "-o", str(OUT / "assembly" / "UAV_Actuator_BOM_PROTOTYPE.csv"), str(SCH))


if __name__ == "__main__":
    main()
