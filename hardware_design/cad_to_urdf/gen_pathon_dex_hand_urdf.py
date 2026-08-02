"""Generate the provisional PathOn dexterous hand URDF.

Source CAD:
    hardware_design/Assembly_file_urdf/pathon_dex_hand.step

Design ledger:
    hardware_design/cad_to_urdf/design_ledger.md

This generator intentionally emits a fixed placeholder tree from the STEP
component inventory. The repo does not yet contain verified joint frames, axes,
limits, per-link mesh exports, visual/collision origins, or inertials.
"""

from __future__ import annotations

import argparse
import xml.etree.ElementTree as ET
from pathlib import Path

from cad_urdf_builder import (
    STEP_SOURCE_PATH,
    build_urdf_xml,
    pathon_dex_hand_spec,
    write_conversion_report,
)

REPORT_OUTPUT_PATH = Path(__file__).with_name("pathon_dex_hand_conversion_report.json")


def gen_urdf() -> ET.Element:
    """Return the URDF XML tree expected by the Codex URDF generator."""
    return build_urdf_xml(pathon_dex_hand_spec(STEP_SOURCE_PATH))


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
        description=(
            "Write the provisional PathOn dex hand URDF. Prefer the Codex URDF "
            "launcher for validated generation."
        )
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path(__file__).with_suffix(".urdf"),
        help="URDF output path. Prefer the Codex URDF launcher for validation.",
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=REPORT_OUTPUT_PATH,
        help="Optional CAD-to-URDF conversion report output path.",
    )
    parser.add_argument(
        "--no-report",
        action="store_true",
        help="Skip writing the conversion report when using this direct CLI.",
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Write only the conversion report and leave URDF generation to the validated launcher.",
    )
    args = parser.parse_args()
    spec = pathon_dex_hand_spec(STEP_SOURCE_PATH)
    if args.report_only:
        write_conversion_report(spec, args.report, urdf_path=args.output)
        print(args.report)
        return 0

    _write_urdf(args.output)
    if not args.no_report:
        write_conversion_report(spec, args.report, urdf_path=args.output)
        print(args.report)
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
