"""Validate a text-to-CAD functionality report.

The checker is intentionally CAD-kernel independent. It validates that a
pipeline run produced the required interpretation, parameter, feature-plan,
handoff, and validation evidence. Geometry engines should write their measured
results into the report; this script rejects missing or unchecked evidence.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


PASS = "pass"
WARNING = "warning"
FAIL = "fail"
NOT_RUN = "not_run"
NOT_APPLICABLE = "not_applicable"
VALID_STATUSES = {PASS, WARNING, FAIL, NOT_RUN, NOT_APPLICABLE}
CAD_SUFFIXES = {".step", ".stp"}
COLLISION_REPRESENTATIONS = {"brep", "mesh", "brep_and_mesh"}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _status(section: dict[str, Any], path: str, errors: list[str]) -> str:
    status = section.get("status")
    if status not in VALID_STATUSES:
        errors.append(f"{path}.status must be one of {sorted(VALID_STATUSES)}")
        return FAIL
    return status


def _require_mapping(report: dict[str, Any], key: str, errors: list[str]) -> dict[str, Any]:
    value = report.get(key)
    if not isinstance(value, dict):
        errors.append(f"{key} must be an object")
        return {}
    return value


def _require_list(report: dict[str, Any], key: str, errors: list[str]) -> list[Any]:
    value = report.get(key)
    if not isinstance(value, list):
        errors.append(f"{key} must be a list")
        return []
    return value


def _validate_model(model: dict[str, Any], errors: list[str]) -> bool:
    for key in ("name", "kind", "units", "has_motion"):
        if key not in model:
            errors.append(f"model.{key} is required")
    if model.get("kind") not in {"part", "assembly", "mechanism"}:
        errors.append("model.kind must be part, assembly, or mechanism")
    if not isinstance(model.get("has_motion"), bool):
        errors.append("model.has_motion must be a boolean")
    return bool(model.get("has_motion"))


def _validate_interpretation(interpretation: dict[str, Any], errors: list[str]) -> None:
    status = _status(interpretation, "interpretation", errors)
    if status != PASS:
        errors.append("interpretation.status must be pass before CAD generation is accepted")
    if not interpretation.get("summary"):
        errors.append("interpretation.summary is required")
    open_questions = interpretation.get("open_questions", [])
    if not isinstance(open_questions, list):
        errors.append("interpretation.open_questions must be a list")
    elif open_questions:
        errors.append("interpretation.open_questions must be empty for an accepted run")


def _validate_parameters(parameters: list[Any], errors: list[str]) -> None:
    if not parameters:
        errors.append("parameters must include at least one model-driving value")
        return

    seen: set[str] = set()
    for index, raw_parameter in enumerate(parameters):
        path = f"parameters[{index}]"
        if not isinstance(raw_parameter, dict):
            errors.append(f"{path} must be an object")
            continue
        name = raw_parameter.get("name")
        if not isinstance(name, str) or not name:
            errors.append(f"{path}.name is required")
        elif name in seen:
            errors.append(f"{path}.name duplicates parameter {name!r}")
        else:
            seen.add(name)
        if "value" not in raw_parameter:
            errors.append(f"{path}.value is required")
        if not raw_parameter.get("unit"):
            errors.append(f"{path}.unit is required")
        if raw_parameter.get("source") not in {"user", "derived", "assumption", "standard"}:
            errors.append(f"{path}.source must be user, derived, assumption, or standard")


def _validate_feature_sequence(feature_sequence: list[Any], errors: list[str]) -> None:
    if not feature_sequence:
        errors.append("feature_sequence must include at least one feature step")
        return

    seen: set[str] = set()
    for index, raw_step in enumerate(feature_sequence):
        path = f"feature_sequence[{index}]"
        if not isinstance(raw_step, dict):
            errors.append(f"{path} must be an object")
            continue
        step_id = raw_step.get("id")
        if not isinstance(step_id, str) or not step_id:
            errors.append(f"{path}.id is required")
            continue
        if step_id in seen:
            errors.append(f"{path}.id duplicates feature step {step_id!r}")
        dependencies = raw_step.get("depends_on", [])
        if not isinstance(dependencies, list):
            errors.append(f"{path}.depends_on must be a list")
            dependencies = []
        missing_dependencies = [dep for dep in dependencies if dep not in seen]
        if missing_dependencies:
            errors.append(
                f"{path}.depends_on references unknown or later steps: {missing_dependencies}"
            )
        seen.add(step_id)
        for key in ("operation", "target", "creates_or_modifies"):
            if key not in raw_step:
                errors.append(f"{path}.{key} is required")
        if not isinstance(raw_step.get("parameters", []), list):
            errors.append(f"{path}.parameters must be a list")


def _validate_handoff(
    handoff: dict[str, Any],
    model: dict[str, Any],
    report_path: Path,
    check_files: bool,
    errors: list[str],
) -> None:
    status = _status(handoff, "editable_handoff", errors)
    if status != PASS:
        errors.append("editable_handoff.status must be pass")

    source_file = handoff.get("source_file")
    primary_cad_file = handoff.get("primary_cad_file")
    if not isinstance(source_file, str) or not source_file.endswith(".py"):
        errors.append("editable_handoff.source_file must point to a Python CAD source")
    if not isinstance(primary_cad_file, str) or Path(primary_cad_file).suffix.lower() not in CAD_SUFFIXES:
        errors.append("editable_handoff.primary_cad_file must point to a STEP/STP file")

    strategies = handoff.get("strategy", [])
    if not isinstance(strategies, list) or "parametric_source" not in strategies:
        errors.append("editable_handoff.strategy must include parametric_source")
    if not isinstance(handoff.get("component_labels", []), list):
        errors.append("editable_handoff.component_labels must be a list")
    if model.get("kind") in {"assembly", "mechanism"}:
        if handoff.get("non_merged_components") is not True:
            errors.append("editable_handoff.non_merged_components must be true for assemblies")
        if not handoff.get("component_labels"):
            errors.append("assemblies must report component_labels")

    if check_files:
        base = report_path.parent
        for key in ("source_file", "primary_cad_file"):
            value = handoff.get(key)
            if isinstance(value, str) and not (base / value).exists():
                errors.append(f"editable_handoff.{key} does not exist relative to report: {value}")


def _validate_gate_status(gate: dict[str, Any], path: str, errors: list[str]) -> None:
    status = _status(gate, path, errors)
    if status != PASS:
        errors.append(f"{path}.status must be pass")
    checks = gate.get("checks", [])
    if not isinstance(checks, list) or not checks:
        errors.append(f"{path}.checks must include evidence strings")


def _validate_collision_method(
    gate: dict[str, Any],
    path: str,
    *,
    require_mesh: bool,
    errors: list[str],
) -> None:
    method = gate.get("method")
    if not isinstance(method, dict):
        errors.append(f"{path}.method is required")
        return

    backend = method.get("backend")
    if not isinstance(backend, str) or not backend:
        errors.append(f"{path}.method.backend is required")

    representation = method.get("representation")
    if representation not in COLLISION_REPRESENTATIONS:
        errors.append(
            f"{path}.method.representation must be one of {sorted(COLLISION_REPRESENTATIONS)}"
        )
    elif require_mesh and "mesh" not in representation:
        errors.append(f"{path}.method.representation must include mesh for motion checks")

    tolerance = method.get("tolerance_mm")
    if not _is_number(tolerance) or tolerance < 0:
        errors.append(f"{path}.method.tolerance_mm must be a non-negative number")


def _validate_static_collision(gate: dict[str, Any], errors: list[str]) -> None:
    _validate_gate_status(gate, "validation.static_collision", errors)
    _validate_collision_method(
        gate,
        "validation.static_collision",
        require_mesh=False,
        errors=errors,
    )
    intersections = gate.get("intersections", [])
    if not isinstance(intersections, list):
        errors.append("validation.static_collision.intersections must be a list")
    elif intersections:
        errors.append("validation.static_collision.intersections must be empty or explicitly repaired")
    min_clearance = gate.get("minimum_clearance_mm")
    if min_clearance is not None and (not _is_number(min_clearance) or min_clearance < 0):
        errors.append("validation.static_collision.minimum_clearance_mm must be non-negative")


def _validate_motion_collision(
    gate: dict[str, Any],
    has_motion: bool,
    errors: list[str],
) -> None:
    status = _status(gate, "validation.motion_collision", errors)
    required = gate.get("required", has_motion)
    if has_motion:
        if required is not True:
            errors.append("validation.motion_collision.required must be true for moving mechanisms")
        if status != PASS:
            errors.append("validation.motion_collision.status must be pass for moving mechanisms")
        _validate_collision_method(
            gate,
            "validation.motion_collision",
            require_mesh=True,
            errors=errors,
        )
        sampled_joints = gate.get("sampled_joints", [])
        if not isinstance(sampled_joints, list) or not sampled_joints:
            errors.append("validation.motion_collision.sampled_joints must include moving joints")
        sampled_poses = gate.get("sampled_poses")
        if not isinstance(sampled_poses, int) or sampled_poses < 3:
            errors.append("validation.motion_collision.sampled_poses must be at least 3")
    elif status not in {PASS, NOT_APPLICABLE}:
        errors.append("validation.motion_collision must be pass or not_applicable for static models")

    collisions = gate.get("collisions", [])
    if not isinstance(collisions, list):
        errors.append("validation.motion_collision.collisions must be a list")
    elif collisions:
        errors.append("validation.motion_collision.collisions must be empty or explicitly repaired")

    min_clearance = gate.get("minimum_clearance_mm")
    if min_clearance is not None and (not _is_number(min_clearance) or min_clearance < 0):
        errors.append("validation.motion_collision.minimum_clearance_mm must be non-negative")


def _validate_validation(validation: dict[str, Any], has_motion: bool, errors: list[str]) -> None:
    for key in ("cad_generation", "source_editability", "static_collision", "motion_collision"):
        if key not in validation or not isinstance(validation[key], dict):
            errors.append(f"validation.{key} is required")

    if isinstance(validation.get("cad_generation"), dict):
        _validate_gate_status(validation["cad_generation"], "validation.cad_generation", errors)
    if isinstance(validation.get("source_editability"), dict):
        _validate_gate_status(validation["source_editability"], "validation.source_editability", errors)
    if isinstance(validation.get("static_collision"), dict):
        _validate_static_collision(validation["static_collision"], errors)
    if isinstance(validation.get("motion_collision"), dict):
        _validate_motion_collision(validation["motion_collision"], has_motion, errors)


def validate_report(
    report: dict[str, Any],
    *,
    report_path: Path,
    check_files: bool = False,
) -> list[str]:
    errors: list[str] = []

    model = _require_mapping(report, "model", errors)
    interpretation = _require_mapping(report, "interpretation", errors)
    parameters = _require_list(report, "parameters", errors)
    feature_sequence = _require_list(report, "feature_sequence", errors)
    handoff = _require_mapping(report, "editable_handoff", errors)
    validation = _require_mapping(report, "validation", errors)

    has_motion = _validate_model(model, errors)
    _validate_interpretation(interpretation, errors)
    _validate_parameters(parameters, errors)
    _validate_feature_sequence(feature_sequence, errors)
    _validate_handoff(handoff, model, report_path, check_files, errors)
    _validate_validation(validation, has_motion, errors)

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a text-to-CAD functionality report.")
    parser.add_argument("report", type=Path, help="Path to a functionality report JSON file.")
    parser.add_argument(
        "--check-files",
        action="store_true",
        help="Also require source_file and primary_cad_file to exist relative to the report.",
    )
    args = parser.parse_args()

    report = json.loads(args.report.read_text(encoding="utf-8"))
    errors = validate_report(report, report_path=args.report, check_files=args.check_files)
    if errors:
        print("Functionality check: FAILED")
        for error in errors:
            print(f"- {error}")
        return 1

    print("Functionality check: PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
