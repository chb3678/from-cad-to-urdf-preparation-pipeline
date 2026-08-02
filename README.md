# From CAD to URDF Preparation Pipeline

An open-source project for building an agent-assisted pipeline that turns CAD models, mesh assets, and simple design descriptions into simulation-ready URDF/xacro assets for ROS 2 robotics workflows.

## Status

Early prototype implementation.

This repository now contains the first reproducible text-to-CAD and CAD-to-URDF preparation scaffolds under [`hardware_design/`](hardware_design/). The text-to-CAD layer can generate editable build123d STEP models from supported prose descriptions, runs functionality checks, and keeps a fixed servo-finger mechanism as the motion-collision regression example. The CAD-to-URDF layer includes a provisional URDF generation scaffold for a source STEP assembly.

## Problem

Robotics researchers often spend hours or days preparing assets for simulation:

- converting CAD files into mesh formats,
- cleaning and simplifying visual and collision meshes,
- estimating mass and inertia values,
- defining link frames and joint axes,
- writing URDF or xacro files,
- creating ROS 2 package structure,
- validating the model in RViz or a simulator.

Existing conversion tools help with parts of this process, but the full workflow still requires semantic decisions that are difficult to automate with a simple file converter.

## Vision

The long-term goal is an end-to-end pipeline:

```text
description or image
-> parametric CAD
-> mesh export and cleanup
-> collision and inertial preparation
-> URDF or xacro generation
-> ROS 2 package integration
-> simulator validation
```

The agentic layer should help with the decisions that plain conversion tools cannot infer reliably:

- missing dimensions,
- coordinate frames,
- assembly structure,
- link and joint semantics,
- collision geometry simplification,
- inertial properties,
- validation feedback.

## MVP Scope

The first working version should handle a single rigid object:

```text
text description
-> CadQuery or FreeCAD model
-> mesh export
-> one-link URDF
-> ROS 2 package
-> RViz validation
```

This deliberately avoids multi-link joint inference until the base asset pipeline is reliable.

## Repository Structure

```text
.
|-- docs/
|   |-- architecture.md
|   |-- agent-skill-design.md
|   |-- mvp-plan.md
|   |-- project-log.md
|   |-- project-vision.md
|   `-- roadmap.md
|-- examples/
|   `-- README.md
|-- hardware_design/
|   |-- Assembly_file_urdf/
|   |-- cad_to_urdf/
|   `-- text_to_cad/
|-- CONTRIBUTING.md
|-- LICENSE
|-- README.md
`-- SECURITY.md
```

## Prototype Quickstart

From the repository root on Windows:

```powershell
py -3 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r .\hardware_design\text_to_cad\requirements.txt
& .\.venv\Scripts\python.exe .\hardware_design\text_to_cad\description_to_cad.py --name m3_servo_mount --description "Servo mount bracket with a 90 x 45 x 4 mm base, 23 x 12 x 7 mm pocket, and four M3 screw bosses"
& .\.venv\Scripts\python.exe .\hardware_design\text_to_cad\motion_collision.py
& .\.venv\Scripts\python.exe .\hardware_design\text_to_cad\functionality_check.py .\hardware_design\text_to_cad\generated\example_servo_finger_functionality_report.json --check-files
& .\.venv\Scripts\python.exe C:\Users\huanb\.codex\skills\urdf\scripts\urdf hardware_design/cad_to_urdf/gen_pathon_dex_hand_urdf.py=hardware_design/cad_to_urdf/pathon_dex_hand.urdf
& .\.venv\Scripts\python.exe .\hardware_design\cad_to_urdf\gen_pathon_dex_hand_urdf.py --report-only --output .\hardware_design\cad_to_urdf\pathon_dex_hand.urdf --report .\hardware_design\cad_to_urdf\pathon_dex_hand_conversion_report.json
```

Open the generated STEP in Fusion or another CAD tool:

```text
hardware_design/text_to_cad/generated/m3_servo_mount.step
hardware_design/text_to_cad/generated/example_servo_finger.step
hardware_design/cad_to_urdf/pathon_dex_hand.urdf
```

## Planned Components

- CAD generation and editing using CadQuery, FreeCAD, or related parametric CAD tools.
- Mesh repair, cleanup, simplification, and collision preparation.
- URDF and xacro generation from structured link, joint, mesh, and inertial metadata.
- ROS 2 package generation.
- Validation through URDF parsing, ROS 2 tooling, RViz, and later Gazebo or other simulators.
- Codex skill packaging after the prototype workflow is stable.

## Design Principle

STL-to-URDF conversion is useful, but STL is not enough for high-quality robotics simulation. STL files do not encode joints, axes, origins, assembly hierarchy, mass properties, or simulation intent.

This project treats STL conversion as one supported path, not the whole product. The preferred path is reproducible, semantic, and validation-driven.

## Contributing

Contributions are welcome once the repository is published. Start with [CONTRIBUTING.md](CONTRIBUTING.md) and the current [roadmap](docs/roadmap.md).

## License

MIT License. See [LICENSE](LICENSE).
