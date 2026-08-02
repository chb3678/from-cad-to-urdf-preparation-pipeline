"""Reusable helpers for conservative CAD-to-URDF conversion.

The builder intentionally separates structural URDF generation from spatial
claims. STEP labels are safe enough to seed link names; joint origins, axes,
mesh placement, and inertials are not emitted until the design ledger records
verified source data.
"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from step_component_inventory import read_occurrences


ROBOT_NAME = "pathon_dex_hand"
ROOT_LINK = "base_link"
URDF_UNITS = "meters"
REPO_ROOT = Path(__file__).resolve().parents[2]
STEP_SOURCE_PATH = Path(__file__).resolve().parents[1] / "Assembly_file_urdf" / "pathon_dex_hand.step"

PREFERRED_PATHON_LINK_ORDER = (
    "base_link",
    "mc_th",
    "mp_th",
    "pp_th",
    "mp_1",
    "pp_1",
    "mp_2",
    "pp_2",
)

UNRESOLVED_CONVERSION_GATES = (
    "root frame orientation and handedness",
    "per-link CAD transforms relative to parent frames",
    "joint origins, axes, limits, and positive-motion signs",
    "per-link visual mesh exports and mesh units",
    "collision geometry policy",
    "mass, center-of-mass, and inertia tensors",
)

GLOBAL_UNIT_CONTEXT_RE = re.compile(
    r"GLOBAL_UNIT_ASSIGNED_CONTEXT\s*\(\((?P<ids>#[\d,\s#]+)\)\)",
    re.DOTALL,
)
STEP_ENTITY_RE = re.compile(r"#(?P<id>\d+)\s*=\s*\((?P<body>.*?)\)\s*;", re.DOTALL)


@dataclass(frozen=True)
class CadLinkSpec:
    name: str
    cad_label: str
    role: str
    is_root: bool = False

    def to_report(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "cad_label": self.cad_label,
            "role": self.role,
            "is_root": self.is_root,
        }


@dataclass(frozen=True)
class UrdfJointSpec:
    name: str
    joint_type: str
    parent: str
    child: str
    origin_xyz_m: tuple[float, float, float]
    origin_rpy_rad: tuple[float, float, float]
    source: str

    def to_report(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "type": self.joint_type,
            "parent": self.parent,
            "child": self.child,
            "origin_xyz_m": list(self.origin_xyz_m),
            "origin_rpy_rad": list(self.origin_rpy_rad),
            "source": self.source,
        }


@dataclass(frozen=True)
class CadToUrdfSpec:
    robot_name: str
    root_link: str
    step_source: Path
    step_length_unit: str
    links: tuple[CadLinkSpec, ...]
    joints: tuple[UrdfJointSpec, ...]
    unresolved_gates: tuple[str, ...]

    def to_report(self) -> dict[str, Any]:
        return {
            "pipeline_version": 1,
            "robot": {
                "name": self.robot_name,
                "root_link": self.root_link,
                "urdf_units": URDF_UNITS,
            },
            "cad_source": {
                "step_file": _display_path(self.step_source),
                "step_length_unit": self.step_length_unit,
            },
            "links": [link.to_report() for link in self.links],
            "joints": [joint.to_report() for joint in self.joints],
            "conversion_state": {
                "status": "structural_placeholder",
                "checks": [
                    "STEP occurrence labels were mapped to unique URDF links",
                    "URDF graph is a connected fixed tree",
                    "Generated URDF must pass the Codex URDF launcher validation before use",
                ],
                "unresolved_gates": list(self.unresolved_gates),
            },
        }


def _display_path(path: Path) -> str:
    resolved = path.resolve()
    try:
        return resolved.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return resolved.as_posix()


def sanitize_urdf_name(raw_name: str) -> str:
    """Convert a CAD occurrence label into a stable URDF-safe name."""

    name = str(raw_name).strip().removesuffix(":1")
    name = re.sub(r"[^A-Za-z0-9_]+", "_", name).strip("_")
    if not name:
        raise ValueError(f"CAD label {raw_name!r} cannot be converted to a URDF name")
    if name[0].isdigit():
        name = f"link_{name}"
    return name


def read_step_length_unit(step_path: Path) -> str:
    """Return the STEP length unit from the assigned global unit context."""

    text = step_path.read_text(encoding="utf-8", errors="replace")
    context_match = GLOBAL_UNIT_CONTEXT_RE.search(text)
    if context_match is None:
        return "unknown"

    context_ids = re.findall(r"#(\d+)", context_match.group("ids"))
    entity_by_id = {match.group("id"): match.group("body") for match in STEP_ENTITY_RE.finditer(text)}
    for entity_id in context_ids:
        body = entity_by_id.get(entity_id, "")
        if "LENGTH_UNIT" not in body:
            continue
        compact = re.sub(r"\s+", "", body)
        if "SI_UNIT(.MILLI.,.METRE.)" in compact:
            return "millimeter"
        if "SI_UNIT($,.METRE.)" in compact:
            return "meter"
        return "unknown"
    return "unknown"


def link_specs_from_step(step_path: Path, *, root_link: str = ROOT_LINK) -> tuple[CadLinkSpec, ...]:
    occurrences = read_occurrences(step_path)
    if not occurrences:
        raise ValueError(f"No STEP assembly occurrences found in {step_path}")

    labels_by_name: dict[str, str] = {}
    for occurrence in occurrences:
        cad_label = occurrence["label"]
        link_name = sanitize_urdf_name(cad_label)
        previous_label = labels_by_name.get(link_name)
        if previous_label is not None:
            raise ValueError(
                f"STEP labels {previous_label!r} and {cad_label!r} both map to {link_name!r}"
            )
        labels_by_name[link_name] = cad_label

    if root_link not in labels_by_name:
        raise ValueError(f"Expected root link {root_link!r} is missing from STEP inventory")

    ordered_names = [
        link_name for link_name in PREFERRED_PATHON_LINK_ORDER if link_name in labels_by_name
    ]
    ordered_names.extend(
        link_name for link_name in labels_by_name if link_name not in set(ordered_names)
    )

    return tuple(
        CadLinkSpec(
            name=link_name,
            cad_label=labels_by_name[link_name],
            role="physical root / palm-base placeholder"
            if link_name == root_link
            else "physical CAD component placeholder",
            is_root=link_name == root_link,
        )
        for link_name in ordered_names
    )


def fixed_placeholder_joints(
    links: tuple[CadLinkSpec, ...],
    *,
    root_link: str = ROOT_LINK,
) -> tuple[UrdfJointSpec, ...]:
    return tuple(
        UrdfJointSpec(
            name=f"{root_link}_to_{link.name}_fixed",
            joint_type="fixed",
            parent=root_link,
            child=link.name,
            origin_xyz_m=(0.0, 0.0, 0.0),
            origin_rpy_rad=(0.0, 0.0, 0.0),
            source="placeholder until CAD transform and joint semantics are verified",
        )
        for link in links
        if link.name != root_link
    )


def pathon_dex_hand_spec(step_path: Path = STEP_SOURCE_PATH) -> CadToUrdfSpec:
    links = link_specs_from_step(step_path, root_link=ROOT_LINK)
    return CadToUrdfSpec(
        robot_name=ROBOT_NAME,
        root_link=ROOT_LINK,
        step_source=step_path,
        step_length_unit=read_step_length_unit(step_path),
        links=links,
        joints=fixed_placeholder_joints(links, root_link=ROOT_LINK),
        unresolved_gates=UNRESOLVED_CONVERSION_GATES,
    )


def _format_vector(values: tuple[float, float, float]) -> str:
    return " ".join(f"{value:g}" for value in values)


def _add_link(robot: ET.Element, spec: CadLinkSpec) -> None:
    link = ET.SubElement(robot, "link", {"name": spec.name})
    link.append(ET.Comment(f"CAD occurrence: {spec.cad_label}"))


def _add_fixed_joint(robot: ET.Element, spec: UrdfJointSpec) -> None:
    joint = ET.SubElement(robot, "joint", {"name": spec.name, "type": spec.joint_type})
    ET.SubElement(joint, "parent", {"link": spec.parent})
    ET.SubElement(joint, "child", {"link": spec.child})
    ET.SubElement(
        joint,
        "origin",
        {
            "xyz": _format_vector(spec.origin_xyz_m),
            "rpy": _format_vector(spec.origin_rpy_rad),
        },
    )


def build_urdf_xml(spec: CadToUrdfSpec) -> ET.Element:
    """Build a conservative URDF tree from a CAD conversion spec."""

    robot = ET.Element("robot", {"name": spec.robot_name})
    robot.append(
        ET.Comment(
            "Generated from gen_pathon_dex_hand_urdf.py via cad_urdf_builder.py. "
            "Do not hand-edit this URDF."
        )
    )
    robot.append(
        ET.Comment(
            "Structural placeholder: STEP labels seed links, but verified CAD "
            "transforms, joints, meshes, collision geometry, and inertials are pending."
        )
    )
    robot.append(ET.Comment(f"STEP length unit detected: {spec.step_length_unit}"))

    for link in spec.links:
        _add_link(robot, link)
    for joint in spec.joints:
        _add_fixed_joint(robot, joint)
    return robot


def build_conversion_report(
    spec: CadToUrdfSpec,
    *,
    urdf_path: Path | None = None,
) -> dict[str, Any]:
    report = spec.to_report()
    if urdf_path is not None:
        report["urdf_output"] = {
            "path": _display_path(urdf_path),
            "source_of_truth": "gen_pathon_dex_hand_urdf.py",
        }
    return report


def write_conversion_report(
    spec: CadToUrdfSpec,
    output_path: Path,
    *,
    urdf_path: Path | None = None,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    report = build_conversion_report(spec, urdf_path=urdf_path)
    output_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return output_path
