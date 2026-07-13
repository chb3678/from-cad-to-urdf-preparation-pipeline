from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path


TEST_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TEST_ROOT))

from functionality_check import validate_report  # noqa: E402


def load_example() -> dict:
    return json.loads(
        (TEST_ROOT / "examples" / "servo_finger_functionality_report.json").read_text(
            encoding="utf-8"
        )
    )


class FunctionalityCheckTests(unittest.TestCase):
    def test_example_report_passes(self):
        errors = validate_report(
            load_example(),
            report_path=TEST_ROOT / "examples" / "servo_finger_functionality_report.json",
        )
        self.assertEqual(errors, [])

    def test_motion_mechanism_requires_passed_motion_collision(self):
        report = load_example()
        report["validation"]["motion_collision"]["status"] = "not_run"
        errors = validate_report(report, report_path=TEST_ROOT / "example.json")
        self.assertTrue(
            any("motion_collision.status must be pass" in error for error in errors),
            errors,
        )

    def test_motion_mechanism_requires_mesh_collision_method(self):
        report = load_example()
        report["validation"]["motion_collision"]["method"]["representation"] = "brep"
        errors = validate_report(report, report_path=TEST_ROOT / "example.json")
        self.assertTrue(
            any("representation must include mesh" in error for error in errors),
            errors,
        )

    def test_duplicate_parameter_names_fail(self):
        report = load_example()
        duplicate = copy.deepcopy(report["parameters"][0])
        report["parameters"].append(duplicate)
        errors = validate_report(report, report_path=TEST_ROOT / "example.json")
        self.assertTrue(any("duplicates parameter" in error for error in errors), errors)

    def test_later_feature_dependency_fails(self):
        report = load_example()
        report["feature_sequence"][0]["depends_on"] = ["revolute_hinge"]
        errors = validate_report(report, report_path=TEST_ROOT / "example.json")
        self.assertTrue(any("unknown or later steps" in error for error in errors), errors)

    def test_assembly_components_must_not_be_merged(self):
        report = load_example()
        report["editable_handoff"]["non_merged_components"] = False
        errors = validate_report(report, report_path=TEST_ROOT / "example.json")
        self.assertTrue(any("non_merged_components" in error for error in errors), errors)


if __name__ == "__main__":
    unittest.main()
