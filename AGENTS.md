# Agent instructions

## Responsibility

Advance the X96max+ (S905X3) port toward an Apple-TV-like system via the UniXNU
route: evidence first, then a Mu-Silicium UEFI firmware, a new
`UniXNU-s905x3-common` SoC layer, an `UniXNU-x96maxplus` device layer, and
eventually a tvOS OS profile. This file mirrors the UniXNU convention
(see `notes/01-UniXNU的AI开发痕迹与流程.md`): it is the entry point every
agent reads before working here.

## Required reading

1. This project's `README.md`, `METHOD.md`, `PLAN.md`, `PORTING-RECORD.md`.
2. The canonical evidence and findings indexes in the parent project:
   `~/workspace/tvbox/evidence/EVIDENCE.md`, `~/workspace/tvbox/findings/FINDINGS.md`.
   Scan document names in `~/workspace/tvbox/notes/` and this project's `notes/`;
   read any whose name matches the task before acting (standing rule 5).
3. For UniXNU work: the UniXNU clone at `~/workspace/tvbox/src/UniXNU/` —
   root `AGENTS.md` ("See docs."), then per task: `docs/porting/soc-support.md`,
   `docs/porting/steps.md`, `docs/porting/records.md`,
   `docs/porting/uefi-firmware.md`, `docs/porting/bring-up.md`,
   `docs/concepts/boot-chain.md`, `examples/device/AGENTS.md`.
   Read a component's own `AGENTS.md` before editing that component.
4. For board facts: the user's own porting record on their PC,
   `D:\opoocode\X96max+\fxjl\` (copies of the 14 process documents are in
   `~/workspace/tvbox/work/fxjl-docs/`), and `~/workspace/tvbox/work/LOS24BF-root/`.

## Evidence discipline

- Every conclusion cites evidence numbers (E####); insufficient evidence is
  labeled 假设 with the missing input named. Register new evidence/findings in
  the tvbox indexes — numbering is shared, never reuse a number.
- Read reference files in full; when reading in segments, record read/unread
  ranges in the note header.
- Correct errors promptly when new evidence confirms them: fix in place with
  date, new evidence number and the original error, and update every document
  that relied on the error. Without evidence, mark 待复核 instead.
- Report host/build results and hardware observations separately, with the
  commands, revisions, and inputs used (UniXNU AGENTS convention).

## Hardware safety

- Originals are read-only: `tvbox/bf/`, `tvbox/bf-slimbox-coreelec/`, and files
  on the user's PC. Work on copies in `work/`.
- Anything run on the user's PC is announced first and runs only after the
  user agrees; working files go to `D:\caogao`, never C:.
- Any write to the box (partitions, CE_FLASH, env) needs a rollback plan and
  the user's confirmation first. Serial sessions start read-only.
- UART: 3 wires only (GND, TX↔RX crossed), never connect 3.3V
  (see `tvbox/work/fxjl-docs/UART-SOP.md`).

## Porting record

Update `PORTING-RECORD.md` with every code or configuration change: the
affected area's findings or evidence, its completion level
(planned → implemented → host-verified → device-verified), limits, and the
next concrete action.
