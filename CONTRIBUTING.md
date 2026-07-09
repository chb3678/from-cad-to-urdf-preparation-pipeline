# Contributing

This project is in the planning and early prototype phase. Contributions should help make the pipeline more reproducible, testable, and useful for robotics research.

## Current Priorities

1. Define a minimal one-link CAD-to-URDF workflow.
2. Build a deterministic prototype around CadQuery or FreeCAD.
3. Generate ROS 2 package structure from structured metadata.
4. Validate generated URDF assets with automated checks.
5. Document assumptions, limitations, and failure modes.

## Contribution Guidelines

- Keep examples small and reproducible.
- Prefer parametric CAD source over mesh-only examples when possible.
- Separate visual meshes from collision meshes.
- Record units, coordinate frames, mass assumptions, and validation steps.
- Avoid adding large generated artifacts unless they are essential examples.
- Add tests or validation scripts for behavior that changes generated files.

## Development Notes

Implementation details are still being decided. See:

- [Project vision](docs/project-vision.md)
- [Architecture](docs/architecture.md)
- [MVP plan](docs/mvp-plan.md)
- [Roadmap](docs/roadmap.md)

## License

By contributing, you agree that your contribution will be licensed under the MIT License.
