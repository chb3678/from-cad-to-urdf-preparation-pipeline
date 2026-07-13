"""Generate the provisional PathOn dexterous hand URDF.

Source CAD:
    hardware_design/Assembly_file_urdf/pathon_dex_hand.step

Design ledger:
    hardware_design/cad_to_urdf/design_ledger.md

This generator intentionally emits a fixed placeholder tree. The STEP file
currently gives component labels, but the repo does not yet contain verified
joint frames, axes, limits, mesh exports, mesh units, or inertials.
"""

from __future__ import annotations

import argparse
import xml.etree.ElementTree as ET
from pathlib import Path


ROBOT_NAME = "pathon_dex_hand"
ROOT_LINK = "base_link"

# These labels come from STEP NEXT_ASSEMBLY_USAGE_OCCURRENCE records. Keep the
# names close to CAD until the mechanical naming convention is finalized.
PROVISIONAL_COMPONENT_LINKS = (
    "mc_th",
    "mp_th",
    "pp_th",
    "mp_1",
    "pp_1",
    "mp_2",
    "pp_2",
)


def _add_link(robot: ET.Element, name: str) -> None:
    ET.SubElement(robot, "link", {"name": name})


def _add_fixed_joint(robot: ET.Element, parent: str, child: str) -> None:
    joint = ET.SubElement(
        robot,
        "joint",
        {
            "name": f"{parent}_to_{child}_fixed",
            "type": "fixed",
        },
    )
    ET.SubElement(joint, "parent", {"link": parent})
    ET.SubElement(joint, "child", {"link": child})
    ET.SubElement(joint, "origin", {"xyz": "0 0 0", "rpy": "0 0 0"})


def gen_urdf() -> ET.Element:
    """Return the URDF XML tree expected by the Codex URDF generator."""
    robot = ET.Element("robot", {"name": ROBOT_NAME})
    robot.append(
        ET.Comment(
            "Generated from gen_pathon_dex_hand_urdf.py. "
            "Do not hand-edit this URDF."
        )
    )
    robot.append(
        ET.Comment(
            "Fixed placeholder tree: update design_ledger.md before adding "
            "revolute joints, meshes, collision geometry, or inertials."
        )
    )

    _add_link(robot, ROOT_LINK)
    for link_name in PROVISIONAL_COMPONENT_LINKS:
        _add_link(robot, link_name)
        _add_fixed_joint(robot, ROOT_LINK, link_name)

    return robot


def _indent(element: ET.Element) -> None:
    # ElementTree.indent exists in Python 3.9+ and keeps the generator
    # dependency-free.
    ET.indent(element, space="  ")


def _write_urdf(output_path: Path) -> None:
    robot = gen_urdf()
    _indent(robot)
    output_path.write_text(
        ET.tostring(robot, encoding="unicode", short_empty_elements=True) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Write the provisional PathOn dex hand URDF without validation."
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path(__file__).with_suffix(".urdf"),
        help="URDF output path. Prefer the Codex URDF launcher for validation.",
    )
    args = parser.parse_args()
    _write_urdf(args.output)
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
