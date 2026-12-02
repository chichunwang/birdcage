# UAV Actuator Control PCB (birdcage)

Carrier PCB for a single-motor, lightweight gate actuator on a UAV-mounted cage.
The FPV radio AUX switch reaches the Flight Controller, which sends PWM/UART to an ESP32-S3-DevKitC-1 on this board. The board drives a DC motor (DRV8876) or a servo.

> **PROTOTYPE / NOT RELEASED FOR FABRICATION**

## Phase status

| Phase | Status | Output |
|---|---|---|
| 0 Environment inspection | Done | `docs/environment.md` |
| 1 Requirements & architecture | Draft, waiting for user confirmation | `docs/requirements.md`, `docs/architecture.md` |
| 2 Component selection | Draft (main ICs datasheet-checked) | `docs/component_selection.md`, `docs/power_budget.md`, `docs/pin_mapping.md` |
| 3 Schematic design | Rev 0.1 done | `docs/schematic_design.md`, `scripts/design.py` |
| 4 Schematic verification | ERC 0, netlist 391/391 OK; **waiting for user review** | `hardware/UAV_Actuator.kicad_sch`, `outputs/reports/`, `docs/design_review.md` |
| 5 PCB layout | Placement done (83 × 65 mm); **waiting for placement approval**, routing not started | `docs/pcb_layout.md`, `hardware/UAV_Actuator.kicad_pcb`, `outputs/renders/` |
| 6 PCB verification | Not started | — |
| 7 Manufacturing outputs | Not started | — |
| 8 Bring-up docs | Not started | — |

## Layout

```
hardware/    KiCad project (KiCad 10.0)
libraries/   project-local symbols & footprints
scripts/     generators / validation / export (pcbnew scripts use KiCad's bundled Python)
docs/        requirements, architecture, selection, budget, review, bring-up
outputs/     reports, renders, gerbers, assembly
```

## Tools

* KiCad 10.0.8: `C:\Program Files\KiCad\10.0\bin\kicad-cli.exe`
* KiCad Python (pcbnew): `C:\Program Files\KiCad\10.0\bin\python.exe` (3.11.5)
* Helper Python: project `.venv` (`python -m venv .venv`, then `.venv\Scripts\pip install -r requirements.txt`)
