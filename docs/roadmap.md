# Roadmap

## Phase 0: Project Foundation

- Publish the project repository.
- Document vision, architecture, MVP, and contribution guidelines.
- Decide the initial open-source license.
- Choose the first CAD backend.
- Define supported operating environments.

## Phase 1: One-Link Asset Pipeline

- Generate a simple object from structured metadata.
- Export a visual mesh.
- Generate a basic collision mesh.
- Estimate or accept mass and inertia.
- Generate one-link URDF.
- Generate a ROS 2 package.
- Validate with XML parsing and available ROS 2 tools.

## Phase 2: Mesh-First Conversion

- Accept STL and OBJ input.
- Detect units and bounding boxes.
- Repair common mesh issues.
- Simplify collision meshes.
- Generate a one-link URDF from existing mesh assets.
- Produce a conversion manifest with assumptions.

## Phase 3: Multi-Link Models

- Support explicit link and joint metadata.
- Generate xacro.
- Support revolute, continuous, prismatic, fixed, and planar joints where appropriate.
- Add joint limits and axes.
- Add optional `ros2_control` skeletons.

## Phase 4: Agentic CAD Generation

- Generate simple CAD from natural language.
- Ask focused clarification questions for missing dimensions.
- Support image or sketch reference workflows.
- Render preview images for review.
- Iterate on generated CAD before URDF export.

## Phase 5: Simulation Targets

- Improve RViz validation.
- Add Gazebo or modern Gazebo support.
- Add simulator-specific launch files.
- Investigate MuJoCo export pathways if useful for research users.

## Phase 6: Codex Skill Packaging

- Package the stable pipeline as an agentic Codex skill.
- Expose commands for CAD generation, mesh repair, URDF generation, ROS 2 package creation, and validation.
- Keep deterministic CLI tools available underneath the skill.

## Open Decisions

- CadQuery, FreeCAD, or both for the first backend.
- Plain URDF first or xacro from the beginning.
- Windows, WSL, Docker, or native Linux as the first supported environment.
- ROS 2 Jazzy as baseline or a broader distro matrix.
- RViz-only validation first or Gazebo validation in the MVP.
