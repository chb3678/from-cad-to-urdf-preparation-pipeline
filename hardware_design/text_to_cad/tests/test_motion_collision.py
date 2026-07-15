from __future__ import annotations

import importlib.util
import sys
import unittest
from dataclasses import replace
from pathlib import Path


TEST_ROOT = Path(__file__).resolve().parents[1]
GENERATED_SOURCE = TEST_ROOT / "generated" / "example_servo_finger.py"
sys.path.insert(0, str(TEST_ROOT))

from functionality_check import validate_report  # noqa: E402
from motion_collision import build_functionality_report, sample_motion  # noqa: E402


def load_generator():
    spec = importlib.util.spec_from_file_location("example_servo_finger_test", GENERATED_SOURCE)
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load example_servo_finger.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class MotionCollisionTests(unittest.TestCase):
    def test_default_servo_finger_motion_has_no_link_collision(self):
        generator = load_generator()
        result = sample_motion(generator.PARAMETERS)
        self.assertEqual(result["collisions"], [])
        self.assertGreaterEqual(result["minimum_clearance_mm"], 0)

    def test_missing_stack_clearance_reports_collision(self):
        generator = load_generator()
        params = replace(generator.PARAMETERS, link_stack_gap_mm=0.0)
        result = sample_motion(params)
        self.assertNotEqual(result["collisions"], [])

    def test_generated_report_satisfies_functionality_contract(self):
        generator = load_generator()
        result = sample_motion(generator.PARAMETERS)
        report = build_functionality_report(
            source_path=GENERATED_SOURCE,
            step_path=TEST_ROOT / "generated" / "example_servo_finger.step",
            generator_module=generator,
            motion_result=result,
        )
        errors = validate_report(report, report_path=TEST_ROOT / "generated" / "report.json")
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
