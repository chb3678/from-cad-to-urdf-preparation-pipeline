# Agent Skill Design

The future agentic skill should orchestrate deterministic tools rather than replacing them.

## Skill Goals

- Generate simple CAD models from descriptions or reference images.
- Convert CAD and mesh assets into ROS 2-ready description packages.
- Make assumptions explicit.
- Ask targeted questions when semantic information is missing.
- Validate the generated result.

## Candidate Skill Commands

- `create_cad_from_description`
- `create_cad_from_image`
- `repair_mesh`
- `simplify_collision_mesh`
- `estimate_inertial_properties`
- `convert_stl_to_single_link_urdf`
- `generate_urdf`
- `generate_ros2_package`
- `validate_urdf_in_rviz`
- `validate_package_in_ros2`

## Expected Inputs

The skill may accept:

- text description,
- image path,
- mesh path,
- CAD file path,
- dimensions,
- material or mass values,
- desired package name,
- target ROS 2 distro,
- simulator target.

## Expected Outputs

The skill should produce:

- generated CAD source when applicable,
- visual meshes,
- collision meshes,
- URDF or xacro,
- ROS 2 package structure,
- validation report,
- manifest of assumptions and tool versions.

## Clarification Strategy

The agent should ask when missing information materially affects simulation quality.

High-value questions:

- What are the real-world units?
- What dimensions are fixed?
- Where should the object frame be?
- Is mass known or should it be estimated?
- Which geometry should be collision-relevant?
- What links and joints exist?
- What is the intended ROS 2 distro or simulator?

The agent should avoid asking for details that can be safely defaulted and recorded as assumptions.

## Validation Strategy

Every generated package should include a validation report with:

- files generated,
- commands run,
- warnings,
- assumptions,
- validation results,
- next recommended manual checks.

## Important Limitation

Arbitrary STL-to-URDF conversion cannot fully infer robot semantics. The skill should support STL as input, but it should not pretend that mesh geometry alone contains all information needed for a high-quality multi-link robot model.
