"""Parametric build123d source for the text-to-CAD servo finger example.

This file is intentionally editable: parameters live near the top, feature
steps are kept explicit, and `gen_step()` returns a labeled STEP-ready assembly.
"""

from __future__ import annotations

import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


TEXT_TO_CAD_ROOT = Path(__file__).resolve().parents[1]
if str(TEXT_TO_CAD_ROOT) not in sys.path:
    sys.path.insert(0, str(TEXT_TO_CAD_ROOT))

from cad_features import (  # noqa: E402
    Compound,
    Unit,
    export_step,
    make_two_link_finger_assembly,
)


@dataclass(frozen=True)
class ServoFingerParameters:
    proximal_link_length_mm: float = 45.0
    distal_link_length_mm: float = 32.0
    link_width_mm: float = 12.0
    link_thickness_mm: float = 6.0
    hinge_gap_mm: float = 0.0
    hinge_pin_diameter_mm: float = 3.0
    hinge_bore_clearance_mm: float = 0.25
    link_stack_gap_mm: float = 0.4
    hinge_pin_overhang_mm: float = 1.0
    min_flexion_deg: float = 0.0
    max_flexion_deg: float = 90.0
    motion_sample_count: int = 7


PARAMETERS = ServoFingerParameters()


def parameter_report(params: ServoFingerParameters = PARAMETERS) -> list[dict[str, Any]]:
    values = asdict(params)
    user_parameters = {
        "proximal_link_length_mm",
        "distal_link_length_mm",
        "link_width_mm",
        "link_thickness_mm",
        "min_flexion_deg",
        "max_flexion_deg",
    }
    standard_parameters = {"hinge_pin_diameter_mm"}
    report = []
    for name, value in values.items():
        unit = "deg" if name.endswith("_deg") else "count" if name.endswith("_count") else "mm"
        source = (
            "user"
            if name in user_parameters
            else "standard"
            if name in standard_parameters
            else "assumption"
        )
        report.append(
            {
                "name": name,
                "value": value,
                "unit": unit,
                "source": source,
                "editable": True,
            }
        )
    return report


def feature_sequence() -> list[dict[str, Any]]:
    return [
        {
            "id": "proximal_base_solid",
            "operation": "capsule_solid",
            "target": "proximal_link",
            "parameters": [
                "proximal_link_length_mm",
                "link_width_mm",
                "link_thickness_mm",
            ],
            "creates_or_modifies": ["proximal_link"],
            "depends_on": [],
        },
        {
            "id": "proximal_hinge_bore",
            "operation": "cut_hole",
            "target": "proximal_link",
            "parameters": [
                "hinge_pin_diameter_mm",
                "hinge_bore_clearance_mm",
            ],
            "creates_or_modifies": ["proximal_hinge_bore"],
            "depends_on": ["proximal_base_solid"],
        },
        {
            "id": "distal_base_solid",
            "operation": "capsule_solid",
            "target": "distal_link",
            "parameters": [
                "distal_link_length_mm",
                "link_width_mm",
                "link_thickness_mm",
            ],
            "creates_or_modifies": ["distal_link"],
            "depends_on": [],
        },
        {
            "id": "distal_hinge_bore",
            "operation": "cut_hole",
            "target": "distal_link",
            "parameters": [
                "hinge_pin_diameter_mm",
                "hinge_bore_clearance_mm",
            ],
            "creates_or_modifies": ["distal_hinge_bore"],
            "depends_on": ["distal_base_solid"],
        },
        {
            "id": "hinge_pin",
            "operation": "cylinder",
            "target": "hinge_pin",
            "parameters": [
                "hinge_pin_diameter_mm",
                "link_thickness_mm",
                "link_stack_gap_mm",
                "hinge_pin_overhang_mm",
            ],
            "creates_or_modifies": ["hinge_pin"],
            "depends_on": [],
        },
        {
            "id": "assembly_placement",
            "operation": "location_transform",
            "target": "example_servo_finger",
            "parameters": [
                "proximal_link_length_mm",
                "distal_link_length_mm",
                "hinge_gap_mm",
                "link_stack_gap_mm",
            ],
            "creates_or_modifies": [
                "proximal_link",
                "distal_link",
                "hinge_pin",
            ],
            "depends_on": [
                "proximal_hinge_bore",
                "distal_hinge_bore",
                "hinge_pin",
            ],
        },
        {
            "id": "revolute_motion_definition",
            "operation": "revolute_joint_metadata",
            "target": "proximal_to_distal_joint",
            "parameters": [
                "min_flexion_deg",
                "max_flexion_deg",
                "motion_sample_count",
            ],
            "creates_or_modifies": ["proximal_to_distal_joint"],
            "depends_on": ["assembly_placement"],
        },
    ]


def gen_step() -> Compound:
    params = PARAMETERS
    return make_two_link_finger_assembly(
        proximal_length_mm=params.proximal_link_length_mm,
        distal_length_mm=params.distal_link_length_mm,
        link_width_mm=params.link_width_mm,
        link_thickness_mm=params.link_thickness_mm,
        hinge_gap_mm=params.hinge_gap_mm,
        hinge_pin_diameter_mm=params.hinge_pin_diameter_mm,
        hinge_bore_clearance_mm=params.hinge_bore_clearance_mm,
        link_stack_gap_mm=params.link_stack_gap_mm,
        hinge_pin_overhang_mm=params.hinge_pin_overhang_mm,
        label="example_servo_finger",
    )


def write_step(output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    export_step(gen_step(), output_path, unit=Unit.MM)
    return output_path


def main() -> int:
    output_path = Path(__file__).with_suffix(".step")
    print(write_step(output_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
