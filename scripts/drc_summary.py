"""Run DRC (with schematic parity) and print a compact summary.

Usage: python scripts/drc_summary.py [report-name] [--detail TYPE ...]
"""
from __future__ import annotations

import collections
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
PCB = ROOT / "hardware" / "UAV_Actuator.kicad_pcb"


def main() -> None:
    args = sys.argv[1:]
    name = args[0] if args and not args[0].startswith("--") else "drc"
    detail = set(args[args.index("--detail") + 1:]) if "--detail" in args else set()
    out = ROOT / "outputs" / "reports" / f"{name}.json"
    subprocess.run([CLI, "pcb", "drc", "--schematic-parity", "--severity-all", "--format", "json",
                    "-o", str(out), str(PCB)], capture_output=True)
    subprocess.run([CLI, "pcb", "drc", "--schematic-parity", "--severity-all", "--format", "report",
                    "-o", str(out.with_suffix(".rpt")), str(PCB)], capture_output=True)
    d = json.loads(out.read_text(encoding="utf-8"))
    total = 0
    for key in ("violations", "unconnected_items", "schematic_parity"):
        vs = d.get(key, [])
        total += len(vs)
        c = collections.Counter((v["severity"], v["type"]) for v in vs)
        print(f"== {key}: {len(vs)}")
        for (sev, typ), n in c.most_common():
            print(f"   {n:4d} {sev:8s} {typ}")
        for v in vs:
            if v["type"] in detail:
                print(f"      - {v['type']}: {v['description']} | {[i['description'] for i in v['items']][:2]}")
    print(f"TOTAL {total}")


if __name__ == "__main__":
    main()
