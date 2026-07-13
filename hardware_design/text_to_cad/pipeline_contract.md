# Text to CAD Pipeline Contract

This contract defines what a generated CAD job must produce before the model can
be treated as ready for downstream URDF, simulation, or user CAD editing.

## Inputs

User input stays natural-language first. The AI may convert it into internal
structured data, but users should not be required to provide JSON.

Minimum input facts:

- requested object or mechanism;
- rough size, fit target, or reference dimensions;
- moving interfaces, if any;
- output goal: visual design, CAD edit handoff, fabrication, simulation, or URDF.

If no dimensions or fit targets exist, the AI should ask one focused question
instead of fabricating a precise model.

## Internal Outputs

Each pipeline run should create these artifacts:

| Artifact | Purpose |
|---|---|
| CAD brief | Human-readable interpretation of the request. |
| Parameter report | Named parameters, units, sources, and assumptions. |
| Feature plan | Ordered sequence of modeling operations. |
| CAD source | Parametric source with `gen_step()` and named dimensions. |
| STEP/STP output | Neutral editable CAD handoff. |
| Validation report | Machine-checkable functionality report. |

## AI Roles

The AI can be split into three responsibilities:

| Role | Responsibility | Must not do |
|---|---|---|
| Interpreter | Extract intent, dimensions, constraints, and assumptions. | Hide blocking unknowns. |
| Feature planner | Convert parameters into a source-level modeling sequence. | Skip directly to mesh-only geometry. |
| Validator | Check generated artifacts and motion/collision reports. | Mark unchecked geometry as passed. |

## Editable CAD Requirements

A release candidate must satisfy all of these:

- CAD source is checked in or otherwise saved beside the generated model.
- Primary export is STEP/STP, not STL-only.
- Parameters are named by physical meaning.
- Assembly children have stable labels.
- Separate parts remain separate components/bodies unless a merge is intentional.
- Motion datums and joint axes are represented in source, not only visually
  implied.

## Feature Sequence Requirements

Each feature step needs:

- unique `id`;
- operation name;
- target part/component;
- parameters used;
- created or modified geometry labels;
- dependencies on previous feature steps.

The sequence should be deterministic enough that another model or engineer can
rebuild the same source without reverse-engineering the final mesh.

## Functionality Gates

The final report must pass these gates:

| Gate | Pass condition |
|---|---|
| Interpretation | Request is understood and blocking questions are resolved. |
| Parameters | All model-driving values have names, units, values, and sources. |
| Feature sequence | Steps are ordered, unique, and dependency-valid. |
| CAD generation | Parametric source generated the STEP/STP output successfully. |
| Source editability | A user can edit parameters/source and regenerate. |
| Static separation | Assembly parts are not unintentionally intersecting or merged. |
| Motion collision | Moving mechanisms were sampled across their joint ranges with no unintended collisions. |

For a non-moving single part, motion collision can be `not_applicable`. For a
hand, gripper, hinge, slider, linkage, or any other mechanism, motion collision
must be `pass`.

## Motion Collision Policy

For moving assemblies, validate motion at multiple poses:

- lower joint limit;
- upper joint limit;
- neutral or nominal pose;
- intermediate samples sufficient for the motion range;
- coupled joint poses when coupling exists.

The report should include:

- joints sampled;
- number of poses;
- collision method and representation, such as mesh or BREP-plus-mesh;
- collisions found;
- minimum clearance;
- allowed contacts, if any;
- unresolved limitations.

Parts "not merging" means:

- separate components remain separate in the assembly tree;
- boolean unions are not used between parts that should move independently;
- mesh/BREP intersection is absent except for explicitly allowed contact;
- motion samples do not create volume overlap.
