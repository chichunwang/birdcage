# Phase 0 — Environment Inspection

Inspection date: 2026-12-02. All items below were executed on this machine (not assumed).

| Item | Result | How verified |
|---|---|---|
| OS | Microsoft Windows 10 Home 10.0.19045, 64-bit | `Get-CimInstance Win32_OperatingSystem` |
| KiCad | 10.0 installed at `C:\Program Files\KiCad\10.0` | directory listing |
| kicad-cli | `C:\Program Files\KiCad\10.0\bin\kicad-cli.exe`, version **10.0.8** (not on PATH) | `kicad-cli version` |
| kicad-cli subcommands | `fp, jobset, pcb, sch, sym, version` | `kicad-cli --help` |
| `pcb drc` options | `--schematic-parity`, `--exit-code-violations`, `--format json/report`, `--refill-zones`, `--severity-*` present | `kicad-cli pcb drc --help` (log in `.tmp/phase0/`) |
| KiCad bundled Python | `C:\Program Files\KiCad\10.0\bin\python.exe`, Python 3.11.5 | `python --version` |
| pcbnew SWIG binding | `import pcbnew` OK, `pcbnew.Version()` = 10.0.8 | executed |
| IPC API client (`kipy` / kicad-python) | **Not installed** | `import kipy` -> ModuleNotFoundError |
| System Python | 3.12.10 (Microsoft Store alias `WindowsApps\python.exe`) | `python --version` |
| `py` launcher | Not available | — |
| Git | `C:\Program Files\Git\cmd\git.exe` | `Get-Command git` |
| Symbol libraries | 223 `.kicad_sym` files in `share\kicad\symbols` | count |
| Footprint libraries | 155 `.pretty` folders in `share\kicad\footprints` | count |
| Fusion MCP server | Configured but **failed to connect** (ECONNREFUSED) | session tool status |

## Library availability for this project (searched, not assumed)

| Needed | Official symbol | Official footprint |
|---|---|---|
| DRV8876 / DRV8874 | **Not present** -> project-local symbol required | `Package_SO:HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm_ThermalVias` (present; mask/EP must be checked against TI PWP land pattern) |
| DRV8833 | `Driver_Motor:DRV8833PW / PWP / RTY` | present |
| DRV8870 | `Driver_Motor:DRV8870DDA` | present |
| LMR51430 | `Regulator_Switching:LMR51430` | `Package_TO_SOT_SMD:SOT-23-6` (to confirm in symbol) |
| XT60 | No dedicated symbol (use `Connector_Generic:Conn_01x02`) | `Connector_AMASS:AMASS_XT60PW-M_1x02_P7.20mm_Horizontal`, `AMASS_XT60-M_1x02_P7.20mm_Vertical` |
| JST-GH | `Connector_Generic` | `Connector_JST:JST_GH_SM0xB-GHS-TB_..._Horizontal`, `JST_GH_BM0xB-GHS-TBT_..._Vertical` |
| DevKitC-1 sockets | `Connector_Generic:Conn_01x22` | `Connector_PinSocket_2.54mm:PinSocket_1x22_P2.54mm_Vertical` |
| 74LVC1G08 / 1G17 | `74xGxx` | SOT-23-5 / SOT-353 |
| SM712 ESD | `Diode:SM712_SOT23` | SOT-23 |

## Automation strategy (decided from the above)

1. **Schematic**: KiCad 10 has no official schematic-editing API usable headless. Use a deterministic Python S-expression generator (`scripts/generate_schematic.py`), with UUIDs derived from stable names (`uuid5`) so re-runs do not churn. Validate with `kicad-cli sch erc`.
2. **PCB**: Use `pcbnew` SWIG binding via KiCad bundled Python (3.11.5) for footprint loading/placement (`scripts/generate_pcb.py`). IPC API (`kipy`) is not installed and needs a running KiCad GUI; not relied upon.
3. **Verification / export**: `kicad-cli` (ERC, DRC with schematic parity, netlist, BOM, Gerber, drill, pos, PDF, STEP, render).
4. Project Python `.venv` (system Python 3.12) is for doc/report helper scripts only; any script that imports `pcbnew` must run with KiCad's bundled Python.
