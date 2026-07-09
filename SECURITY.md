# Security Policy

This project may eventually process untrusted CAD, mesh, image, and archive files. Until a hardened implementation exists, do not treat generated code, external model files, or third-party CAD assets as trusted input.

## Reporting Security Issues

When the repository is public, please report security issues through GitHub private vulnerability reporting if it is enabled. If it is not enabled yet, open a minimal issue that describes the affected area without publishing exploit details.

## Expected Risk Areas

- Parsing untrusted mesh or CAD files.
- Running Blender, FreeCAD, or external mesh tools on untrusted input.
- Executing generated CAD scripts.
- Handling archive extraction paths.
- Loading generated ROS 2 packages into local simulation environments.

## Baseline Safety Goals

- Keep generated source code inspectable.
- Avoid hidden network calls in pipeline commands.
- Use temporary work directories for conversion jobs.
- Validate output paths before writing generated files.
- Document external tools and versions used for a conversion run.
