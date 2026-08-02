# Text to CAD Pipeline

This folder defines the first pipeline layer: natural-language design request to
editable CAD model. URDF export should consume the checked CAD output, not
replace this stage.

## Goal

The pipeline should let a user describe a mechanism in normal language. The AI
then:

1. interprets the design intent;
2. turns that intent into named, editable parameters;
3. creates a feature-based modeling sequence;
4. generates a parametric CAD source and STEP assembly;
5. proves the result passes functionality checks before handoff.

## Stages

### 1. Interpretation

Input is user prose, not user-authored JSON. The AI extracts:

- model type: part, assembly, or mechanism;
- functional requirements;
- dimensions and units;
- unknowns that can be safely assumed;
- unknowns that block modeling;
- target editable CAD handoff.

The user-facing summary should stay readable, but the internal report must be
structured enough to validate.

### 2. Parameter Generation

The AI writes named parameters with units and sources:

- user-specified;
- derived from other parameters;
- assumed with an explicit reason;
- fixed by a standard such as screw clearance.

Parameters must remain close to modeling intent. Prefer names like
`proximal_link_length_mm` and `hinge_pin_diameter_mm` over generic names like
`length_1`.

### 3. Feature Planning

The AI creates an ordered feature sequence before writing CAD source. Each step
must say:

- what operation is used: base solid, extrude, cut, hole, fillet, shell, mirror,
  assembly placement, revolute joint, linear joint, etc.;
- which parameters drive it;
- which part or component it creates or modifies;
- which previous feature steps it depends on.

This keeps the generated CAD source editable instead of becoming an opaque mesh.

### 4. CAD Generation

Primary source should be a parametric Python generator, preferably build123d
when the CAD runtime is available. The generator should return a valid STEP
model through a `gen_step()` function.

The editable handoff should include:

- parametric source file;
- generated STEP or STP file for CAD software import;
- named component labels;
- non-merged bodies/components for assemblies;
- parameter report so the AI or user can regenerate after edits.

For Fusion, SolidWorks, Onshape, and similar tools, STEP is the neutral handoff.
It will not preserve native feature history like a manually authored Fusion
timeline, so the source generator and parameter report remain the true editable
history.

### Reusable CAD Features

`cad_features.py` contains reusable build123d feature templates for mounting
plates, slotted plates, counterbored plates, bearing seats, L-brackets, finger
links, hinge lugs, hinge pins, servo pocket blocks, screw bosses, servo horn
plates, and simple two-link finger assemblies. These are parameterized building
blocks, not fixed final designs: the natural-language layer should choose and
compose them based on the user's requested mechanism, dimensions, and feature
sequence.

`description_to_cad.py` is the first description-driven compiler on top of
those templates. It accepts prose, selects a supported design archetype, extracts
common dimensions and hardware hints, builds the STEP model, and writes the same
functionality report contract as the checked servo-finger example.

Current supported archetypes:

- mounting plates with configurable envelope, holes, and metric screw clearance;
- slotted mounting plates with adjustable capsule slots;
- counterbored mounting plates for recessed screw heads;
- bearing seat blocks with shaft bores;
- right-angle L-brackets with base/wall holes and support ribs;
- servo mount brackets with a base plate, servo pocket block, and screw bosses;
- two-link finger or gripper mechanisms with sampled hinge motion.

### 5. Functionality Check

Before a generated model is accepted, the pipeline must create a functionality
report and pass `functionality_check.py`.

Required gates:

- interpretation is complete enough to model;
- parameters are named, unit-bearing, and source-tagged;
- feature sequence is ordered and dependency-valid;
- editable CAD handoff exists and keeps assembly components separate;
- CAD generation succeeded;
- source editability checks passed;
- static collision/intersection checks passed;
- motion collision checks passed for mechanisms, using mesh-based pose samples.

Motion checks should sample joint poses across each relevant range and fail if
moving parts intersect or unintentionally merge. Contact that is deliberately
designed, such as a pin inside a hinge bore, should be documented as allowed
contact with its own clearance rule.

## Commands

Install the CAD runtime dependencies in the repo venv:

```powershell
cd ..\..
py -3 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r .\hardware_design\text_to_cad\requirements.txt
```

Generate the build123d servo finger STEP and its trimesh functionality report:

```powershell
& .\.venv\Scripts\python.exe .\hardware_design\text_to_cad\motion_collision.py
```

Generate CAD from a natural-language description:

```powershell
& .\.venv\Scripts\python.exe .\hardware_design\text_to_cad\description_to_cad.py --name m3_servo_mount --description "Servo mount bracket with a 90 x 45 x 4 mm base, 23 x 12 x 7 mm pocket, and four M3 screw bosses"
& .\.venv\Scripts\python.exe .\hardware_design\text_to_cad\description_to_cad.py --name ribbed_l_bracket --description "Right angle L-bracket with a 60 x 35 x 4 mm base, 40 mm wall height, M3 holes, and two ribs"
```

The command writes:

```text
hardware_design/text_to_cad/generated/m3_servo_mount.step
hardware_design/text_to_cad/generated/m3_servo_mount_functionality_report.json
hardware_design/text_to_cad/generated/ribbed_l_bracket.step
hardware_design/text_to_cad/generated/ribbed_l_bracket_functionality_report.json
```

Validate the generated report:

```powershell
& .\.venv\Scripts\python.exe .\hardware_design\text_to_cad\functionality_check.py .\hardware_design\text_to_cad\generated\example_servo_finger_functionality_report.json --check-files
```

Validate the included example report:

```powershell
& .\.venv\Scripts\python.exe .\hardware_design\text_to_cad\functionality_check.py .\hardware_design\text_to_cad\examples\servo_finger_functionality_report.json
```

Run the unit tests from this folder:

```powershell
& .\.venv\Scripts\python.exe -m unittest discover -s .\hardware_design\text_to_cad\tests
```

## Runtime Dependencies

The checker uses only the Python standard library. The generated servo finger
example uses build123d/OCP for STEP solid generation and trimesh/numpy for the
first motion collision sampler.

The current motion sampler is intentionally conservative and simple: it samples
link motion with trimesh meshes and checks axis-aligned bounding-box overlap.
This is a first runnable backend, not a full replacement for exact BREP
intersection or a narrow-phase triangle collision engine.
