"""Reusable build123d feature templates for text-to-CAD generation.

These functions are small, parameterized building blocks. The natural-language
layer can combine them into different feature sequences instead of treating the
servo finger example as a fixed shape.
"""

from __future__ import annotations

import inspect
import math
import platform
from collections.abc import Sequence


def patch_build123d_font_scan() -> None:
    """Avoid a Windows system-font scan crash in build123d 0.11.1.

    build123d imports its text module at package import time. On this machine,
    one system font can raise a fontTools exception. The CAD templates do not
    need text, so skip only that Windows font-folder scan while text.py imports.
    """

    original_system = platform.system

    def guarded_system() -> str:
        for frame in inspect.stack():
            if str(frame.filename).replace("\\", "/").endswith("build123d/text.py"):
                return "Linux"
        return original_system()

    platform.system = guarded_system


patch_build123d_font_scan()

from build123d import (  # noqa: E402
    Align,
    Box,
    BuildPart,
    Compound,
    CounterBoreHole,
    Cylinder,
    Hole,
    Location,
    Locations,
    Mode,
    Part,
    Unit,
    export_step,
)


Point2D = tuple[float, float]
Point3D = tuple[float, float, float]


def _positive(name: str, value: float) -> float:
    value = float(value)
    if value <= 0:
        raise ValueError(f"{name} must be positive")
    return value


def _points(points_mm: Sequence[Point2D]) -> list[Point2D]:
    return [(float(x), float(y)) for x, y in points_mm]


def _non_negative(name: str, value: float) -> float:
    value = float(value)
    if value < 0:
        raise ValueError(f"{name} must be non-negative")
    return value


def _hinge_end_offset(length_mm: float, width_mm: float) -> float:
    return length_mm / 2.0 - width_mm / 2.0


def rectangular_hole_pattern(
    width_mm: float,
    depth_mm: float,
    inset_x_mm: float,
    inset_y_mm: float,
) -> list[Point2D]:
    """Return four symmetric hole centers for a rectangular plate."""

    width_mm = _positive("width_mm", width_mm)
    depth_mm = _positive("depth_mm", depth_mm)
    inset_x_mm = _positive("inset_x_mm", inset_x_mm)
    inset_y_mm = _positive("inset_y_mm", inset_y_mm)
    x = width_mm / 2.0 - inset_x_mm
    y = depth_mm / 2.0 - inset_y_mm
    if x <= 0 or y <= 0:
        raise ValueError("hole insets must leave positive spacing from the center")
    return [(-x, -y), (x, -y), (-x, y), (x, y)]


def circular_hole_pattern(
    bolt_circle_diameter_mm: float,
    hole_count: int,
    *,
    start_angle_deg: float = 0.0,
    center_mm: Point2D = (0.0, 0.0),
) -> list[Point2D]:
    """Return hole centers around a bolt circle."""

    bolt_circle_diameter_mm = _positive(
        "bolt_circle_diameter_mm", bolt_circle_diameter_mm
    )
    if hole_count < 2:
        raise ValueError("hole_count must be at least 2")
    center_x, center_y = center_mm
    radius = bolt_circle_diameter_mm / 2.0
    start_angle_rad = math.radians(float(start_angle_deg))
    return [
        (
            round(float(center_x) + math.cos(start_angle_rad + 2.0 * math.pi * index / hole_count) * radius, 6),
            round(float(center_y) + math.sin(start_angle_rad + 2.0 * math.pi * index / hole_count) * radius, 6),
        )
        for index in range(hole_count)
    ]


def make_mounting_plate(
    width_mm: float,
    depth_mm: float,
    thickness_mm: float,
    *,
    hole_diameter_mm: float | None = None,
    hole_points_mm: Sequence[Point2D] | None = None,
    hole_inset_x_mm: float = 8.0,
    hole_inset_y_mm: float = 8.0,
    label: str = "mounting_plate",
) -> Part:
    """Create a rectangular mounting plate with optional through holes."""

    width_mm = _positive("width_mm", width_mm)
    depth_mm = _positive("depth_mm", depth_mm)
    thickness_mm = _positive("thickness_mm", thickness_mm)
    with BuildPart() as plate:
        Box(width_mm, depth_mm, thickness_mm)
        if hole_diameter_mm is not None:
            hole_diameter_mm = _positive("hole_diameter_mm", hole_diameter_mm)
            points = (
                _points(hole_points_mm)
                if hole_points_mm is not None
                else rectangular_hole_pattern(
                    width_mm,
                    depth_mm,
                    hole_inset_x_mm,
                    hole_inset_y_mm,
                )
            )
            with Locations(*points):
                Hole(radius=hole_diameter_mm / 2.0, depth=thickness_mm + 1.0)
    plate.part.label = label
    return plate.part


def make_counterbored_mounting_plate(
    width_mm: float,
    depth_mm: float,
    thickness_mm: float,
    *,
    clearance_diameter_mm: float,
    counterbore_diameter_mm: float,
    counterbore_depth_mm: float,
    hole_points_mm: Sequence[Point2D] | None = None,
    hole_inset_x_mm: float = 8.0,
    hole_inset_y_mm: float = 8.0,
    label: str = "counterbored_mounting_plate",
) -> Part:
    """Create a rectangular plate with counterbored mounting holes."""

    width_mm = _positive("width_mm", width_mm)
    depth_mm = _positive("depth_mm", depth_mm)
    thickness_mm = _positive("thickness_mm", thickness_mm)
    clearance_diameter_mm = _positive("clearance_diameter_mm", clearance_diameter_mm)
    counterbore_diameter_mm = _positive("counterbore_diameter_mm", counterbore_diameter_mm)
    counterbore_depth_mm = _positive("counterbore_depth_mm", counterbore_depth_mm)
    if counterbore_diameter_mm <= clearance_diameter_mm:
        raise ValueError("counterbore diameter must be larger than clearance diameter")
    if counterbore_depth_mm >= thickness_mm:
        raise ValueError("counterbore depth must be less than plate thickness")

    points = (
        _points(hole_points_mm)
        if hole_points_mm is not None
        else rectangular_hole_pattern(
            width_mm,
            depth_mm,
            hole_inset_x_mm,
            hole_inset_y_mm,
        )
    )
    with BuildPart() as plate:
        Box(width_mm, depth_mm, thickness_mm)
        with Locations(*points):
            CounterBoreHole(
                radius=clearance_diameter_mm / 2.0,
                counter_bore_radius=counterbore_diameter_mm / 2.0,
                counter_bore_depth=counterbore_depth_mm,
                depth=thickness_mm + 1.0,
            )
    plate.part.label = label
    return plate.part


def make_slotted_mounting_plate(
    width_mm: float,
    depth_mm: float,
    thickness_mm: float,
    *,
    slot_length_mm: float,
    slot_width_mm: float,
    slot_points_mm: Sequence[Point2D] | None = None,
    slot_axis: str = "x",
    label: str = "slotted_mounting_plate",
) -> Part:
    """Create a rectangular plate with through slotted holes."""

    width_mm = _positive("width_mm", width_mm)
    depth_mm = _positive("depth_mm", depth_mm)
    thickness_mm = _positive("thickness_mm", thickness_mm)
    slot_length_mm = _positive("slot_length_mm", slot_length_mm)
    slot_width_mm = _positive("slot_width_mm", slot_width_mm)
    if slot_length_mm <= slot_width_mm:
        raise ValueError("slot length must be larger than slot width")
    slot_axis = slot_axis.lower()
    if slot_axis not in {"x", "y"}:
        raise ValueError("slot_axis must be 'x' or 'y'")

    points = (
        _points(slot_points_mm)
        if slot_points_mm is not None
        else rectangular_hole_pattern(width_mm, depth_mm, width_mm * 0.28, depth_mm * 0.28)
    )
    straight_length = slot_length_mm - slot_width_mm
    with BuildPart() as plate:
        Box(width_mm, depth_mm, thickness_mm)
        for x, y in points:
            if slot_axis == "x":
                with Locations((x, y)):
                    Box(straight_length, slot_width_mm, thickness_mm + 1.0, mode=Mode.SUBTRACT)
                cap_points = [(x - straight_length / 2.0, y), (x + straight_length / 2.0, y)]
            else:
                with Locations((x, y)):
                    Box(slot_width_mm, straight_length, thickness_mm + 1.0, mode=Mode.SUBTRACT)
                cap_points = [(x, y - straight_length / 2.0), (x, y + straight_length / 2.0)]
            with Locations(*cap_points):
                Hole(radius=slot_width_mm / 2.0, depth=thickness_mm + 1.0)
    plate.part.label = label
    return plate.part


def make_finger_link(
    length_mm: float,
    width_mm: float,
    thickness_mm: float,
    *,
    hinge_hole_diameter_mm: float | None = None,
    hinge_hole_x_offsets_mm: Sequence[float] | None = None,
    mounting_hole_diameter_mm: float | None = None,
    mounting_hole_points_mm: Sequence[Point2D] | None = None,
    rounded_end_radius_mm: float | None = None,
    label: str = "finger_link",
) -> Part:
    """Create a finger link with optional rounded ends, hinge holes, and mounts."""

    length_mm = _positive("length_mm", length_mm)
    width_mm = _positive("width_mm", width_mm)
    thickness_mm = _positive("thickness_mm", thickness_mm)
    with BuildPart() as link:
        if rounded_end_radius_mm is None:
            Box(length_mm, width_mm, thickness_mm)
            default_hinge_offset = _hinge_end_offset(length_mm, width_mm)
        else:
            rounded_end_radius_mm = _positive(
                "rounded_end_radius_mm", rounded_end_radius_mm
            )
            if rounded_end_radius_mm > width_mm / 2.0:
                raise ValueError("rounded end radius must not exceed half link width")
            if length_mm <= 2.0 * rounded_end_radius_mm:
                raise ValueError("rounded link length must exceed two end radii")
            Box(length_mm - 2.0 * rounded_end_radius_mm, width_mm, thickness_mm)
            end_offsets = [
                -(length_mm / 2.0 - rounded_end_radius_mm),
                length_mm / 2.0 - rounded_end_radius_mm,
            ]
            with Locations(*[(offset, 0.0) for offset in end_offsets]):
                Cylinder(radius=rounded_end_radius_mm, height=thickness_mm)
            default_hinge_offset = length_mm / 2.0 - rounded_end_radius_mm

        if hinge_hole_diameter_mm is not None:
            hinge_hole_diameter_mm = _positive(
                "hinge_hole_diameter_mm", hinge_hole_diameter_mm
            )
            offsets = (
                [float(offset) for offset in hinge_hole_x_offsets_mm]
                if hinge_hole_x_offsets_mm is not None
                else [-default_hinge_offset, default_hinge_offset]
            )
            with Locations(*[(offset, 0.0) for offset in offsets]):
                Hole(radius=hinge_hole_diameter_mm / 2.0, depth=thickness_mm + 1.0)
        if mounting_hole_diameter_mm is not None:
            mounting_hole_diameter_mm = _positive(
                "mounting_hole_diameter_mm", mounting_hole_diameter_mm
            )
            points = (
                _points(mounting_hole_points_mm)
                if mounting_hole_points_mm is not None
                else [(0.0, -width_mm / 4.0), (0.0, width_mm / 4.0)]
            )
            with Locations(*points):
                Hole(radius=mounting_hole_diameter_mm / 2.0, depth=thickness_mm + 1.0)
    link.part.label = label
    return link.part


def make_hinge_pin(
    diameter_mm: float,
    length_mm: float,
    *,
    label: str = "hinge_pin",
) -> Part:
    """Create a cylindrical hinge pin on the Z axis."""

    pin = Cylinder(
        radius=_positive("diameter_mm", diameter_mm) / 2.0,
        height=_positive("length_mm", length_mm),
        align=(Align.CENTER, Align.CENTER, Align.CENTER),
    )
    pin.label = label
    return pin


def make_hinge_lug(
    width_mm: float,
    depth_mm: float,
    thickness_mm: float,
    pin_diameter_mm: float,
    *,
    label: str = "hinge_lug",
) -> Part:
    """Create a block-style hinge lug with a through pin bore."""

    with BuildPart() as lug:
        Box(
            _positive("width_mm", width_mm),
            _positive("depth_mm", depth_mm),
            _positive("thickness_mm", thickness_mm),
        )
        Hole(
            radius=_positive("pin_diameter_mm", pin_diameter_mm) / 2.0,
            depth=thickness_mm + 1.0,
        )
    lug.part.label = label
    return lug.part


def make_bearing_seat_block(
    width_mm: float,
    depth_mm: float,
    thickness_mm: float,
    *,
    bearing_outer_diameter_mm: float,
    bearing_depth_mm: float,
    shaft_diameter_mm: float,
    label: str = "bearing_seat_block",
) -> Part:
    """Create a block with a top counterbored bearing seat and shaft bore."""

    width_mm = _positive("width_mm", width_mm)
    depth_mm = _positive("depth_mm", depth_mm)
    thickness_mm = _positive("thickness_mm", thickness_mm)
    bearing_outer_diameter_mm = _positive(
        "bearing_outer_diameter_mm", bearing_outer_diameter_mm
    )
    bearing_depth_mm = _positive("bearing_depth_mm", bearing_depth_mm)
    shaft_diameter_mm = _positive("shaft_diameter_mm", shaft_diameter_mm)
    if bearing_outer_diameter_mm >= min(width_mm, depth_mm):
        raise ValueError("bearing outer diameter must fit inside the block envelope")
    if shaft_diameter_mm >= bearing_outer_diameter_mm:
        raise ValueError("shaft diameter must be smaller than bearing outer diameter")
    if bearing_depth_mm >= thickness_mm:
        raise ValueError("bearing depth must be less than block thickness")

    with BuildPart() as block:
        Box(width_mm, depth_mm, thickness_mm)
        CounterBoreHole(
            radius=shaft_diameter_mm / 2.0,
            counter_bore_radius=bearing_outer_diameter_mm / 2.0,
            counter_bore_depth=bearing_depth_mm,
            depth=thickness_mm + 1.0,
        )
    block.part.label = label
    return block.part


def make_l_bracket(
    width_mm: float,
    base_depth_mm: float,
    base_thickness_mm: float,
    wall_height_mm: float,
    wall_thickness_mm: float,
    *,
    base_hole_diameter_mm: float | None = None,
    wall_hole_diameter_mm: float | None = None,
    rib_count: int = 0,
    rib_thickness_mm: float = 4.0,
    label: str = "l_bracket",
) -> Part:
    """Create an L-bracket with optional mounting holes and support ribs."""

    width_mm = _positive("width_mm", width_mm)
    base_depth_mm = _positive("base_depth_mm", base_depth_mm)
    base_thickness_mm = _positive("base_thickness_mm", base_thickness_mm)
    wall_height_mm = _positive("wall_height_mm", wall_height_mm)
    wall_thickness_mm = _positive("wall_thickness_mm", wall_thickness_mm)
    if wall_thickness_mm >= base_depth_mm:
        raise ValueError("wall thickness must be smaller than base depth")
    if rib_count < 0:
        raise ValueError("rib_count must not be negative")

    wall_y = -base_depth_mm / 2.0 + wall_thickness_mm / 2.0
    wall_z = base_thickness_mm / 2.0 + wall_height_mm / 2.0
    with BuildPart() as bracket:
        Box(width_mm, base_depth_mm, base_thickness_mm)
        with Locations((0.0, wall_y, wall_z)):
            Box(width_mm, wall_thickness_mm, wall_height_mm)
        if base_hole_diameter_mm is not None:
            base_hole_diameter_mm = _positive("base_hole_diameter_mm", base_hole_diameter_mm)
            with Locations(*rectangular_hole_pattern(width_mm, base_depth_mm, width_mm * 0.25, base_depth_mm * 0.28)):
                Hole(radius=base_hole_diameter_mm / 2.0, depth=base_thickness_mm + 1.0)
        if wall_hole_diameter_mm is not None:
            wall_hole_diameter_mm = _positive("wall_hole_diameter_mm", wall_hole_diameter_mm)
            wall_hole_z = base_thickness_mm / 2.0 + wall_height_mm * 0.55
            for x in (-width_mm / 4.0, width_mm / 4.0):
                with Locations((x, wall_y, wall_hole_z)):
                    Box(
                        wall_hole_diameter_mm,
                        wall_thickness_mm + 1.0,
                        wall_hole_diameter_mm,
                        mode=Mode.SUBTRACT,
                    )
        if rib_count:
            rib_thickness_mm = _positive("rib_thickness_mm", rib_thickness_mm)
            rib_depth_mm = max(wall_thickness_mm, base_depth_mm * 0.45)
            rib_height_mm = wall_height_mm * 0.72
            if rib_count == 1:
                rib_x_positions = [0.0]
            else:
                spacing = width_mm / (rib_count + 1)
                rib_x_positions = [
                    -width_mm / 2.0 + spacing * (index + 1)
                    for index in range(rib_count)
                ]
            for rib_x in rib_x_positions:
                with Locations(
                    (
                        rib_x,
                        wall_y + wall_thickness_mm / 2.0 + rib_depth_mm / 2.0,
                        base_thickness_mm / 2.0 + rib_height_mm / 2.0,
                    )
                ):
                    Box(rib_thickness_mm, rib_depth_mm, rib_height_mm)
    bracket.part.label = label
    return bracket.part


def make_servo_pocket_block(
    width_mm: float,
    depth_mm: float,
    height_mm: float,
    pocket_width_mm: float,
    pocket_depth_mm: float,
    pocket_cut_depth_mm: float,
    *,
    pocket_offset_mm: Point2D = (0.0, 0.0),
    label: str = "servo_pocket_block",
) -> Part:
    """Create a rectangular block with a top-opening servo pocket."""

    width_mm = _positive("width_mm", width_mm)
    depth_mm = _positive("depth_mm", depth_mm)
    height_mm = _positive("height_mm", height_mm)
    pocket_width_mm = _positive("pocket_width_mm", pocket_width_mm)
    pocket_depth_mm = _positive("pocket_depth_mm", pocket_depth_mm)
    pocket_cut_depth_mm = _positive("pocket_cut_depth_mm", pocket_cut_depth_mm)
    if pocket_width_mm >= width_mm or pocket_depth_mm >= depth_mm:
        raise ValueError("servo pocket must fit inside the parent block")
    if pocket_cut_depth_mm >= height_mm:
        raise ValueError("servo pocket must not cut through the full block height")

    pocket_x, pocket_y = pocket_offset_mm
    tool_depth = pocket_cut_depth_mm + 0.02
    tool_z = height_mm / 2.0 - pocket_cut_depth_mm / 2.0 + 0.01
    with BuildPart() as block:
        Box(width_mm, depth_mm, height_mm)
        with Locations((float(pocket_x), float(pocket_y), tool_z)):
            Box(
                pocket_width_mm,
                pocket_depth_mm,
                tool_depth,
                mode=Mode.SUBTRACT,
            )
    block.part.label = label
    return block.part


def make_screw_boss(
    outer_diameter_mm: float,
    height_mm: float,
    clearance_diameter_mm: float,
    *,
    counterbore_diameter_mm: float | None = None,
    counterbore_depth_mm: float | None = None,
    label: str = "screw_boss",
) -> Part:
    """Create a cylindrical screw boss with an optional counterbore."""

    outer_diameter_mm = _positive("outer_diameter_mm", outer_diameter_mm)
    height_mm = _positive("height_mm", height_mm)
    clearance_diameter_mm = _positive("clearance_diameter_mm", clearance_diameter_mm)
    if clearance_diameter_mm >= outer_diameter_mm:
        raise ValueError("clearance hole must be smaller than the boss outer diameter")

    with BuildPart() as boss:
        Cylinder(radius=outer_diameter_mm / 2.0, height=height_mm)
        if counterbore_diameter_mm is not None or counterbore_depth_mm is not None:
            if counterbore_diameter_mm is None or counterbore_depth_mm is None:
                raise ValueError("counterbore diameter and depth must be supplied together")
            counterbore_diameter_mm = _positive(
                "counterbore_diameter_mm", counterbore_diameter_mm
            )
            counterbore_depth_mm = _positive("counterbore_depth_mm", counterbore_depth_mm)
            if counterbore_diameter_mm >= outer_diameter_mm:
                raise ValueError("counterbore must be smaller than the boss outer diameter")
            CounterBoreHole(
                radius=clearance_diameter_mm / 2.0,
                counter_bore_radius=counterbore_diameter_mm / 2.0,
                counter_bore_depth=counterbore_depth_mm,
                depth=height_mm + 1.0,
            )
        else:
            Hole(radius=clearance_diameter_mm / 2.0, depth=height_mm + 1.0)
    boss.part.label = label
    return boss.part


def make_servo_horn_plate(
    outer_diameter_mm: float,
    thickness_mm: float,
    *,
    center_bore_diameter_mm: float,
    bolt_circle_diameter_mm: float,
    mounting_hole_diameter_mm: float,
    hole_count: int = 4,
    label: str = "servo_horn_plate",
) -> Part:
    """Create a circular servo horn adapter plate with a bolt circle."""

    outer_diameter_mm = _positive("outer_diameter_mm", outer_diameter_mm)
    thickness_mm = _positive("thickness_mm", thickness_mm)
    center_bore_diameter_mm = _positive("center_bore_diameter_mm", center_bore_diameter_mm)
    bolt_circle_diameter_mm = _positive("bolt_circle_diameter_mm", bolt_circle_diameter_mm)
    mounting_hole_diameter_mm = _positive(
        "mounting_hole_diameter_mm", mounting_hole_diameter_mm
    )
    if center_bore_diameter_mm >= outer_diameter_mm:
        raise ValueError("center bore must be smaller than outer diameter")
    if bolt_circle_diameter_mm + mounting_hole_diameter_mm >= outer_diameter_mm:
        raise ValueError("bolt circle holes must fit inside the horn plate")

    with BuildPart() as plate:
        Cylinder(radius=outer_diameter_mm / 2.0, height=thickness_mm)
        Hole(radius=center_bore_diameter_mm / 2.0, depth=thickness_mm + 1.0)
        with Locations(*circular_hole_pattern(bolt_circle_diameter_mm, hole_count)):
            Hole(radius=mounting_hole_diameter_mm / 2.0, depth=thickness_mm + 1.0)
    plate.part.label = label
    return plate.part


def place(shape: Part, xyz_mm: Point3D, *, label: str | None = None) -> Part:
    """Return a placed copy of a part-like shape."""

    placed = Location(tuple(float(value) for value in xyz_mm)) * shape
    if label is not None:
        placed.label = label
    return placed


def make_two_link_finger_assembly(
    *,
    proximal_length_mm: float,
    distal_length_mm: float,
    link_width_mm: float,
    link_thickness_mm: float,
    hinge_pin_diameter_mm: float,
    hinge_gap_mm: float = 0.0,
    hinge_bore_clearance_mm: float = 0.25,
    link_stack_gap_mm: float = 0.25,
    hinge_pin_overhang_mm: float = 1.0,
    rounded_link_ends: bool = True,
    label: str = "example_servo_finger",
) -> Compound:
    """Create a two-link revolute finger mechanism as separate components.

    The default arrangement keeps the hinge centers coaxial and separates the
    moving links in Z by ``link_stack_gap_mm``. This gives the generated model a
    real pin-and-bore hinge without falsely merging the two links.
    """

    proximal_length_mm = _positive("proximal_length_mm", proximal_length_mm)
    distal_length_mm = _positive("distal_length_mm", distal_length_mm)
    hinge_gap_mm = _non_negative("hinge_gap_mm", hinge_gap_mm)
    link_width_mm = _positive("link_width_mm", link_width_mm)
    link_thickness_mm = _positive("link_thickness_mm", link_thickness_mm)
    hinge_pin_diameter_mm = _positive("hinge_pin_diameter_mm", hinge_pin_diameter_mm)
    hinge_bore_clearance_mm = _non_negative(
        "hinge_bore_clearance_mm", hinge_bore_clearance_mm
    )
    link_stack_gap_mm = _non_negative("link_stack_gap_mm", link_stack_gap_mm)
    hinge_pin_overhang_mm = _positive("hinge_pin_overhang_mm", hinge_pin_overhang_mm)
    hinge_bore_diameter_mm = hinge_pin_diameter_mm + 2.0 * hinge_bore_clearance_mm
    rounded_end_radius_mm = link_width_mm / 2.0 if rounded_link_ends else None
    proximal_hinge_offset_mm = _hinge_end_offset(proximal_length_mm, link_width_mm)
    distal_hinge_offset_mm = _hinge_end_offset(distal_length_mm, link_width_mm)
    if hinge_bore_diameter_mm >= link_width_mm:
        raise ValueError("hinge bore must be smaller than link width")

    proximal = place(
        make_finger_link(
            proximal_length_mm,
            link_width_mm,
            link_thickness_mm,
            hinge_hole_diameter_mm=hinge_bore_diameter_mm,
            hinge_hole_x_offsets_mm=[proximal_hinge_offset_mm],
            rounded_end_radius_mm=rounded_end_radius_mm,
            label="proximal_link",
        ),
        (
            -proximal_hinge_offset_mm - hinge_gap_mm / 2.0,
            0.0,
            -(link_thickness_mm + link_stack_gap_mm) / 2.0,
        ),
        label="proximal_link",
    )
    distal = place(
        make_finger_link(
            distal_length_mm,
            link_width_mm,
            link_thickness_mm,
            hinge_hole_diameter_mm=hinge_bore_diameter_mm,
            hinge_hole_x_offsets_mm=[-distal_hinge_offset_mm],
            rounded_end_radius_mm=rounded_end_radius_mm,
            label="distal_link",
        ),
        (
            distal_hinge_offset_mm + hinge_gap_mm / 2.0,
            0.0,
            (link_thickness_mm + link_stack_gap_mm) / 2.0,
        ),
        label="distal_link",
    )
    hinge_pin = make_hinge_pin(
        hinge_pin_diameter_mm,
        2.0 * link_thickness_mm + link_stack_gap_mm + 2.0 * hinge_pin_overhang_mm,
        label="hinge_pin",
    )

    return Compound(
        label=label,
        children=[proximal, distal, hinge_pin],
    )


__all__ = [
    "Align",
    "Box",
    "BuildPart",
    "Compound",
    "CounterBoreHole",
    "Cylinder",
    "Hole",
    "Location",
    "Locations",
    "Mode",
    "Part",
    "Point2D",
    "Point3D",
    "Unit",
    "circular_hole_pattern",
    "export_step",
    "make_bearing_seat_block",
    "make_counterbored_mounting_plate",
    "make_finger_link",
    "make_hinge_lug",
    "make_hinge_pin",
    "make_l_bracket",
    "make_mounting_plate",
    "make_screw_boss",
    "make_servo_pocket_block",
    "make_servo_horn_plate",
    "make_slotted_mounting_plate",
    "make_two_link_finger_assembly",
    "patch_build123d_font_scan",
    "place",
    "rectangular_hole_pattern",
]
