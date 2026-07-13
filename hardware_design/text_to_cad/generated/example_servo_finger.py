"""Parametric build123d source for the text-to-CAD servo finger example.

This file is intentionally editable: parameters live near the top, feature
steps are kept explicit, and `gen_step()` returns a labeled STEP-ready assembly.
"""

from __future__ import annotations

import inspect
import platform
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


def _patch_build123d_font_scan() -> None:
    """Avoid a Windows system-font scan crash in build123d 0.11.1.

    build123d imports its text module at package import time. On this machine,
    one system font raises a fontTools exception. The model does not use text,
    so skip only the Windows-specific font folder scan while build123d/text.py
    initializes. Other platform checks continue to report the real OS.
    """

    original_system = platform.system

    def guarded_system() -> str:
        for frame in inspect.stack():
            if str(frame.filename).replace("\\", "/").endswith("build123d/text.py"):
                return "Linux"
        return original_system()

    platform.system = guarded_system


_patch_build123d_font_scan()

from build123d import Box, Compound, Cylinder, Location, Unit, export_step  # noqa: E402


@dataclass(frozen=True)
class ServoFingerParameters:
    proximal_link_length_mm: float = 45.0
    distal_link_length_mm: float = 32.0
    link_width_mm: float = 12.0
    link_thickness_mm: float = 6.0
    hinge_gap_mm: float = 14.0
    hinge_pin_diameter_mm: float = 3.0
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
            "operation": "box",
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
            "id": "distal_base_solid",
            "operation": "box",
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
            "id": "hinge_pin",
            "operation": "cylinder",
            "target": "hinge_pin",
            "parameters": [
                "hinge_pin_diameter_mm",
                "link_thickness_mm",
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
            ],
            "creates_or_modifies": [
                "proximal_link",
                "distal_link",
                "hinge_pin",
            ],
            "depends_on": [
                "proximal_base_solid",
                "distal_base_solid",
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
    proximal = Location(
        (
            -params.proximal_link_length_mm / 2 - params.hinge_gap_mm / 2,
            0,
            0,
        )
    ) * Box(
        params.proximal_link_length_mm,
        params.link_width_mm,
        params.link_thickness_mm,
    )
    proximal.label = "proximal_link"

    distal = Location(
        (
            params.distal_link_length_mm / 2 + params.hinge_gap_mm / 2,
            0,
            0,
        )
    ) * Box(
        params.distal_link_length_mm,
        params.link_width_mm,
        params.link_thickness_mm,
    )
    distal.label = "distal_link"

    hinge_pin = Cylinder(
        params.hinge_pin_diameter_mm / 2,
        params.link_thickness_mm + 2 * params.hinge_pin_overhang_mm,
    )
    hinge_pin.label = "hinge_pin"

    assembly = Compound(
        label="example_servo_finger",
        children=[proximal, distal, hinge_pin],
    )
    return assembly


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
