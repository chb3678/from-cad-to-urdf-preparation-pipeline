# Architecture

The pipeline should be built around explicit intermediate metadata instead of direct file-to-file conversion.

## High-Level Flow

```text
Input
-> design metadata
-> CAD or mesh processing
-> simulation asset metadata
-> URDF/xacro
-> ROS 2 package
-> validation report
```

## Components

### 1. Input Normalization

Supported inputs may include:

- text descriptions,
- reference images,
- sketches,
- STEP files,
- STL files,
- OBJ files,
- FreeCAD files,
- existing URDF/xacro packages.

The normalized representation should capture:

- units,
- coordinate frame convention,
- source file paths,
- intended object scale,
- known dimensions,
- material or mass assumptions,
- output package name.

### 2. CAD Generation

For generated geometry, the project should prefer parametric source over mesh-only output.

Candidate backends:

- CadQuery for Python-native parametric modeling.
- FreeCAD Python for broader CAD import and export workflows.
- OpenSCAD for simple constructive solid geometry.
- Blender for visualization and selected mesh cleanup tasks.

### 3. Mesh Processing

Mesh processing should produce separate assets for visual and collision use.

Typical operations:

- unit and scale checks,
- mesh repair,
- origin adjustment,
- axis alignment,
- mesh simplification,
- convex decomposition,
- visual and collision export.

Candidate libraries and tools:

- trimesh,
- open3d,
- Blender CLI,
- VHACD or CoACD.

### 4. Simulation Metadata

URDF generation should be driven by structured metadata, not by ad hoc string templates alone.

Metadata should describe:

- links,
- joints,
- parent-child relationships,
- mesh paths,
- visual origins,
- collision origins,
- inertial values,
- joint types,
- joint axes,
- joint limits.

### 5. URDF and xacro Generation

The first version can emit plain URDF for a one-link object. Multi-link and reusable robots should move toward xacro.

Generated files should be deterministic and formatted consistently.

### 6. ROS 2 Package Generation

The package generator should create:

- `package.xml`,
- `CMakeLists.txt`,
- `urdf/`,
- `meshes/visual/`,
- `meshes/collision/`,
- `launch/`,
- `rviz/`,
- optional simulator configuration.

### 7. Validation

Validation should become a first-class output of every run.

Possible checks:

- parse generated XML,
- verify mesh file paths,
- verify package layout,
- run `check_urdf` when available,
- launch `robot_state_publisher` when possible,
- render an RViz screenshot when possible,
- record warnings and assumptions.

## Agent Boundary

The agent should not hide conversion logic inside opaque prose. The agent should:

- select the right deterministic command,
- inspect inputs and outputs,
- ask for missing semantic information,
- keep assumptions visible,
- run validation,
- save a reproducible manifest.

The core conversion tools should remain callable without the agent.
