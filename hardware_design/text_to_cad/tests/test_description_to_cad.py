from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path


TEST_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TEST_ROOT))

from description_to_cad import (  # noqa: E402
    build_functionality_report,
    build_shape,
    compile_description,
    write_design_artifacts,
    write_step,
)
from functionality_check import validate_report  # noqa: E402


class DescriptionToCadTests(unittest.TestCase):
    def test_plate_description_extracts_envelope_and_hardware(self):
        design = compile_description(
            "Make an 80 x 40 x 5 mm mounting plate with four M3 holes.",
            name="test_plate",
        )

        self.assertEqual(design.template, "mounting_plate")
        self.assertEqual(design.model_kind, "part")
        self.assertEqual(design.parameter_value("plate_width_mm"), 80.0)
        self.assertEqual(design.parameter_value("plate_depth_mm"), 40.0)
        self.assertEqual(design.parameter_value("plate_thickness_mm"), 5.0)
        self.assertEqual(design.parameter_value("mounting_hole_count"), 4)
        self.assertEqual(design.parameter_value("mounting_hole_diameter_mm"), 3.4)
        self.assertEqual(getattr(build_shape(design), "label", ""), "mounting_plate")

    def test_servo_mount_description_composes_multiple_components(self):
        design = compile_description(
            "Servo mount bracket with a 90 x 45 x 4 mm base, "
            "23 x 12 x 7 mm pocket, and four M3 screw bosses.",
            name="test_servo_mount",
        )

        self.assertEqual(design.template, "servo_mount")
        self.assertEqual(design.model_kind, "assembly")
        self.assertIn("servo_pocket_block", design.component_labels)
        self.assertIn("screw_boss_4", design.component_labels)
        self.assertEqual(design.parameter_value("servo_pocket_width_mm"), 23.0)
        hole_count = next(
            parameter for parameter in design.parameters if parameter.name == "mounting_hole_count"
        )
        self.assertEqual(hole_count.source, "user")
        self.assertGreaterEqual(
            design.parameter_value("servo_block_width_mm"),
            design.parameter_value("servo_pocket_width_mm") + 8.0,
        )

    def test_finger_description_remains_motion_checked_mechanism(self):
        design = compile_description(
            "Two-link gripper finger with 50 mm proximal, 35 mm distal, "
            "14 mm width, 6 mm thickness, M3 pin, and 80 degree flexion.",
            name="test_finger",
        )

        self.assertEqual(design.template, "two_link_finger")
        self.assertEqual(design.model_kind, "mechanism")
        self.assertTrue(design.has_motion)
        self.assertEqual(design.parameter_value("proximal_link_length_mm"), 50.0)
        self.assertEqual(design.parameter_value("distal_link_length_mm"), 35.0)
        self.assertEqual(design.parameter_value("max_flexion_deg"), 80.0)

    def test_slotted_plate_description_selects_slot_template(self):
        design = compile_description(
            "Make a 90 x 45 x 4 mm slotted mounting plate with two 18 x 4.5 mm slots.",
            name="test_slotted_plate",
        )

        self.assertEqual(design.template, "slotted_mounting_plate")
        self.assertEqual(design.parameter_value("slot_count"), 2)
        self.assertEqual(design.parameter_value("slot_length_mm"), 18.0)
        self.assertEqual(design.parameter_value("slot_width_mm"), 4.5)
        self.assertEqual(getattr(build_shape(design), "label", ""), "slotted_mounting_plate")

    def test_bearing_seat_description_selects_bearing_template(self):
        design = compile_description(
            "Bearing seat block with a 42 x 34 x 10 mm body, "
            "22 x 7 mm bearing pocket, and 8 mm shaft hole.",
            name="test_bearing_seat",
        )

        self.assertEqual(design.template, "bearing_seat")
        self.assertEqual(design.parameter_value("bearing_outer_diameter_mm"), 22.0)
        self.assertEqual(design.parameter_value("bearing_depth_mm"), 7.0)
        self.assertEqual(design.parameter_value("shaft_diameter_mm"), 8.0)
        self.assertEqual(getattr(build_shape(design), "label", ""), "bearing_seat_block")

    def test_l_bracket_description_selects_ribbed_bracket_template(self):
        design = compile_description(
            "Right angle L-bracket with a 60 x 35 x 4 mm base, "
            "40 mm wall height, M3 holes, and two ribs.",
            name="test_l_bracket",
        )

        self.assertEqual(design.template, "l_bracket")
        self.assertEqual(design.parameter_value("bracket_width_mm"), 60.0)
        self.assertEqual(design.parameter_value("wall_height_mm"), 40.0)
        self.assertEqual(design.parameter_value("mounting_hole_diameter_mm"), 3.4)
        self.assertEqual(design.parameter_value("rib_count"), 2)
        self.assertEqual(getattr(build_shape(design), "label", ""), "l_bracket")

    def test_generated_description_report_satisfies_contract(self):
        description = (
            "Servo mount bracket with an 88 x 44 x 4 mm base, "
            "22 x 12 x 7 mm pocket, and four M3 holes."
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            output_dir = Path(temp_dir)
            step_path, report_path = write_design_artifacts(
                description,
                output_dir=output_dir,
                name="contract_servo_mount",
            )
            report = json.loads(report_path.read_text(encoding="utf-8"))
            errors = validate_report(report, report_path=report_path, check_files=True)

            self.assertEqual(errors, [])
            self.assertTrue(step_path.exists())
            self.assertGreater(step_path.stat().st_size, 0)

    def test_motion_description_report_satisfies_contract(self):
        design = compile_description(
            "Two-link servo finger with 45 x 12 x 6 mm proximal link, "
            "32 mm distal link, M3 pin, and 90 degree flexion.",
            name="contract_servo_finger",
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            step_path = Path(temp_dir) / "contract_servo_finger.step"
            self.assertEqual(design.parameter_value("proximal_link_length_mm"), 45.0)
            self.assertEqual(design.parameter_value("link_width_mm"), 12.0)
            self.assertEqual(design.parameter_value("link_thickness_mm"), 6.0)
            write_step(step_path, design.source_description, name=design.name)
            report = build_functionality_report(
                design,
                source_path=TEST_ROOT / "description_to_cad.py",
                step_path=step_path,
            )
            errors = validate_report(
                report,
                report_path=Path(temp_dir) / "contract_servo_finger_report.json",
            )

            self.assertEqual(errors, [])
            self.assertEqual(report["validation"]["motion_collision"]["status"], "pass")


if __name__ == "__main__":
    unittest.main()
