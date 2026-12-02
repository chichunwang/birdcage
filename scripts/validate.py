"""Validate the generated schematic.

1. Run `kicad-cli sch erc` (all severities, JSON) -> outputs/reports/erc.json / erc.rpt
2. Export the KiCad netlist and compare it pin-by-pin with scripts/design.py
   (every design pin must land on exactly the intended net; no extra connections).
3. Static design-rule checks on design.py (DNP links, no FC power pins connected, ...).

Exit code != 0 on any failure.
"""
from __future__ import annotations

import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import design
from sexpr import find, find_all, parse

ROOT = Path(__file__).resolve().parents[1]
CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
SCH = ROOT / "hardware" / "UAV_Actuator.kicad_sch"
REP = ROOT / "outputs" / "reports"


def run(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run([CLI] + args, capture_output=True, text=True, encoding="utf-8", errors="replace")


def erc() -> int:
    REP.mkdir(parents=True, exist_ok=True)
    run(["sch", "erc", "--format", "report", "--severity-all", "-o", str(REP / "erc.rpt"), str(SCH)])
    r = run(["sch", "erc", "--format", "json", "--severity-all", "--exit-code-violations",
             "-o", str(REP / "erc.json"), str(SCH)])
    data = json.loads((REP / "erc.json").read_text(encoding="utf-8"))
    vs = [v for s in data["sheets"] for v in s["violations"]]
    print(f"[ERC] violations: {len(vs)} (exit code {r.returncode})")
    for v in vs:
        print(f"   {v['severity']}: {v['type']}: {v['description']}")
    return len(vs)


def netlist_check() -> int:
    net_file = REP / "UAV_Actuator.net"
    run(["sch", "export", "netlist", "--format", "kicadsexpr", "-o", str(net_file), str(SCH)])
    tree = parse(net_file.read_text(encoding="utf-8"))
    actual: dict[tuple[str, str], str] = {}
    for net in find_all(find(tree, "nets"), "net"):
        name = str(find(net, "name")[1]).lstrip("/")
        for node in find_all(net, "node"):
            ref, pin = str(find(node, "ref")[1]), str(find(node, "pin")[1])
            if ref.startswith("#"):
                continue
            actual[(ref, pin)] = name
    errors = 0
    # (a) connectivity: every design net must be exactly one netlist net, with no extra pins
    want_sets: dict[str, set] = defaultdict(set)
    for p in design.PARTS:
        if p.ref.startswith("#"):
            continue
        for pin, want in p.pins.items():
            if want == design.NC:
                got = actual.get((p.ref, pin))
                if got is not None and not got.startswith("unconnected-"):
                    print(f"   NC pin {p.ref}.{pin} is connected to {got}")
                    errors += 1
            else:
                want_sets[want].add((p.ref, pin))
    got_sets: dict[str, set] = defaultdict(set)
    for key, name in actual.items():
        got_sets[name].add(key)
    for want, pins in sorted(want_sets.items()):
        names = {actual.get(k) for k in pins}
        if len(names) != 1 or None in names:
            print(f"   net {want} is split across {sorted(n or '-' for n in names)}")
            errors += 1
            continue
        name = names.pop()
        if got_sets[name] != pins:
            extra = sorted(got_sets[name] - pins)
            print(f"   net {want} (netlist {name}) has extra pins {extra}")
            errors += 1
        # (b) names: labelled / power nets must carry the design name; others may be auto-named
        if name != want and not name.startswith("Net-("):
            print(f"   net {want} is named {name} in the netlist")
            errors += 1
    # nets with a single node = probably a typo in design.py
    members = defaultdict(list)
    for (ref, pin), net in actual.items():
        members[net].append(f"{ref}.{pin}")
    singles = [n for n, m in members.items() if len(m) == 1 and not n.startswith("unconnected-")]
    for n in singles:
        print(f"   single-node net: {n} -> {members[n]}")
    errors += len(singles)
    print(f"[NETLIST] {len(actual)} pin connections checked against design.py, {errors} error(s); "
          f"{len(members)} nets")
    return errors


def design_rules() -> int:
    errs = 0
    parts = {p.ref: p for p in design.PARTS}
    # only one VM source link fitted
    fitted = [r for r in ("R14", "R15") if not parts[r].dnp]
    if len(fitted) != 1:
        print(f"   VM select: exactly one of R14/R15 must be fitted, got {fitted}")
        errs += 1
    # servo power link must be DNP while V_ACT is 12 V (R10 = 5.23k)
    if parts["R10"].value == "5.23k" and not parts["R16"].dnp:
        print("   R16 fitted while V_ACT = 12 V -> servo would get 12 V")
        errs += 1
    # FC power pins never connected
    if parts["J4"].pins["1"] != design.NC or parts["J5"].pins["2"] != design.NC:
        print("   FC +5V / servo-rail pin must stay NC")
        errs += 1
    # strapping / USB / PSRAM / RGB pins unused
    for pin in ("13", "14", "32", "33", "34", "35", "36", "37", "38", "41", "42"):
        if parts["J2"].pins[pin] != design.NC:
            print(f"   DevKit pin {pin} must be NC (strapping/USB/PSRAM/RGB)")
            errs += 1
    print(f"[RULES] {errs} error(s)")
    return errs


if __name__ == "__main__":
    total = erc() + netlist_check() + design_rules()
    print("RESULT:", "PASS" if total == 0 else f"FAIL ({total})")
    sys.exit(1 if total else 0)
