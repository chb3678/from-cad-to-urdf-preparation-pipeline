# MVP Plan

The MVP should prove one complete path from a simple object description to a ROS 2 package that loads in RViz.

## MVP Pipeline

```text
text description
-> parametric CAD source
-> visual mesh
-> simple collision mesh
-> one-link URDF
-> ROS 2 package
-> validation report
```

## Proposed First Example

A simple bracket, block, or mounting plate with known dimensions:

- rectangular body,
- one or more holes,
- user-provided dimensions,
- user-provided material or mass,
- origin at the center of the base or center of mass.

This is simple enough to validate while still representing a common robotics workflow.

## Acceptance Criteria

The first MVP is complete when the project can:

1. Generate a parametric CAD source file from a structured description.
2. Export a visual mesh.
3. Create a collision mesh or reuse a simplified visual mesh.
4. Generate a valid one-link URDF.
5. Generate a minimal ROS 2 package.
6. Verify that referenced mesh paths exist.
7. Run at least one URDF validation step.
8. Record assumptions in a generated manifest or report.

## Initial CLI Shape

The exact interface can change, but a useful first target is:

```bash
cad2urdf init-example bracket
cad2urdf build examples/bracket.yaml
cad2urdf validate generated/bracket_description
```

## Initial Metadata Shape

```yaml
name: bracket
units: mm
backend: cadquery
origin: center_of_mass
material:
  name: aluminum
  density_kg_m3: 2700
geometry:
  type: mounting_plate
  length: 100
  width: 60
  height: 8
  holes:
    - diameter: 6
      x: -30
      y: 0
    - diameter: 6
      x: 30
      y: 0
output:
  package_name: bracket_description
  format: urdf
```

## Work Items

- Choose CadQuery or FreeCAD as the first backend.
- Define the metadata schema.
- Generate a simple CAD model.
- Export meshes.
- Generate URDF.
- Generate ROS 2 package files.
- Add validation.
- Document install and usage.
