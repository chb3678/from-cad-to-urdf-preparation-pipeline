# PathOn Dex Hand URDF Design Ledger

This ledger is the audit trail for converting
`../Assembly_file_urdf/pathon_dex_hand.step` into URDF. Update it before
changing frames, joint origins, axes, limits, mesh scale, geometry, or inertials.

## Robot Metadata

| Field | Value |
|---|---|
| Robot name | `pathon_dex_hand` |
| Current target consumers | Structural URDF validation, RViz / `robot_state_publisher` fixed-tree smoke tests |
| Future target consumers | MoveIt, `ros2_control`, simulation |
| URDF units | meters, kilograms, seconds, radians |
| Frame convention | Provisional REP-103-style intent; exact hand root frame still needs CAD confirmation |
| CAD source | `hardware_design/Assembly_file_urdf/pathon_dex_hand.step` |
| Dimension source | STEP assembly labels plus STEP global length unit; joint transforms and dimensions not yet extracted |
| STEP length unit | Millimeter, detected from `GLOBAL_UNIT_ASSIGNED_CONTEXT` |
| Mesh unit convention | Unknown until per-link visual/collision meshes are exported and checked |

## STEP Component Inventory

`cad_urdf_builder.py` reads the STEP assembly occurrence labels and maps them to
unique URDF-safe link names. Current extracted labels:

| STEP label | Provisional URDF link |
|---|---|
| `base_link` | `base_link` |
| `mc_th` | `mc_th` |
| `mp_th` | `mp_th` |
| `pp_th` | `pp_th` |
| `mp_1` | `mp_1` |
| `pp_1` | `pp_1` |
| `mp_2` | `mp_2` |
| `pp_2` | `pp_2` |

## Link Ledger

| Link | Role | Frame definition | Parent joint | Visual geometry | Collision geometry | Inertial source |
|---|---|---|---|---|---|---|
| `base_link` | Physical root / palm-base placeholder | CAD root frame pending confirmation | none | omitted until per-link mesh export | omitted until collision policy is chosen | omitted until CAD mass properties are exported |
| `mc_th` | Thumb metacarpal placeholder | Coincident with `base_link` until CAD transform is recorded | `base_link_to_mc_th_fixed` | omitted | omitted | omitted |
| `mp_th` | Thumb moving/proximal placeholder | Coincident with `base_link` until CAD transform is recorded | `base_link_to_mp_th_fixed` | omitted | omitted | omitted |
| `pp_th` | Thumb phalanx placeholder | Coincident with `base_link` until CAD transform is recorded | `base_link_to_pp_th_fixed` | omitted | omitted | omitted |
| `mp_1` | Finger 1 moving/proximal placeholder | Coincident with `base_link` until CAD transform is recorded | `base_link_to_mp_1_fixed` | omitted | omitted | omitted |
| `pp_1` | Finger 1 phalanx placeholder | Coincident with `base_link` until CAD transform is recorded | `base_link_to_pp_1_fixed` | omitted | omitted | omitted |
| `mp_2` | Finger 2 moving/proximal placeholder | Coincident with `base_link` until CAD transform is recorded | `base_link_to_mp_2_fixed` | omitted | omitted | omitted |
| `pp_2` | Finger 2 phalanx placeholder | Coincident with `base_link` until CAD transform is recorded | `base_link_to_pp_2_fixed` | omitted | omitted | omitted |

## Joint Ledger

These joints are fixed placeholders. Do not use them as articulation semantics
for control or planning.

| Joint | Type | Parent | Child | Origin xyz/rpy | Axis | Limits | Positive motion | Source |
|---|---|---|---|---|---|---|---|---|
| `base_link_to_mc_th_fixed` | fixed | `base_link` | `mc_th` | `0 0 0` / `0 0 0` | n/a | n/a | n/a | placeholder assumption |
| `base_link_to_mp_th_fixed` | fixed | `base_link` | `mp_th` | `0 0 0` / `0 0 0` | n/a | n/a | n/a | placeholder assumption |
| `base_link_to_pp_th_fixed` | fixed | `base_link` | `pp_th` | `0 0 0` / `0 0 0` | n/a | n/a | n/a | placeholder assumption |
| `base_link_to_mp_1_fixed` | fixed | `base_link` | `mp_1` | `0 0 0` / `0 0 0` | n/a | n/a | n/a | placeholder assumption |
| `base_link_to_pp_1_fixed` | fixed | `base_link` | `pp_1` | `0 0 0` / `0 0 0` | n/a | n/a | n/a | placeholder assumption |
| `base_link_to_mp_2_fixed` | fixed | `base_link` | `mp_2` | `0 0 0` / `0 0 0` | n/a | n/a | n/a | placeholder assumption |
| `base_link_to_pp_2_fixed` | fixed | `base_link` | `pp_2` | `0 0 0` / `0 0 0` | n/a | n/a | n/a | placeholder assumption |

## Geometry Ledger

No visual or collision geometry is emitted yet. The generator deliberately
omits geometry until per-link mesh files and mesh placement are verified. The
next CAD export should
produce one mesh per physical link with:

- mesh filename matching the URDF link name;
- mesh units documented as meters or millimeters;
- mesh origin relative to that link frame;
- simplified collision geometry policy recorded here before emission.

## Inertial Ledger

No inertials are emitted yet. Before simulation or dynamics use, export or
measure:

- mass in kilograms for each physical link;
- center of mass in the link frame;
- inertia tensor in SI units;
- source and confidence for each value.

## Assumption Ledger

| Assumption | Status |
|---|---|
| STEP occurrence labels are stable enough to seed URDF link names. | provisional |
| `base_link` should be the URDF root. | provisional |
| All non-root links are fixed to `base_link` until CAD transforms and joint semantics are verified. | deliberate placeholder |
| STEP source length unit is millimeter. | detected from STEP global unit context |
| Mesh scale is unknown because mesh exports are not present yet. | must verify before adding mesh references |
| Joint axes, limits, and positive-motion signs are unknown. | must verify before adding revolute joints |
| Mass properties are unknown. | must verify before adding inertials |
