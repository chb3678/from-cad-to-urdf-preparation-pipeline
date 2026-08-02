# CAD to URDF Pipeline

This folder tracks the conversion path from the CAD assembly in
`../Assembly_file_urdf/pathon_dex_hand.step` to a checked URDF model.

The current state is intentionally conservative: the STEP file exposes useful
component names and a millimeter length unit, but the repo does not yet contain
per-link mesh exports, verified joint frames, joint axes, joint limits, mass
properties, or mesh placement metadata. Until those are added to the design
ledger, the generated URDF keeps CAD components as fixed placeholder links.

## Files

| File | Purpose |
|---|---|
| `step_component_inventory.py` | Reads STEP assembly occurrence labels so CAD component names can be audited before mapping them to URDF links. |
| `cad_urdf_builder.py` | Converts STEP inventory into a conservative URDF spec, fixed placeholder joints, and a conversion report. |
| `design_ledger.md` | Source-of-truth ledger for frames, links, joints, geometry, inertials, and assumptions. |
| `gen_pathon_dex_hand_urdf.py` | Python source of truth for the generated URDF. |
| `pathon_dex_hand.urdf` | Generated artifact. Do not hand-edit; regenerate from `gen_pathon_dex_hand_urdf.py`. |
| `pathon_dex_hand_conversion_report.json` | Generated conversion-state report listing mapped links and unresolved gates. |

## Current Commands

From the repo root:

```powershell
& .\.venv\Scripts\python.exe .\hardware_design\cad_to_urdf\step_component_inventory.py .\hardware_design\Assembly_file_urdf\pathon_dex_hand.step
```

Generate and validate the URDF with the Codex URDF launcher:

```powershell
& .\.venv\Scripts\python.exe C:\Users\huanb\.codex\skills\urdf\scripts\urdf hardware_design/cad_to_urdf/gen_pathon_dex_hand_urdf.py=hardware_design/cad_to_urdf/pathon_dex_hand.urdf
```

Write the CAD-to-URDF conversion report from the same spec layer:

```powershell
& .\.venv\Scripts\python.exe .\hardware_design\cad_to_urdf\gen_pathon_dex_hand_urdf.py --report-only --output .\hardware_design\cad_to_urdf\pathon_dex_hand.urdf --report .\hardware_design\cad_to_urdf\pathon_dex_hand_conversion_report.json
```

Run the CAD-to-URDF unit tests:

```powershell
& .\.venv\Scripts\python.exe -m unittest discover -s .\hardware_design\cad_to_urdf\tests
```

## Next Pipeline Steps

1. In CAD, establish the root frame for `base_link` and confirm the exported STEP
   assembly units.
2. Export each physical link as a separate mesh with stable names matching the
   URDF link ledger.
3. Record joint origins, axes, positive-motion conventions, and limits in
   `design_ledger.md`.
4. Replace fixed placeholder joints in `gen_pathon_dex_hand_urdf.py` with
   verified revolute joints.
5. Add visual meshes, simplified collision geometry, and inertials only after
   their source data is recorded in the ledger.
