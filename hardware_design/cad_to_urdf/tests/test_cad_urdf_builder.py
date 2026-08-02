from __future__ import annotations

import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


TEST_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = TEST_ROOT.parents[1]
sys.path.insert(0, str(TEST_ROOT))

from cad_urdf_builder import (  # noqa: E402
    ROOT_LINK,
    STEP_SOURCE_PATH,
    build_conversion_report,
    build_urdf_xml,
    pathon_dex_hand_spec,
    sanitize_urdf_name,
)
from gen_pathon_dex_hand_urdf import gen_urdf  # noqa: E402


class CadUrdfBuilderTests(unittest.TestCase):
    def test_sanitize_urdf_name_removes_instance_suffix_and_invalid_chars(self):
        self.assertEqual(sanitize_urdf_name("mp_th:1"), "mp_th")
        self.assertEqual(sanitize_urdf_name("left finger:1"), "left_finger")
        self.assertEqual(sanitize_urdf_name("3rd link:1"), "link_3rd_link")

    def test_pathon_step_inventory_builds_expected_fixed_tree_spec(self):
        spec = pathon_dex_hand_spec(STEP_SOURCE_PATH)

        self.assertEqual(spec.root_link, ROOT_LINK)
        self.assertEqual(spec.step_length_unit, "millimeter")
        self.assertEqual(len(spec.links), 8)
        self.assertEqual(len(spec.joints), 7)
        self.assertEqual(spec.links[0].name, ROOT_LINK)
        self.assertEqual(
            [link.name for link in spec.links],
            ["base_link", "mc_th", "mp_th", "pp_th", "mp_1", "pp_1", "mp_2", "pp_2"],
        )
        self.assertTrue(all(joint.joint_type == "fixed" for joint in spec.joints))
        self.assertTrue(all(joint.parent == ROOT_LINK for joint in spec.joints))

    def test_build_urdf_xml_is_connected_tree_without_geometry_claims(self):
        spec = pathon_dex_hand_spec(STEP_SOURCE_PATH)
        robot = build_urdf_xml(spec)

        self.assertEqual(robot.tag, "robot")
        self.assertEqual(robot.attrib["name"], "pathon_dex_hand")
        self.assertEqual(len(robot.findall("link")), 8)
        self.assertEqual(len(robot.findall("joint")), 7)
        self.assertEqual(robot.findall("visual"), [])
        self.assertEqual(robot.findall("collision"), [])
        self.assertEqual(robot.findall("inertial"), [])

    def test_conversion_report_records_unresolved_spatial_gates(self):
        spec = pathon_dex_hand_spec(STEP_SOURCE_PATH)
        report = build_conversion_report(spec, urdf_path=TEST_ROOT / "pathon_dex_hand.urdf")

        self.assertEqual(report["conversion_state"]["status"], "structural_placeholder")
        self.assertIn(
            "joint origins, axes, limits, and positive-motion signs",
            report["conversion_state"]["unresolved_gates"],
        )
        self.assertEqual(report["cad_source"]["step_length_unit"], "millimeter")

    def test_generator_returns_same_urdf_tree(self):
        robot = gen_urdf()
        xml_text = ET.tostring(robot, encoding="unicode")

        self.assertIn('name="pathon_dex_hand"', xml_text)
        self.assertIn('name="base_link_to_mp_th_fixed"', xml_text)
        self.assertIn("STEP length unit detected: millimeter", xml_text)


if __name__ == "__main__":
    unittest.main()
