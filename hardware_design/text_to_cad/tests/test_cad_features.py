from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path


TEST_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TEST_ROOT))

from cad_features import (  # noqa: E402
    Unit,
    circular_hole_pattern,
    export_step,
    make_bearing_seat_block,
    make_counterbored_mounting_plate,
    make_finger_link,
    make_hinge_lug,
    make_hinge_pin,
    make_l_bracket,
    make_mounting_plate,
    make_screw_boss,
    make_servo_horn_plate,
    make_servo_pocket_block,
    make_slotted_mounting_plate,
    make_two_link_finger_assembly,
    rectangular_hole_pattern,
)


class CadFeatureTemplateTests(unittest.TestCase):
    def assert_exports_step(self, shape) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            output_path = Path(temp_dir) / "feature.step"
            export_step(shape, output_path, unit=Unit.MM)
            self.assertTrue(output_path.exists())
            self.assertGreater(output_path.stat().st_size, 0)

    def test_rectangular_hole_pattern_uses_plate_insets(self):
        self.assertEqual(
            rectangular_hole_pattern(100, 60, 10, 8),
            [(-40.0, -22.0), (40.0, -22.0), (-40.0, 22.0), (40.0, 22.0)],
        )

    def test_circular_hole_pattern_uses_bolt_circle(self):
        self.assertEqual(
            circular_hole_pattern(20, 4),
            [(10.0, 0.0), (0.0, 10.0), (-10.0, 0.0), (-0.0, -10.0)],
        )

    def test_reusable_templates_export_as_step_solids(self):
        shapes = [
            make_mounting_plate(
                80,
                40,
                5,
                hole_diameter_mm=3.4,
                hole_inset_x_mm=10,
                hole_inset_y_mm=8,
            ),
            make_finger_link(
                45,
                12,
                6,
                hinge_hole_diameter_mm=3.2,
                mounting_hole_diameter_mm=2.4,
                rounded_end_radius_mm=6,
            ),
            make_hinge_pin(3, 8),
            make_hinge_lug(14, 12, 6, 3.2),
            make_servo_pocket_block(32, 24, 12, 22, 12, 7),
            make_screw_boss(
                8,
                6,
                3.4,
                counterbore_diameter_mm=6,
                counterbore_depth_mm=2,
            ),
            make_counterbored_mounting_plate(
                80,
                40,
                5,
                clearance_diameter_mm=3.4,
                counterbore_diameter_mm=6.2,
                counterbore_depth_mm=2,
            ),
            make_slotted_mounting_plate(
                90,
                45,
                4,
                slot_length_mm=18,
                slot_width_mm=4.5,
            ),
            make_bearing_seat_block(
                42,
                34,
                10,
                bearing_outer_diameter_mm=22,
                bearing_depth_mm=7,
                shaft_diameter_mm=8,
            ),
            make_l_bracket(
                60,
                35,
                4,
                40,
                4,
                base_hole_diameter_mm=3.4,
                wall_hole_diameter_mm=3.4,
                rib_count=2,
            ),
            make_servo_horn_plate(
                30,
                3,
                center_bore_diameter_mm=8,
                bolt_circle_diameter_mm=20,
                mounting_hole_diameter_mm=2.2,
            ),
            make_two_link_finger_assembly(
                proximal_length_mm=45,
                distal_length_mm=32,
                link_width_mm=12,
                link_thickness_mm=6,
                hinge_pin_diameter_mm=3,
                hinge_bore_clearance_mm=0.25,
                link_stack_gap_mm=0.4,
            ),
        ]
        for shape in shapes:
            with self.subTest(label=getattr(shape, "label", "")):
                self.assert_exports_step(shape)

    def test_invalid_feature_dimensions_fail_fast(self):
        with self.assertRaisesRegex(ValueError, "slot length"):
            make_slotted_mounting_plate(
                60,
                30,
                4,
                slot_length_mm=4,
                slot_width_mm=4,
            )
        with self.assertRaisesRegex(ValueError, "bearing outer diameter"):
            make_bearing_seat_block(
                20,
                20,
                8,
                bearing_outer_diameter_mm=22,
                bearing_depth_mm=4,
                shaft_diameter_mm=8,
            )
        with self.assertRaisesRegex(ValueError, "counterbore diameter"):
            make_counterbored_mounting_plate(
                80,
                40,
                5,
                clearance_diameter_mm=4,
                counterbore_diameter_mm=4,
                counterbore_depth_mm=1,
            )


if __name__ == "__main__":
    unittest.main()
