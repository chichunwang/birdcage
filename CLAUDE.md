# CLAUDE.md — project rules for agents

## Workflow
- Follow the phases in README.md strictly. Never jump to PCB layout before the schematic review is approved.
- Facts vs assumptions: anything not confirmed by the user or a datasheet goes in `docs/requirements.md` as Assumption/TBD, never as fact.
- Pinout, power ratings, component safety and fabrication items need explicit user confirmation.
- Record every datasheet number with its source (document ID / revision). Never confuse peak and continuous current.
- Do not claim a test passed unless it was actually run; log commands and results.

## Tools
- kicad-cli: `C:\Program Files\KiCad\10.0\bin\kicad-cli.exe` (10.0.8, not on PATH)
- Scripts that `import pcbnew` must run with `C:\Program Files\KiCad\10.0\bin\python.exe`
- Other Python: project `.venv` only
- ERC: `kicad-cli sch erc --exit-code-violations hardware/UAV_Actuator.kicad_sch`
- DRC: `kicad-cli pcb drc --schematic-parity --exit-code-violations hardware/UAV_Actuator.kicad_pcb`
- No mass ERC/DRC exclusions and no pin-type edits to hide errors.

## Generators
- Deterministic: UUIDs from `uuid5(namespace, stable_name)`; re-running must not churn files.
- Custom symbols/footprints only in `libraries/` (project-local lib tables).

## Git
- The user commits and pushes manually. Agents must NOT run `git commit`, `git push`, amend, or reset.
- At the end of each phase: list the changed files and propose an English commit message for the user.
- Read-only git commands (status, diff, log) are allowed.

## Sandbox
- Everything stays inside this folder. Temp files go in `.tmp/<purpose>/`; pytest uses `--basetemp=.tmp/pytest`.
- Any deletion: list the files and ask the user whether the agent or the user deletes them.
- Code comments and commit messages in English; replies to the user in Traditional Chinese (Taiwan).
