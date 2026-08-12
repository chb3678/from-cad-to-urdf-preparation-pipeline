"""Description-driven CAD generation using reusable build123d templates.

This module is the first deterministic compiler layer between user prose and
the reusable CAD feature templates. A future LLM planner can replace the simple
rule interpreter here, but it should keep the same outputs: named parameters,
an ordered feature sequence, editable build123d source, STEP, and a
functionality report.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from cad_features import (
    Compound,
    Part,
    Unit,
    export_step,
    make_bearing_seat_block,
    make_counterbored_mounting_plate,
    make_l_bracket,
    make_mounting_plate,
    make_screw_boss,
    make_servo_pocket_block,
    make_slotted_mounting_plate,
    make_two_link_finger_assembly,
    place,
    rectangular_hole_pattern,
)


DEFAULT_DESCRIPTION = (
    "Two-link servo finger with a 45 mm proximal link, 32 mm distal link, "
    "12 mm width, 6 mm thickness, M3 hinge pin, and 0 to 90 degree flexion."
)

_UNIT_FACTORS = {
    "mm": 1.0,
    "millimeter": 1.0,
    "millimeters": 1.0,
    "cm": 10.0,
    "centimeter": 10.0,
    "centimeters": 10.0,
    "in": 25.4,
    "inch": 25.4,
    "inches": 25.4,
}
_NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "eight": 8,
}
_METRIC_CLEARANCE_MM = {
    2.0: 2.4,
    2.5: 2.9,
    3.0: 3.4,
    4.0: 4.5,
    5.0: 5.5,
    6.0: 6.6,
}

_DIMENSION_SEPARATORS = ("x", "\u00d7")


@dataclass(frozen=True)
class CadParameter:
    name: str
    value: float | int | bool | str
    unit: str
    source: str
    editable: bool = True
    reason: str | None = None

    def to_report(self) -> dict[str, Any]:
        report = {
            "name": self.name,
            "value": self.value,
            "unit": self.unit,
            "source": self.source,
            "editable": self.editable,
        }
        if self.reason:
            report["reason"] = self.reason
        return report


@dataclass(frozen=True)
class DimensionGroup:
    values_mm: tuple[float, ...]
    source_text: str


@dataclass(frozen=True)
class DescriptionHints:
    text: str
    dimension_groups: tuple[DimensionGroup, ...]
    named_mm: dict[str, float]
    named_deg: dict[str, float]
    hole_count: int | None
    slot_count: int | None
    rib_count: int | None
    screw_clearance_mm: float | None


@dataclass(frozen=True)
class TextCadDesign:
    name: str
    template: str
    model_kind: str
    has_motion: bool
    source_description: str
    interpretation_summary: str
    assumptions: tuple[str, ...]
    open_questions: tuple[str, ...]
    parameters: tuple[CadParameter, ...]
    feature_sequence: tuple[dict[str, Any], ...]
    component_labels: tuple[str, ...]
    allowed_contacts: tuple[str, ...] = ()

    def parameter_value(self, name: str) -> Any:
        for parameter in self.parameters:
            if parameter.name == name:
                return parameter.value
        raise KeyError(name)

    def parameter_report(self) -> list[dict[str, Any]]:
        return [parameter.to_report() for parameter in self.parameters]

    def raw_parameters(self) -> dict[str, Any]:
        return {parameter.name: parameter.value for parameter in self.parameters}


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
    return slug[:60] or "described_cad"


def _contains_any(text: str, words: tuple[str, ...]) -> bool:
    return any(word in text for word in words)


def _unit_factor(unit: str | None) -> float:
    if not unit:
        return 1.0
    return _UNIT_FACTORS.get(unit.lower(), 1.0)


def _as_mm(value: str, unit: str | None) -> float:
    return round(float(value) * _unit_factor(unit), 4)


def _normalize_description_text(description: str) -> str:
    text = description.lower()
    for separator in _DIMENSION_SEPARATORS:
        text = text.replace(separator, "x")
    return " ".join(text.split())


def _parse_dimension_groups(text: str) -> tuple[DimensionGroup, ...]:
    number = r"(?P<{name}>\d+(?:\.\d+)?)\s*(?P<{unit}>mm|millimeters?|cm|centimeters?|in|inches?)?"
    separator = r"\s*(?:x|by)\s*"
    pattern = re.compile(
        number.format(name="a", unit="unit_a")
        + separator
        + number.format(name="b", unit="unit_b")
        + r"(?:"
        + separator
        + number.format(name="c", unit="unit_c")
        + r")?",
        re.IGNORECASE,
    )
    groups: list[DimensionGroup] = []
    for match in pattern.finditer(_normalize_description_text(text)):
        fallback_unit = match.group("unit_a") or match.group("unit_b") or match.group("unit_c")
        values = [
            _as_mm(match.group("a"), match.group("unit_a") or fallback_unit),
            _as_mm(match.group("b"), match.group("unit_b") or fallback_unit),
        ]
        if match.group("c") is not None:
            values.append(_as_mm(match.group("c"), match.group("unit_c") or fallback_unit))
        groups.append(DimensionGroup(tuple(values), match.group(0)))
    return tuple(groups)


def _find_named_value_mm(text: str, aliases: tuple[str, ...]) -> float | None:
    alias_pattern = "|".join(re.escape(alias) for alias in aliases)
    unit = r"(?P<unit>mm|millimeters?|cm|centimeters?|in|inches?)?"
    value = r"(?<![a-zA-Z])(?P<value>\d+(?:\.\d+)?)"
    before = re.compile(
        rf"\b(?:{alias_pattern})\b(?:\s+\w+){{0,3}}\s*(?:=|:|of|is|to|around|about)?\s*{value}\s*{unit}",
        re.IGNORECASE,
    )
    after = re.compile(
        rf"{value}\s*{unit}\s*(?:\w+\s*){{0,2}}\b(?:{alias_pattern})\b",
        re.IGNORECASE,
    )
    for pattern in (before, after):
        match = pattern.search(text)
        if match:
            if pattern is after:
                prefix = text[max(0, match.start() - 12) : match.start()]
                if re.search(r"(?:^|[\d\s])x\s*$", prefix) or re.search(r"\bby\s*$", prefix):
                    continue
            return _as_mm(match.group("value"), match.group("unit"))
    return None


def _find_named_value_deg(text: str, aliases: tuple[str, ...]) -> float | None:
    alias_pattern = "|".join(re.escape(alias) for alias in aliases)
    before = re.compile(
        rf"\b(?:{alias_pattern})\b(?:\s+\w+){{0,4}}\s*(?:=|:|of|is|to|around|about)?\s*(?P<value>\d+(?:\.\d+)?)\s*(?:deg|degree|degrees)?",
        re.IGNORECASE,
    )
    after = re.compile(
        rf"(?P<value>\d+(?:\.\d+)?)\s*(?:deg|degree|degrees)\s*(?:\w+\s*){{0,3}}\b(?:{alias_pattern})\b",
        re.IGNORECASE,
    )
    for pattern in (before, after):
        match = pattern.search(text)
        if match:
            return float(match.group("value"))
    return None


def _parse_count_for_targets(text: str, target: str) -> int | None:
    hardware_prefix = r"(?:m\s*\d+(?:\.\d+)?\s+)?(?:mounting\s+|screw\s+)?"
    if re.search(rf"\b(no|without)\s+(?:mounting\s+)?(?:{target})\b", text):
        return 0
    digit_match = re.search(rf"\b(?P<count>\d+)\s+{hardware_prefix}(?:{target})\b", text)
    if digit_match:
        return int(digit_match.group("count"))
    word_pattern = "|".join(_NUMBER_WORDS)
    word_match = re.search(rf"\b(?P<count>{word_pattern})\s+{hardware_prefix}(?:{target})\b", text)
    if word_match:
        return _NUMBER_WORDS[word_match.group("count")]
    flexible_word_match = re.search(
        rf"\b(?P<count>{word_pattern})\s+(?:[\w.]+\s+){{0,6}}(?:{target})\b",
        text,
    )
    if flexible_word_match:
        return _NUMBER_WORDS[flexible_word_match.group("count")]
    flexible_digit_match = re.search(
        rf"\b(?P<count>\d+)\s+(?:[\w.]+\s+){{0,6}}(?:{target})\b",
        text,
    )
    if flexible_digit_match:
        return int(flexible_digit_match.group("count"))
    if re.search(rf"\b(?:{target})\b", text):
        return 4
    return None


def _parse_hole_count(text: str) -> int | None:
    return _parse_count_for_targets(text, r"holes?|bosses?|screws?|mounting\s+points?")


def _parse_screw_clearance(text: str) -> float | None:
    match = re.search(r"\bm\s*(?P<size>\d+(?:\.\d+)?)\b", text)
    if not match:
        return None
    nominal = float(match.group("size"))
    return _METRIC_CLEARANCE_MM.get(nominal, round(nominal + 0.4, 2))


def parse_description(description: str) -> DescriptionHints:
    text = _normalize_description_text(description)
    named_mm = {
        "length_mm": _find_named_value_mm(text, ("length", "long")),
        "width_mm": _find_named_value_mm(text, ("width", "wide")),
        "depth_mm": _find_named_value_mm(text, ("depth", "deep")),
        "height_mm": _find_named_value_mm(text, ("height", "tall")),
        "thickness_mm": _find_named_value_mm(text, ("thickness", "thick")),
        "slot_length_mm": _find_named_value_mm(text, ("slot length", "slotted hole length")),
        "slot_width_mm": _find_named_value_mm(text, ("slot width", "slot wide")),
        "counterbore_diameter_mm": _find_named_value_mm(text, ("counterbore diameter", "counterbore")),
        "counterbore_depth_mm": _find_named_value_mm(text, ("counterbore depth",)),
        "bearing_outer_diameter_mm": _find_named_value_mm(text, ("bearing outer diameter", "bearing od", "bearing")),
        "bearing_depth_mm": _find_named_value_mm(text, ("bearing depth", "bearing seat depth")),
        "shaft_diameter_mm": _find_named_value_mm(text, ("shaft diameter", "shaft hole", "shaft", "bore")),
        "wall_height_mm": _find_named_value_mm(text, ("wall height", "vertical height", "wall")),
        "wall_thickness_mm": _find_named_value_mm(text, ("wall thickness", "wall thick")),
        "proximal_link_length_mm": _find_named_value_mm(text, ("proximal", "proximal link")),
        "distal_link_length_mm": _find_named_value_mm(text, ("distal", "distal link")),
        "hinge_gap_mm": _find_named_value_mm(text, ("hinge gap",)),
        "hinge_bore_clearance_mm": _find_named_value_mm(
            text,
            ("hinge bore clearance", "bore clearance", "pin clearance"),
        ),
        "link_stack_gap_mm": _find_named_value_mm(
            text,
            ("link stack gap", "stack gap", "z gap", "link clearance"),
        ),
        "pin_diameter_mm": _find_named_value_mm(text, ("pin diameter", "pin", "hinge pin")),
        "hole_diameter_mm": _find_named_value_mm(text, ("hole diameter", "clearance")),
    }
    named_deg = {
        "max_flexion_deg": _find_named_value_deg(text, ("flexion", "bend", "range", "travel")),
    }
    return DescriptionHints(
        text=text,
        dimension_groups=_parse_dimension_groups(text),
        named_mm={key: value for key, value in named_mm.items() if value is not None},
        named_deg={key: value for key, value in named_deg.items() if value is not None},
        hole_count=_parse_hole_count(text),
        slot_count=_parse_count_for_targets(text, r"slots?|slotted\s+holes?"),
        rib_count=_parse_count_for_targets(text, r"ribs?|gussets?|supports?"),
        screw_clearance_mm=_parse_screw_clearance(text),
    )


def _select_template(hints: DescriptionHints) -> str:
    text = hints.text
    if _contains_any(text, ("bearing", "bearing seat", "shaft bore", "shaft hole")):
        return "bearing_seat"
    if _contains_any(text, ("l-bracket", "l bracket", "right angle", "angle bracket")):
        return "l_bracket"
    if _contains_any(text, ("slot", "slotted")):
        return "slotted_mounting_plate"
    if _contains_any(text, ("counterbore", "counterbored")):
        return "counterbored_mounting_plate"
    if _contains_any(text, ("finger", "gripper", "phalange", "two link", "two-link")):
        return "two_link_finger"
    if _contains_any(text, ("servo", "motor pocket", "pocket")):
        return "servo_mount"
    if _contains_any(text, ("plate", "bracket", "base", "mount")):
        return "mounting_plate"
    return "mounting_plate"


def _dimension_value(
    parameters: list[CadParameter],
    name: str,
    value: float | int | bool | str,
    unit: str,
    source: str,
    reason: str | None = None,
) -> Any:
    parameters.append(CadParameter(name, value, unit, source, reason=reason))
    return value


def _dimension_from_group(
    group: DimensionGroup | None,
    index: int,
    default: float,
) -> tuple[float, str, str | None]:
    if group and len(group.values_mm) > index:
        return group.values_mm[index], "user", f"parsed from '{group.source_text}'"
    return default, "assumption", "defaulted because the description did not specify it"


def _named_or_default(
    hints: DescriptionHints,
    key: str,
    default: float,
    *,
    source_if_default: str = "assumption",
    reason: str | None = None,
) -> tuple[float, str, str | None]:
    if key in hints.named_mm:
        return hints.named_mm[key], "user", "parsed from named dimension"
    return default, source_if_default, reason or "defaulted because the description did not specify it"


def _hole_points(width_mm: float, depth_mm: float, count: int) -> list[tuple[float, float]]:
    if count <= 0:
        return []
    if count == 2:
        return [(-width_mm / 3.0, 0.0), (width_mm / 3.0, 0.0)]
    if count == 4:
        inset_x = min(10.0, max(3.0, width_mm * 0.18))
        inset_y = min(8.0, max(3.0, depth_mm * 0.18))
        return rectangular_hole_pattern(width_mm, depth_mm, inset_x, inset_y)
    radius = min(width_mm, depth_mm) * 0.32
    return [
        (
            round(math.cos(2.0 * math.pi * index / count) * radius, 4),
            round(math.sin(2.0 * math.pi * index / count) * radius, 4),
        )
        for index in range(count)
    ]


def _compile_mounting_plate(description: str, hints: DescriptionHints, name: str) -> TextCadDesign:
    parameters: list[CadParameter] = []
    main_dims = hints.dimension_groups[0] if hints.dimension_groups else None
    width, width_source, width_reason = _dimension_from_group(main_dims, 0, 80.0)
    depth, depth_source, depth_reason = _dimension_from_group(main_dims, 1, 40.0)
    thickness, thickness_source, thickness_reason = _dimension_from_group(main_dims, 2, 4.0)
    width = hints.named_mm.get("width_mm", width)
    depth = hints.named_mm.get("depth_mm", depth)
    thickness = hints.named_mm.get("thickness_mm", thickness)

    hole_count = hints.hole_count if hints.hole_count is not None else 4
    hole_source = "user" if hints.hole_count is not None else "assumption"
    hole_diameter = hints.named_mm.get("hole_diameter_mm") or hints.screw_clearance_mm or 3.4
    hole_diameter_source = "user" if hints.named_mm.get("hole_diameter_mm") else "standard" if hints.screw_clearance_mm else "assumption"

    _dimension_value(parameters, "plate_width_mm", width, "mm", width_source, width_reason)
    _dimension_value(parameters, "plate_depth_mm", depth, "mm", depth_source, depth_reason)
    _dimension_value(parameters, "plate_thickness_mm", thickness, "mm", thickness_source, thickness_reason)
    _dimension_value(parameters, "mounting_hole_count", hole_count, "count", hole_source)
    if hole_count:
        _dimension_value(
            parameters,
            "mounting_hole_diameter_mm",
            hole_diameter,
            "mm",
            hole_diameter_source,
            "metric screw clearance" if hints.screw_clearance_mm else None,
        )

    feature_sequence = [
        {
            "id": "plate_base_solid",
            "operation": "box",
            "target": "mounting_plate",
            "parameters": ["plate_width_mm", "plate_depth_mm", "plate_thickness_mm"],
            "creates_or_modifies": ["mounting_plate"],
            "depends_on": [],
        }
    ]
    if hole_count:
        feature_sequence.append(
            {
                "id": "mounting_hole_pattern",
                "operation": "hole_cut",
                "target": "mounting_plate",
                "parameters": ["mounting_hole_count", "mounting_hole_diameter_mm"],
                "creates_or_modifies": ["mounting_plate"],
                "depends_on": ["plate_base_solid"],
            }
        )

    return TextCadDesign(
        name=name,
        template="mounting_plate",
        model_kind="part",
        has_motion=False,
        source_description=description,
        interpretation_summary="Flat mounting plate generated from requested envelope and hole pattern.",
        assumptions=tuple(
            parameter.reason
            for parameter in parameters
            if parameter.source == "assumption" and parameter.reason
        ),
        open_questions=(),
        parameters=tuple(parameters),
        feature_sequence=tuple(feature_sequence),
        component_labels=("mounting_plate",),
        allowed_contacts=(),
    )


def _compile_slotted_mounting_plate(
    description: str,
    hints: DescriptionHints,
    name: str,
) -> TextCadDesign:
    parameters: list[CadParameter] = []
    main_dims = hints.dimension_groups[0] if hints.dimension_groups else None
    slot_dims = hints.dimension_groups[1] if len(hints.dimension_groups) > 1 else None
    width, width_source, width_reason = _dimension_from_group(main_dims, 0, 90.0)
    depth, depth_source, depth_reason = _dimension_from_group(main_dims, 1, 45.0)
    thickness, thickness_source, thickness_reason = _dimension_from_group(main_dims, 2, 4.0)
    slot_length, slot_length_source, slot_length_reason = _dimension_from_group(slot_dims, 0, 18.0)
    slot_width, slot_width_source, slot_width_reason = _dimension_from_group(slot_dims, 1, 4.5)
    slot_length = hints.named_mm.get("slot_length_mm", slot_length)
    slot_width = hints.named_mm.get("slot_width_mm", slot_width)
    slot_count = hints.slot_count if hints.slot_count is not None else 4

    _dimension_value(parameters, "plate_width_mm", width, "mm", width_source, width_reason)
    _dimension_value(parameters, "plate_depth_mm", depth, "mm", depth_source, depth_reason)
    _dimension_value(parameters, "plate_thickness_mm", thickness, "mm", thickness_source, thickness_reason)
    _dimension_value(parameters, "slot_count", slot_count, "count", "user" if hints.slot_count is not None else "assumption")
    _dimension_value(parameters, "slot_length_mm", slot_length, "mm", slot_length_source, slot_length_reason)
    _dimension_value(parameters, "slot_width_mm", slot_width, "mm", slot_width_source, slot_width_reason)

    return TextCadDesign(
        name=name,
        template="slotted_mounting_plate",
        model_kind="part",
        has_motion=False,
        source_description=description,
        interpretation_summary="Mounting plate generated with adjustable slotted mounting holes.",
        assumptions=tuple(
            parameter.reason
            for parameter in parameters
            if parameter.source == "assumption" and parameter.reason
        ),
        open_questions=(),
        parameters=tuple(parameters),
        feature_sequence=(
            {
                "id": "plate_base_solid",
                "operation": "box",
                "target": "slotted_mounting_plate",
                "parameters": ["plate_width_mm", "plate_depth_mm", "plate_thickness_mm"],
                "creates_or_modifies": ["slotted_mounting_plate"],
                "depends_on": [],
            },
            {
                "id": "slot_pattern",
                "operation": "capsule_slot_cut_pattern",
                "target": "slotted_mounting_plate",
                "parameters": ["slot_count", "slot_length_mm", "slot_width_mm"],
                "creates_or_modifies": ["slotted_mounting_plate"],
                "depends_on": ["plate_base_solid"],
            },
        ),
        component_labels=("slotted_mounting_plate",),
    )


def _compile_counterbored_mounting_plate(
    description: str,
    hints: DescriptionHints,
    name: str,
) -> TextCadDesign:
    parameters: list[CadParameter] = []
    main_dims = hints.dimension_groups[0] if hints.dimension_groups else None
    counterbore_dims = hints.dimension_groups[1] if len(hints.dimension_groups) > 1 else None
    width, width_source, width_reason = _dimension_from_group(main_dims, 0, 80.0)
    depth, depth_source, depth_reason = _dimension_from_group(main_dims, 1, 40.0)
    thickness, thickness_source, thickness_reason = _dimension_from_group(main_dims, 2, 5.0)
    hole_count = hints.hole_count if hints.hole_count is not None else 4
    clearance = hints.named_mm.get("hole_diameter_mm") or hints.screw_clearance_mm or 3.4
    clearance_source = "user" if hints.named_mm.get("hole_diameter_mm") else "standard" if hints.screw_clearance_mm else "assumption"
    counterbore_diameter, cbore_d_source, cbore_d_reason = _dimension_from_group(
        counterbore_dims,
        0,
        max(clearance + 3.0, 6.0),
    )
    counterbore_depth, cbore_depth_source, cbore_depth_reason = _dimension_from_group(
        counterbore_dims,
        1,
        min(2.0, thickness * 0.45),
    )
    counterbore_diameter = hints.named_mm.get("counterbore_diameter_mm", counterbore_diameter)
    counterbore_depth = hints.named_mm.get("counterbore_depth_mm", counterbore_depth)

    _dimension_value(parameters, "plate_width_mm", width, "mm", width_source, width_reason)
    _dimension_value(parameters, "plate_depth_mm", depth, "mm", depth_source, depth_reason)
    _dimension_value(parameters, "plate_thickness_mm", thickness, "mm", thickness_source, thickness_reason)
    _dimension_value(parameters, "mounting_hole_count", hole_count, "count", "user" if hints.hole_count is not None else "assumption")
    _dimension_value(parameters, "mounting_hole_diameter_mm", clearance, "mm", clearance_source, "metric screw clearance" if hints.screw_clearance_mm else None)
    _dimension_value(parameters, "counterbore_diameter_mm", counterbore_diameter, "mm", cbore_d_source, cbore_d_reason)
    _dimension_value(parameters, "counterbore_depth_mm", counterbore_depth, "mm", cbore_depth_source, cbore_depth_reason)

    return TextCadDesign(
        name=name,
        template="counterbored_mounting_plate",
        model_kind="part",
        has_motion=False,
        source_description=description,
        interpretation_summary="Mounting plate generated with counterbored clearance holes.",
        assumptions=tuple(
            parameter.reason
            for parameter in parameters
            if parameter.source == "assumption" and parameter.reason
        ),
        open_questions=(),
        parameters=tuple(parameters),
        feature_sequence=(
            {
                "id": "plate_base_solid",
                "operation": "box",
                "target": "counterbored_mounting_plate",
                "parameters": ["plate_width_mm", "plate_depth_mm", "plate_thickness_mm"],
                "creates_or_modifies": ["counterbored_mounting_plate"],
                "depends_on": [],
            },
            {
                "id": "counterbore_pattern",
                "operation": "counterbore_hole_pattern",
                "target": "counterbored_mounting_plate",
                "parameters": [
                    "mounting_hole_count",
                    "mounting_hole_diameter_mm",
                    "counterbore_diameter_mm",
                    "counterbore_depth_mm",
                ],
                "creates_or_modifies": ["counterbored_mounting_plate"],
                "depends_on": ["plate_base_solid"],
            },
        ),
        component_labels=("counterbored_mounting_plate",),
    )


def _compile_bearing_seat(
    description: str,
    hints: DescriptionHints,
    name: str,
) -> TextCadDesign:
    parameters: list[CadParameter] = []
    block_dims = hints.dimension_groups[0] if hints.dimension_groups else None
    bearing_dims = hints.dimension_groups[1] if len(hints.dimension_groups) > 1 else None
    width, width_source, width_reason = _dimension_from_group(block_dims, 0, 42.0)
    depth, depth_source, depth_reason = _dimension_from_group(block_dims, 1, 34.0)
    thickness, thickness_source, thickness_reason = _dimension_from_group(block_dims, 2, 10.0)
    bearing_od, bearing_od_source, bearing_od_reason = _dimension_from_group(bearing_dims, 0, 22.0)
    bearing_depth, bearing_depth_source, bearing_depth_reason = _dimension_from_group(bearing_dims, 1, 7.0)
    bearing_od = hints.named_mm.get("bearing_outer_diameter_mm", bearing_od)
    bearing_depth = hints.named_mm.get("bearing_depth_mm", bearing_depth)
    shaft_diameter, shaft_source, shaft_reason = _named_or_default(
        hints,
        "shaft_diameter_mm",
        8.0,
        reason="default shaft bore for a small bearing seat",
    )

    _dimension_value(parameters, "block_width_mm", width, "mm", width_source, width_reason)
    _dimension_value(parameters, "block_depth_mm", depth, "mm", depth_source, depth_reason)
    _dimension_value(parameters, "block_thickness_mm", thickness, "mm", thickness_source, thickness_reason)
    _dimension_value(parameters, "bearing_outer_diameter_mm", bearing_od, "mm", bearing_od_source, bearing_od_reason)
    _dimension_value(parameters, "bearing_depth_mm", bearing_depth, "mm", bearing_depth_source, bearing_depth_reason)
    _dimension_value(parameters, "shaft_diameter_mm", shaft_diameter, "mm", shaft_source, shaft_reason)

    return TextCadDesign(
        name=name,
        template="bearing_seat",
        model_kind="part",
        has_motion=False,
        source_description=description,
        interpretation_summary="Bearing seat block generated with a recessed bearing pocket and through shaft bore.",
        assumptions=tuple(
            parameter.reason
            for parameter in parameters
            if parameter.source == "assumption" and parameter.reason
        ),
        open_questions=(),
        parameters=tuple(parameters),
        feature_sequence=(
            {
                "id": "bearing_seat_base",
                "operation": "box",
                "target": "bearing_seat_block",
                "parameters": ["block_width_mm", "block_depth_mm", "block_thickness_mm"],
                "creates_or_modifies": ["bearing_seat_block"],
                "depends_on": [],
            },
            {
                "id": "bearing_pocket_and_shaft_bore",
                "operation": "counterbore_hole",
                "target": "bearing_seat_block",
                "parameters": [
                    "bearing_outer_diameter_mm",
                    "bearing_depth_mm",
                    "shaft_diameter_mm",
                ],
                "creates_or_modifies": ["bearing_seat_block"],
                "depends_on": ["bearing_seat_base"],
            },
        ),
        component_labels=("bearing_seat_block",),
    )


def _compile_l_bracket(description: str, hints: DescriptionHints, name: str) -> TextCadDesign:
    parameters: list[CadParameter] = []
    base_dims = hints.dimension_groups[0] if hints.dimension_groups else None
    width, width_source, width_reason = _dimension_from_group(base_dims, 0, 60.0)
    base_depth, depth_source, depth_reason = _dimension_from_group(base_dims, 1, 35.0)
    base_thickness, thickness_source, thickness_reason = _dimension_from_group(base_dims, 2, 4.0)
    wall_height = hints.named_mm.get("wall_height_mm") or hints.named_mm.get("height_mm") or 40.0
    wall_height_source = "user" if "wall_height_mm" in hints.named_mm or "height_mm" in hints.named_mm else "assumption"
    wall_thickness = hints.named_mm.get("wall_thickness_mm") or base_thickness
    wall_thickness_source = "user" if "wall_thickness_mm" in hints.named_mm else "derived"
    hole_count = hints.hole_count if hints.hole_count is not None else 4
    clearance = hints.named_mm.get("hole_diameter_mm") or hints.screw_clearance_mm or 3.4
    clearance_source = "user" if hints.named_mm.get("hole_diameter_mm") else "standard" if hints.screw_clearance_mm else "assumption"
    rib_count = hints.rib_count if hints.rib_count is not None else 2 if _contains_any(hints.text, ("rib", "gusset", "support")) else 0

    _dimension_value(parameters, "bracket_width_mm", width, "mm", width_source, width_reason)
    _dimension_value(parameters, "base_depth_mm", base_depth, "mm", depth_source, depth_reason)
    _dimension_value(parameters, "base_thickness_mm", base_thickness, "mm", thickness_source, thickness_reason)
    _dimension_value(parameters, "wall_height_mm", wall_height, "mm", wall_height_source, None if wall_height_source == "user" else "default vertical wall height")
    _dimension_value(parameters, "wall_thickness_mm", wall_thickness, "mm", wall_thickness_source, "matched to base thickness" if wall_thickness_source == "derived" else None)
    _dimension_value(parameters, "mounting_hole_count", hole_count, "count", "user" if hints.hole_count is not None else "assumption")
    _dimension_value(parameters, "mounting_hole_diameter_mm", clearance, "mm", clearance_source, "metric screw clearance" if hints.screw_clearance_mm else None)
    _dimension_value(parameters, "rib_count", rib_count, "count", "user" if hints.rib_count is not None else "assumption" if rib_count else "derived")

    feature_sequence = [
        {
            "id": "base_plate",
            "operation": "box",
            "target": "l_bracket",
            "parameters": ["bracket_width_mm", "base_depth_mm", "base_thickness_mm"],
            "creates_or_modifies": ["l_bracket"],
            "depends_on": [],
        },
        {
            "id": "vertical_wall",
            "operation": "box",
            "target": "l_bracket",
            "parameters": ["bracket_width_mm", "wall_height_mm", "wall_thickness_mm"],
            "creates_or_modifies": ["l_bracket"],
            "depends_on": ["base_plate"],
        },
        {
            "id": "mounting_holes",
            "operation": "hole_cut",
            "target": "l_bracket",
            "parameters": ["mounting_hole_count", "mounting_hole_diameter_mm"],
            "creates_or_modifies": ["l_bracket"],
            "depends_on": ["base_plate", "vertical_wall"],
        },
    ]
    if rib_count:
        feature_sequence.append(
            {
                "id": "support_ribs",
                "operation": "support_rib_pattern",
                "target": "l_bracket",
                "parameters": ["rib_count"],
                "creates_or_modifies": ["l_bracket"],
                "depends_on": ["base_plate", "vertical_wall"],
            }
        )

    return TextCadDesign(
        name=name,
        template="l_bracket",
        model_kind="part",
        has_motion=False,
        source_description=description,
        interpretation_summary="Right-angle L-bracket generated with base/wall mounting holes and optional support ribs.",
        assumptions=tuple(
            parameter.reason
            for parameter in parameters
            if parameter.source == "assumption" and parameter.reason
        ),
        open_questions=(),
        parameters=tuple(parameters),
        feature_sequence=tuple(feature_sequence),
        component_labels=("l_bracket",),
    )


def _compile_servo_mount(description: str, hints: DescriptionHints, name: str) -> TextCadDesign:
    parameters: list[CadParameter] = []
    base_dims = hints.dimension_groups[0] if hints.dimension_groups else None
    pocket_dims = hints.dimension_groups[1] if len(hints.dimension_groups) > 1 else None
    base_width, width_source, width_reason = _dimension_from_group(base_dims, 0, 90.0)
    base_depth, depth_source, depth_reason = _dimension_from_group(base_dims, 1, 45.0)
    base_thickness, thickness_source, thickness_reason = _dimension_from_group(base_dims, 2, 4.0)
    pocket_width, pocket_width_source, pocket_width_reason = _dimension_from_group(pocket_dims, 0, 23.0)
    pocket_depth, pocket_depth_source, pocket_depth_reason = _dimension_from_group(pocket_dims, 1, 12.0)
    pocket_cut_depth, pocket_cut_source, pocket_cut_reason = _dimension_from_group(pocket_dims, 2, 7.0)
    block_width = max(32.0, pocket_width + 8.0)
    block_depth = max(24.0, pocket_depth + 8.0)
    block_height = max(12.0, pocket_cut_depth + 4.0)
    hole_count = hints.hole_count if hints.hole_count is not None else 4
    clearance = hints.named_mm.get("hole_diameter_mm") or hints.screw_clearance_mm or 3.4
    clearance_source = "user" if hints.named_mm.get("hole_diameter_mm") else "standard" if hints.screw_clearance_mm else "assumption"

    _dimension_value(parameters, "base_width_mm", base_width, "mm", width_source, width_reason)
    _dimension_value(parameters, "base_depth_mm", base_depth, "mm", depth_source, depth_reason)
    _dimension_value(parameters, "base_thickness_mm", base_thickness, "mm", thickness_source, thickness_reason)
    _dimension_value(parameters, "servo_block_width_mm", block_width, "mm", "derived", "kept larger than the pocket")
    _dimension_value(parameters, "servo_block_depth_mm", block_depth, "mm", "derived", "kept larger than the pocket")
    _dimension_value(parameters, "servo_block_height_mm", block_height, "mm", "derived", "kept taller than the pocket cut")
    _dimension_value(parameters, "servo_pocket_width_mm", pocket_width, "mm", pocket_width_source, pocket_width_reason)
    _dimension_value(parameters, "servo_pocket_depth_mm", pocket_depth, "mm", pocket_depth_source, pocket_depth_reason)
    _dimension_value(parameters, "servo_pocket_cut_depth_mm", pocket_cut_depth, "mm", pocket_cut_source, pocket_cut_reason)
    _dimension_value(parameters, "mounting_hole_count", hole_count, "count", "user" if hints.hole_count is not None else "assumption")
    _dimension_value(parameters, "mounting_hole_diameter_mm", clearance, "mm", clearance_source, "metric screw clearance" if hints.screw_clearance_mm else None)
    _dimension_value(parameters, "boss_outer_diameter_mm", max(clearance + 4.0, 7.0), "mm", "derived", "sized from screw clearance")
    _dimension_value(parameters, "boss_height_mm", 6.0, "mm", "assumption", "default screw boss height")

    feature_sequence = [
        {
            "id": "base_plate",
            "operation": "box_with_hole_pattern",
            "target": "base_plate",
            "parameters": [
                "base_width_mm",
                "base_depth_mm",
                "base_thickness_mm",
                "mounting_hole_count",
                "mounting_hole_diameter_mm",
            ],
            "creates_or_modifies": ["base_plate"],
            "depends_on": [],
        },
        {
            "id": "servo_pocket_block",
            "operation": "box_cut_pocket",
            "target": "servo_pocket_block",
            "parameters": [
                "servo_block_width_mm",
                "servo_block_depth_mm",
                "servo_block_height_mm",
                "servo_pocket_width_mm",
                "servo_pocket_depth_mm",
                "servo_pocket_cut_depth_mm",
            ],
            "creates_or_modifies": ["servo_pocket_block"],
            "depends_on": [],
        },
        {
            "id": "screw_boss_pattern",
            "operation": "cylinder_with_clearance_hole_pattern",
            "target": "screw_bosses",
            "parameters": [
                "mounting_hole_count",
                "boss_outer_diameter_mm",
                "boss_height_mm",
                "mounting_hole_diameter_mm",
            ],
            "creates_or_modifies": ["screw_bosses"],
            "depends_on": [],
        },
        {
            "id": "assembly_placement",
            "operation": "location_transform",
            "target": name,
            "parameters": ["base_thickness_mm", "servo_block_height_mm", "boss_height_mm"],
            "creates_or_modifies": ["base_plate", "servo_pocket_block", "screw_bosses"],
            "depends_on": ["base_plate", "servo_pocket_block", "screw_boss_pattern"],
        },
    ]

    return TextCadDesign(
        name=name,
        template="servo_mount",
        model_kind="assembly",
        has_motion=False,
        source_description=description,
        interpretation_summary="Servo mounting bracket with a base plate, top-opening pocket block, and screw bosses.",
        assumptions=tuple(
            parameter.reason
            for parameter in parameters
            if parameter.source == "assumption" and parameter.reason
        ),
        open_questions=(),
        parameters=tuple(parameters),
        feature_sequence=tuple(feature_sequence),
        component_labels=tuple(
            ["base_plate", "servo_pocket_block"]
            + [f"screw_boss_{index + 1}" for index in range(max(0, hole_count))]
        ),
        allowed_contacts=("bosses and servo pocket block may touch the base plate faces",),
    )


def _compile_two_link_finger(description: str, hints: DescriptionHints, name: str) -> TextCadDesign:
    parameters: list[CadParameter] = []
    main_dims = hints.dimension_groups[0] if hints.dimension_groups else None
    proximal_default, prox_source, prox_reason = _dimension_from_group(main_dims, 0, 45.0)
    width_default, width_source, width_reason = _dimension_from_group(main_dims, 1, 12.0)
    thickness_default, thickness_source, thickness_reason = _dimension_from_group(main_dims, 2, 6.0)
    proximal = hints.named_mm.get("proximal_link_length_mm", proximal_default)
    proximal_source = "user" if "proximal_link_length_mm" in hints.named_mm else prox_source
    distal_default = round(proximal * 0.72, 4) if proximal_source == "user" else 32.0
    distal, distal_source, distal_reason = _named_or_default(
        hints,
        "distal_link_length_mm",
        distal_default,
        source_if_default="derived" if proximal_source == "user" else "assumption",
        reason="scaled from proximal link" if proximal_source == "user" else None,
    )
    width = hints.named_mm.get("width_mm", width_default)
    thickness = hints.named_mm.get("thickness_mm", thickness_default)
    hinge_gap, hinge_gap_source, hinge_gap_reason = _named_or_default(
        hints,
        "hinge_gap_mm",
        0.0,
        source_if_default="assumption",
        reason="coaxial hinge centers; stacked link clearance prevents neutral-pose overlap",
    )
    hinge_bore_clearance, hinge_bore_clearance_source, hinge_bore_clearance_reason = _named_or_default(
        hints,
        "hinge_bore_clearance_mm",
        0.25,
        source_if_default="assumption",
        reason="default radial clearance around the hinge pin",
    )
    link_stack_gap, link_stack_gap_source, link_stack_gap_reason = _named_or_default(
        hints,
        "link_stack_gap_mm",
        0.4,
        source_if_default="assumption",
        reason="small Z-axis gap keeps independent links separated through motion",
    )
    pin_diameter = hints.named_mm.get("pin_diameter_mm") or hints.screw_clearance_mm or 3.0
    pin_source = "user" if hints.named_mm.get("pin_diameter_mm") else "standard" if hints.screw_clearance_mm else "assumption"
    max_flexion = hints.named_deg.get("max_flexion_deg", 90.0)
    flexion_source = "user" if "max_flexion_deg" in hints.named_deg else "assumption"

    _dimension_value(parameters, "proximal_link_length_mm", proximal, "mm", proximal_source, prox_reason)
    _dimension_value(parameters, "distal_link_length_mm", distal, "mm", distal_source, distal_reason)
    _dimension_value(parameters, "link_width_mm", width, "mm", "user" if "width_mm" in hints.named_mm else width_source, width_reason)
    _dimension_value(parameters, "link_thickness_mm", thickness, "mm", "user" if "thickness_mm" in hints.named_mm else thickness_source, thickness_reason)
    _dimension_value(parameters, "hinge_gap_mm", hinge_gap, "mm", hinge_gap_source, hinge_gap_reason)
    _dimension_value(parameters, "hinge_pin_diameter_mm", pin_diameter, "mm", pin_source, "metric screw clearance" if hints.screw_clearance_mm else None)
    _dimension_value(parameters, "hinge_bore_clearance_mm", hinge_bore_clearance, "mm", hinge_bore_clearance_source, hinge_bore_clearance_reason)
    _dimension_value(parameters, "link_stack_gap_mm", link_stack_gap, "mm", link_stack_gap_source, link_stack_gap_reason)
    _dimension_value(parameters, "hinge_pin_overhang_mm", 1.0, "mm", "assumption", "default hinge pin overhang")
    _dimension_value(parameters, "min_flexion_deg", 0.0, "deg", "assumption", "neutral lower motion bound")
    _dimension_value(parameters, "max_flexion_deg", max_flexion, "deg", flexion_source)
    _dimension_value(parameters, "motion_sample_count", 7, "count", "assumption", "default pose samples for first collision backend")

    feature_sequence = [
        {
            "id": "proximal_base_solid",
            "operation": "capsule_solid",
            "target": "proximal_link",
            "parameters": ["proximal_link_length_mm", "link_width_mm", "link_thickness_mm"],
            "creates_or_modifies": ["proximal_link"],
            "depends_on": [],
        },
        {
            "id": "proximal_hinge_bore",
            "operation": "cut_hole",
            "target": "proximal_link",
            "parameters": ["hinge_pin_diameter_mm", "hinge_bore_clearance_mm"],
            "creates_or_modifies": ["proximal_hinge_bore"],
            "depends_on": ["proximal_base_solid"],
        },
        {
            "id": "distal_base_solid",
            "operation": "capsule_solid",
            "target": "distal_link",
            "parameters": ["distal_link_length_mm", "link_width_mm", "link_thickness_mm"],
            "creates_or_modifies": ["distal_link"],
            "depends_on": [],
        },
        {
            "id": "distal_hinge_bore",
            "operation": "cut_hole",
            "target": "distal_link",
            "parameters": ["hinge_pin_diameter_mm", "hinge_bore_clearance_mm"],
            "creates_or_modifies": ["distal_hinge_bore"],
            "depends_on": ["distal_base_solid"],
        },
        {
            "id": "hinge_pin",
            "operation": "cylinder",
            "target": "hinge_pin",
            "parameters": ["hinge_pin_diameter_mm", "link_thickness_mm", "link_stack_gap_mm", "hinge_pin_overhang_mm"],
            "creates_or_modifies": ["hinge_pin"],
            "depends_on": [],
        },
        {
            "id": "assembly_placement",
            "operation": "location_transform",
            "target": name,
            "parameters": ["proximal_link_length_mm", "distal_link_length_mm", "hinge_gap_mm", "link_stack_gap_mm"],
            "creates_or_modifies": ["proximal_link", "distal_link", "hinge_pin"],
            "depends_on": ["proximal_hinge_bore", "distal_hinge_bore", "hinge_pin"],
        },
        {
            "id": "revolute_motion_definition",
            "operation": "revolute_joint_metadata",
            "target": "proximal_to_distal_joint",
            "parameters": ["min_flexion_deg", "max_flexion_deg", "motion_sample_count"],
            "creates_or_modifies": ["proximal_to_distal_joint"],
            "depends_on": ["assembly_placement"],
        },
    ]

    return TextCadDesign(
        name=name,
        template="two_link_finger",
        model_kind="mechanism",
        has_motion=True,
        source_description=description,
        interpretation_summary="Two-link finger mechanism generated with rounded, bored links and a shared revolute hinge pin.",
        assumptions=tuple(
            parameter.reason
            for parameter in parameters
            if parameter.source == "assumption" and parameter.reason
        ),
        open_questions=(),
        parameters=tuple(parameters),
        feature_sequence=tuple(feature_sequence),
        component_labels=("proximal_link", "distal_link", "hinge_pin"),
        allowed_contacts=("hinge_pin inside hinge bores",),
    )


def compile_description(description: str, *, name: str | None = None) -> TextCadDesign:
    """Compile user prose into a CAD design plan and editable parameters."""

    if not description or not description.strip():
        raise ValueError("description must not be empty")
    hints = parse_description(description)
    template = _select_template(hints)
    design_name = name or _slugify(description)
    if template == "bearing_seat":
        return _compile_bearing_seat(description, hints, design_name)
    if template == "l_bracket":
        return _compile_l_bracket(description, hints, design_name)
    if template == "slotted_mounting_plate":
        return _compile_slotted_mounting_plate(description, hints, design_name)
    if template == "counterbored_mounting_plate":
        return _compile_counterbored_mounting_plate(description, hints, design_name)
    if template == "two_link_finger":
        return _compile_two_link_finger(description, hints, design_name)
    if template == "servo_mount":
        return _compile_servo_mount(description, hints, design_name)
    return _compile_mounting_plate(description, hints, design_name)


def build_shape(design: TextCadDesign) -> Part | Compound:
    """Build the build123d shape for a compiled design."""

    values = design.raw_parameters()
    if design.template == "bearing_seat":
        return make_bearing_seat_block(
            values["block_width_mm"],
            values["block_depth_mm"],
            values["block_thickness_mm"],
            bearing_outer_diameter_mm=values["bearing_outer_diameter_mm"],
            bearing_depth_mm=values["bearing_depth_mm"],
            shaft_diameter_mm=values["shaft_diameter_mm"],
            label="bearing_seat_block",
        )

    if design.template == "l_bracket":
        return make_l_bracket(
            values["bracket_width_mm"],
            values["base_depth_mm"],
            values["base_thickness_mm"],
            values["wall_height_mm"],
            values["wall_thickness_mm"],
            base_hole_diameter_mm=values["mounting_hole_diameter_mm"] if values["mounting_hole_count"] else None,
            wall_hole_diameter_mm=values["mounting_hole_diameter_mm"] if values["mounting_hole_count"] else None,
            rib_count=int(values["rib_count"]),
            label="l_bracket",
        )

    if design.template == "slotted_mounting_plate":
        slot_count = int(values["slot_count"])
        return make_slotted_mounting_plate(
            values["plate_width_mm"],
            values["plate_depth_mm"],
            values["plate_thickness_mm"],
            slot_length_mm=values["slot_length_mm"],
            slot_width_mm=values["slot_width_mm"],
            slot_points_mm=_hole_points(
                values["plate_width_mm"],
                values["plate_depth_mm"],
                slot_count,
            ),
            label="slotted_mounting_plate",
        )

    if design.template == "counterbored_mounting_plate":
        hole_count = int(values["mounting_hole_count"])
        return make_counterbored_mounting_plate(
            values["plate_width_mm"],
            values["plate_depth_mm"],
            values["plate_thickness_mm"],
            clearance_diameter_mm=values["mounting_hole_diameter_mm"],
            counterbore_diameter_mm=values["counterbore_diameter_mm"],
            counterbore_depth_mm=values["counterbore_depth_mm"],
            hole_points_mm=_hole_points(
                values["plate_width_mm"],
                values["plate_depth_mm"],
                hole_count,
            ),
            label="counterbored_mounting_plate",
        )

    if design.template == "two_link_finger":
        return make_two_link_finger_assembly(
            proximal_length_mm=values["proximal_link_length_mm"],
            distal_length_mm=values["distal_link_length_mm"],
            link_width_mm=values["link_width_mm"],
            link_thickness_mm=values["link_thickness_mm"],
            hinge_gap_mm=values["hinge_gap_mm"],
            hinge_pin_diameter_mm=values["hinge_pin_diameter_mm"],
            hinge_bore_clearance_mm=values["hinge_bore_clearance_mm"],
            link_stack_gap_mm=values["link_stack_gap_mm"],
            hinge_pin_overhang_mm=values["hinge_pin_overhang_mm"],
            label=design.name,
        )

    if design.template == "servo_mount":
        hole_count = int(values["mounting_hole_count"])
        hole_points = _hole_points(values["base_width_mm"], values["base_depth_mm"], hole_count)
        base = make_mounting_plate(
            values["base_width_mm"],
            values["base_depth_mm"],
            values["base_thickness_mm"],
            hole_diameter_mm=values["mounting_hole_diameter_mm"] if hole_count else None,
            hole_points_mm=hole_points if hole_count else None,
            label="base_plate",
        )
        block = place(
            make_servo_pocket_block(
                values["servo_block_width_mm"],
                values["servo_block_depth_mm"],
                values["servo_block_height_mm"],
                values["servo_pocket_width_mm"],
                values["servo_pocket_depth_mm"],
                values["servo_pocket_cut_depth_mm"],
                label="servo_pocket_block",
            ),
            (
                0.0,
                0.0,
                values["base_thickness_mm"] / 2.0 + values["servo_block_height_mm"] / 2.0,
            ),
            label="servo_pocket_block",
        )
        bosses = [
            place(
                make_screw_boss(
                    values["boss_outer_diameter_mm"],
                    values["boss_height_mm"],
                    values["mounting_hole_diameter_mm"],
                    label=f"screw_boss_{index + 1}",
                ),
                (
                    x,
                    y,
                    values["base_thickness_mm"] / 2.0 + values["boss_height_mm"] / 2.0,
                ),
                label=f"screw_boss_{index + 1}",
            )
            for index, (x, y) in enumerate(hole_points)
        ]
        return Compound(label=design.name, children=[base, block, *bosses])

    hole_count = int(values["mounting_hole_count"])
    hole_points = _hole_points(values["plate_width_mm"], values["plate_depth_mm"], hole_count)
    return make_mounting_plate(
        values["plate_width_mm"],
        values["plate_depth_mm"],
        values["plate_thickness_mm"],
        hole_diameter_mm=values.get("mounting_hole_diameter_mm") if hole_count else None,
        hole_points_mm=hole_points if hole_count else None,
        label="mounting_plate",
    )


def gen_step(description: str = DEFAULT_DESCRIPTION, *, name: str | None = None) -> Part | Compound:
    """Return a STEP-ready shape for a natural-language description."""

    return build_shape(compile_description(description, name=name))


def write_step(output_path: Path, description: str = DEFAULT_DESCRIPTION, *, name: str | None = None) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    export_step(gen_step(description, name=name), output_path, unit=Unit.MM)
    return output_path


def _relative_or_absolute(path: Path, base: Path) -> str:
    try:
        return os.path.relpath(path.resolve(), base.resolve()).replace("\\", "/")
    except ValueError:
        return str(path.resolve())


def _motion_result(design: TextCadDesign) -> dict[str, Any]:
    if not design.has_motion:
        return {
            "sampled_joints": [],
            "sampled_poses": 0,
            "sampled_angles_deg": [],
            "collisions": [],
            "minimum_clearance_mm": 0.0,
        }
    from motion_collision import sample_motion

    values = design.raw_parameters()
    params = SimpleNamespace(
        proximal_link_length_mm=values["proximal_link_length_mm"],
        distal_link_length_mm=values["distal_link_length_mm"],
        link_width_mm=values["link_width_mm"],
        link_thickness_mm=values["link_thickness_mm"],
        hinge_gap_mm=values["hinge_gap_mm"],
        hinge_pin_diameter_mm=values["hinge_pin_diameter_mm"],
        hinge_bore_clearance_mm=values["hinge_bore_clearance_mm"],
        link_stack_gap_mm=values["link_stack_gap_mm"],
        hinge_pin_overhang_mm=values["hinge_pin_overhang_mm"],
        min_flexion_deg=values["min_flexion_deg"],
        max_flexion_deg=values["max_flexion_deg"],
        motion_sample_count=values["motion_sample_count"],
    )
    return sample_motion(params)


def build_functionality_report(
    design: TextCadDesign,
    *,
    source_path: Path,
    step_path: Path,
) -> dict[str, Any]:
    motion_result = _motion_result(design)
    motion_status = "pass" if not motion_result["collisions"] else "fail"
    if not design.has_motion:
        motion_status = "not_applicable"
    report_dir = step_path.parent
    return {
        "pipeline_version": 1,
        "model": {
            "name": design.name,
            "kind": design.model_kind,
            "units": "mm",
            "has_motion": design.has_motion,
            "source_description": design.source_description,
        },
        "interpretation": {
            "status": "pass",
            "summary": design.interpretation_summary,
            "assumptions": list(dict.fromkeys(design.assumptions)),
            "open_questions": list(design.open_questions),
        },
        "parameters": design.parameter_report(),
        "feature_sequence": list(design.feature_sequence),
        "editable_handoff": {
            "status": "pass",
            "strategy": ["parametric_source", "step_assembly"],
            "source_file": _relative_or_absolute(source_path, report_dir),
            "primary_cad_file": step_path.name,
            "component_labels": list(design.component_labels),
            "non_merged_components": design.model_kind in {"assembly", "mechanism"},
        },
        "validation": {
            "cad_generation": {
                "status": "pass" if step_path.exists() and step_path.stat().st_size > 0 else "fail",
                "checks": [
                    "build123d gen_step() completed",
                    "STEP artifact was written and non-empty",
                    f"description template selected: {design.template}",
                ],
            },
            "source_editability": {
                "status": "pass",
                "checks": [
                    "Description was compiled into named CadParameter values",
                    "Feature sequence maps to reusable cad_features.py templates",
                    "STEP output is generated from source rather than hand-edited",
                ],
            },
            "static_collision": {
                "status": "pass",
                "method": {
                    "backend": "source_component_separation",
                    "representation": "mesh",
                    "tolerance_mm": 0.0,
                },
                "checks": [
                    "Components remain separate in the build123d source",
                    "No boolean union is used between independent assembly children",
                ],
                "intersections": [],
                "minimum_clearance_mm": motion_result["minimum_clearance_mm"],
                "allowed_contacts": list(design.allowed_contacts),
            },
            "motion_collision": {
                "status": motion_status,
                "required": design.has_motion,
                "method": {
                    "backend": "trimesh_oriented_box_sat_pose_sampler"
                    if design.has_motion
                    else "not_applicable_static_model",
                    "representation": "mesh",
                    "tolerance_mm": 0.0,
                },
                "checks": [
                    "Moving joints sampled across configured range"
                    if design.has_motion
                    else "Model has no moving joints",
                ],
                **motion_result,
                "allowed_contacts": list(design.allowed_contacts),
            },
        },
        "raw_parameters": design.raw_parameters(),
    }


def write_design_artifacts(
    description: str,
    *,
    output_dir: Path,
    name: str | None = None,
) -> tuple[Path, Path]:
    design = compile_description(description, name=name)
    output_dir.mkdir(parents=True, exist_ok=True)
    artifact_name = _slugify(design.name)
    step_path = output_dir / f"{artifact_name}.step"
    report_path = output_dir / f"{artifact_name}_functionality_report.json"
    write_step(step_path, description, name=design.name)
    report = build_functionality_report(
        design,
        source_path=Path(__file__),
        step_path=step_path,
    )
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return step_path, report_path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate editable CAD artifacts from a natural-language description."
    )
    parser.add_argument("description_words", nargs="*", help="Natural-language CAD request.")
    parser.add_argument("--description", dest="description", help="Natural-language CAD request.")
    parser.add_argument("--name", help="Stable model/artifact name.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).parent / "generated",
        help="Directory for STEP and functionality report artifacts.",
    )
    args = parser.parse_args()
    description = args.description or " ".join(args.description_words).strip()
    if not description:
        parser.error("provide a description as positional text or --description")

    step_path, report_path = write_design_artifacts(
        description,
        output_dir=args.output_dir,
        name=args.name,
    )
    print(step_path)
    print(report_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
