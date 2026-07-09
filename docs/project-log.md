# Project Log

## 2026-07-09

Initial project direction:

- Build a public, open-source project named "From CAD to URDF Preparation Pipeline".
- Focus on robotics research workflows where manual CAD, mesh, URDF, and ROS 2 package preparation can take hours or days.
- Treat STL-to-URDF conversion as useful but incomplete because STL lacks semantic robot information.
- Prefer a full pipeline from description or image to parametric CAD, mesh cleanup, URDF/xacro generation, ROS 2 packaging, and validation.
- Start with a narrow MVP before expanding to multi-link robots and image-guided CAD generation.

Initial recommended MVP:

```text
single rigid object description
-> CadQuery or FreeCAD model
-> mesh export
-> simple collision mesh
-> one-link URDF
-> ROS 2 package
-> RViz preview
```

Initial decomposition:

- CAD generation and editing.
- Simulation asset preparation.
- URDF/xacro generation.
- ROS 2 package integration.
- Validation and reporting.

Initial open questions:

- Which CAD backend should be first?
- Which ROS 2 distro should be the baseline?
- Should the first implementation target Windows, WSL, Docker, or Linux?
- Should xacro be used from the beginning?
- Which simulator should be prioritized after RViz?
