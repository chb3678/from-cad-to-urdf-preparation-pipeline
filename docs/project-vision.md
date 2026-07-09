# Project Vision

From CAD to URDF Preparation Pipeline aims to reduce the manual work required to prepare robotics simulation assets.

Researchers should be able to start from a CAD model, mesh file, image, sketch, or natural-language description and receive a structured ROS 2-ready package that can be inspected, modified, and validated.

## Core Goal

Build a reproducible, agent-assisted pipeline for:

- simple CAD generation,
- CAD and mesh conversion,
- mesh repair and simplification,
- collision mesh preparation,
- inertial estimation,
- URDF or xacro generation,
- ROS 2 package creation,
- validation in robotics tooling.

## Why This Matters

Robotics simulation setup often requires a mix of mechanical design, geometry processing, XML authoring, ROS 2 packaging, and simulator-specific troubleshooting. These tasks are repetitive, but they are not purely mechanical. The user often has to decide:

- which direction is forward,
- where the origin belongs,
- which geometry is visual-only,
- what geometry should be used for collision,
- what the joint axis should be,
- whether mass properties are known or estimated,
- whether the model loads correctly in RViz or Gazebo.

An agentic workflow can help by turning these decisions into explicit metadata, asking focused clarification questions, and validating the generated result.

## Target Users

- Robotics researchers preparing simulation assets.
- Students learning ROS 2 and URDF.
- Lab teams standardizing asset conversion workflows.
- Developers prototyping robot components or end-effectors.

## Preferred Workflow

```text
description, image, CAD, or mesh
-> normalized design metadata
-> parametric CAD source when possible
-> visual mesh export
-> collision mesh generation
-> inertial metadata
-> URDF or xacro
-> ROS 2 package
-> validation report
```

## Non-Goals for the First Version

- Fully automatic multi-link robot inference from arbitrary STL files.
- Production-grade mechanical CAD replacement.
- Guaranteed physical accuracy without user-provided material and mass data.
- Simulator-specific tuning before core URDF generation is reliable.

## Long-Term Direction

The long-term project should support both deterministic command-line tools and an agentic skill interface. The deterministic tools should do the conversion work. The agent should orchestrate, explain assumptions, request missing information, and run validation.
