from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path


TEST_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TEST_ROOT))

from cad_features import (  # noqa: E402
    Unit,
    export_step,
    make_finger_link,
    make_hinge_lug,
    make_hinge_pin,
    make_mounting_plate,
    make_screw_boss,
    make_servo_pocket_block,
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


if __name__ == "__main__":
    unittest.main()
