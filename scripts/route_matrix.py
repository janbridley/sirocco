"""Route Malice's switch matrix, MCU, battery, ground, and reset."""

import argparse
import math
import re
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

from ezdxf.math import ConstructionArc, Vec2
from sexpdata import ExpectClosingBracket, ExpectSExp, Parser, Symbol

if __package__:
    from .kicad_sexp import children
else:
    from kicad_sexp import children

FRONT = "F.Cu"
BACK = "B.Cu"
MCU = "XIAO_nRF52840_Plus_SMD"
ROWS = ("R1", "R2", "R3", "R4")
COLUMNS = tuple(f"C{i}" for i in range(1, 11))
THUMB_COLUMNS = {"C3", "C4", "C5", "C6", "C7", "C8"}
MCU_COLUMN_PADS = ("11", "23", "10", "22", "9", "21", "8", "3", "4", "5")
BACK_COLUMN_ORDER = ("C8", "C9", "C10", "C6", "C7")
BACK_COLUMN_PITCH = 0.80
BACK_COLUMN_CROSSING = Vec2(79, 55.50)
BACK_COLUMN_EAST_LANE = Vec2(128.3, 51.35)
OUTER_COLUMN_TAP_Y = 47.15
RIGHT_COLUMN_TAP_Y = {
    "C6": BACK_COLUMN_EAST_LANE.y + 3 * BACK_COLUMN_PITCH,
    "C7": BACK_COLUMN_EAST_LANE.y + 4 * BACK_COLUMN_PITCH,
    "C8": OUTER_COLUMN_TAP_Y,
}


@dataclass(frozen=True)
class Pad:
    center: Vec2
    footprint_rotation: float  # KiCad angle, in degrees
    net: str

    def offset(self, x: float, y: float) -> Vec2:
        """Apply a footprint-local offset from the pad center."""
        return self.center + Vec2(x, y).rotate_deg(-self.footprint_rotation)


@dataclass(frozen=True)
class Key:
    column: Pad
    contact: Pad
    anode: Pad
    cathode: Pad

    @property
    def column_via(self) -> Vec2:
        return self.column.offset(0, 1.9)


def footprint_pads(footprint: list):
    """Yield the number and board-space position of each netted pad."""
    _, x, y, *angle = next(children(footprint, "at"))
    origin = Vec2(x, y)
    rotation = angle[0] if angle else 0
    for pad in children(footprint, "pad"):
        net = next(children(pad, "net"), None)
        if net is None:
            continue
        dx, dy = next(children(pad, "at"))[1:3]
        center = origin + Vec2(dx, dy).rotate_deg(-rotation)
        yield pad[1], Pad(center, rotation, net[-1])


def read_keys(board: list) -> list[Key]:
    """Match the socket and diode by their shared per-key net."""
    switches = {}
    diodes = {}
    footprints = {
        "CPG135001S30_Choc_V1": switches,
        "D_SOD-123": diodes,
    }
    for footprint in children(board, "footprint"):
        group = footprints.get(footprint[1])
        if group is None:
            continue
        pads = {
            number: pad
            for number, pad in footprint_pads(footprint)
            if number in ("1", "2")
        }
        if pads.keys() != {"1", "2"} or pads["2"].net in group:
            raise ValueError(f"Invalid or duplicate pads on {footprint[1]}")
        group[pads["2"].net] = pads

    if len(switches) != 36 or switches.keys() != diodes.keys():
        raise ValueError("Expected 36 socket and diode pairs")
    keys = [
        Key(switches[net]["1"], switches[net]["2"], diodes[net]["2"], diodes[net]["1"])
        for net in sorted(switches)
    ]
    expected = {
        (row, column)
        for row in ROWS
        for column in COLUMNS
        if row != "R4" or column in THUMB_COLUMNS
    }
    if {(key.cathode.net, key.column.net) for key in keys} != expected:
        raise ValueError("Expected three complete alpha rows and six thumb keys")
    return keys


class Copper:
    """Encode added copper in the source board's KiCad 8 format."""

    def __init__(self, board: list):
        self.net_ids = {name: number for _, number, name in children(board, "net")}
        self.entries: list[str] = []

    def trace(
        self,
        net: str,
        layer: str,
        *points: Vec2 | tuple[float, float],
        width: float = 0.20,
    ) -> None:
        coordinates = (f"{x:.6f} {y:.6f}" for x, y in points)
        for start, end in pairwise(coordinates):
            if start != end:
                self.entries.append(
                    f"(segment (start {start}) (end {end}) "
                    f'(width {width:.2f}) (layer "{layer}") (net {self.net_ids[net]}))'
                )

    def arc(
        self, net: str, layer: str, start: Vec2, mid: Vec2, end: Vec2, *, width: float
    ) -> None:
        geometry = " ".join(
            f"({tag} {point.x:.6f} {point.y:.6f})"
            for tag, point in (("start", start), ("mid", mid), ("end", end))
        )
        self.entries.append(
            f'(arc {geometry} (width {width:.2f}) (layer "{layer}") (net {self.net_ids[net]}))'
        )

    def via(self, net: str, at: Vec2) -> None:
        self.entries.append(
            f"(via (at {at.x:.6f} {at.y:.6f}) (size 0.62) (drill 0.30) "
            f'(layers "{FRONT}" "{BACK}") (net {self.net_ids[net]}))'
        )


def jog(start: Vec2, end: Vec2, *, axial_first: bool) -> Vec2:
    """Locate the corner between an axial run and a 45° jog."""
    delta = end - start
    diagonal = min(abs(delta.x), abs(delta.y))
    step = Vec2(math.copysign(diagonal, delta.x), math.copysign(diagonal, delta.y))
    return end - step if axial_first else start + step


def route_contacts(keys: list[Key], copper: Copper) -> None:
    for key in keys:
        copper.trace(key.contact.net, BACK, key.contact.center, key.anode.center)
        copper.trace(key.column.net, BACK, key.column.center, key.column_via)
        copper.via(key.column.net, key.column_via)


def route_columns(keys: list[Key], copper: Copper) -> None:
    for net in COLUMNS:
        column = sorted(
            (key for key in keys if key.column.net == net),
            key=lambda key: key.cathode.net,
        )
        for upper, lower in pairwise(column):
            start, end = upper.column_via, lower.column_via
            # [aesthetics] Absorb the small alpha-row stagger into a straight trace run
            if abs(end.x - start.x) <= 0.55:
                copper.trace(net, FRONT, start, end)
                continue
            # Put the jog where the link stays right of the contact drills.
            corner = jog(start, end, axial_first=end.x < start.x)
            tap_y = RIGHT_COLUMN_TAP_Y.get(net)
            if lower.cathode.net == "R4" and tap_y is not None:
                # End both pieces of the thumb link at the MCU via.
                tap = Vec2(end.x, tap_y)
                if not (corner.x == end.x and corner.y < tap.y < end.y):
                    raise ValueError(f"Expected a vertical thumb link at the {net} tap")
                copper.trace(net, FRONT, start, corner, tap, end)
            else:
                copper.trace(net, FRONT, start, corner, end)


def row_port(key: Key) -> Vec2:
    """Locate a row feed or bridge on the far side of a switch."""
    return key.contact.offset(10.275, 10.6)


def row_junction(key: Key) -> Vec2:
    """Put the row tap below the switch and outboard of its alignment drill."""
    return key.cathode.offset(-7.3, -0.7)


def west_row_entry(keys: list[Key]) -> Vec2:
    """Bring the first cathode down to the second switch's horizontal run."""
    return Vec2(row_junction(keys[0]).x, row_junction(keys[1]).y)


def route_row_halves(keys: list[Key], copper: Copper) -> tuple[Vec2, Vec2]:
    """Run stairstep trunks below the switch drills and tap the cathodes."""
    middle = len(keys) // 2
    net = keys[0].cathode.net
    left_port = row_port(keys[middle - 1])
    # Put the east bridge vias on the first horizontal run of each row.
    first_east = keys[middle]
    right_port = row_junction(first_east)
    if net in ("R1", "R2"):
        # The R2 bridge lane passes between the center and contact drills.
        via_offset = 3.5 if net == "R1" else 5.26
        right_port = Vec2(row_port(first_east).x - via_offset, right_port.y)
    for index, (half, port) in enumerate(
        ((keys[:middle], left_port), (keys[middle:], right_port))
    ):
        junctions = {port}
        west_alpha = index == 0 and net != "R4"
        for key in half:
            cathode = key.cathode
            junction = row_junction(key)
            if west_alpha and key is half[0]:
                junction = west_row_entry(half)
            copper.trace(
                net, BACK, cathode.center, cathode.offset(-0.7, -0.7), junction
            )
            junctions.add(junction)
        # Keep the west alpha jogs clear of the column bundle. Elsewhere
        # take the step on the south side of the switch drills.
        for start, end in pairwise(
            sorted(junctions, key=lambda point: (point.x, point.y))
        ):
            axial_first = start.y < end.y if west_alpha else start.y > end.y
            copper.trace(
                net, BACK, start, jog(start, end, axial_first=axial_first), end
            )
    return left_port, right_port


def route_front_bridge(
    copper: Copper,
    net: str,
    left_port: Vec2,
    vias: tuple[Vec2, Vec2],
    crossing: float,
    right_lane: float,
) -> None:
    """Cross the cutout on front copper with clipped right-angle bends."""
    left, right = vias
    copper.trace(net, BACK, left_port, jog(left_port, left, axial_first=False), left)
    copper.via(net, left)
    copper.via(net, right)
    path = [
        left,
        Vec2(left.x, crossing),
        Vec2(right_lane, crossing),
        Vec2(right_lane, right.y),
    ]
    if path[-1] != right:
        path.append(right)

    clipped = [left]
    for previous, corner, following in zip(path, path[1:], path[2:]):
        before = corner.distance(previous)
        after = corner.distance(following)
        cut = min(0.75, before / 2, after / 2)
        clipped.extend(
            (corner.lerp(previous, cut / before), corner.lerp(following, cut / after))
        )
    copper.trace(net, FRONT, *clipped, right)


def route_rows(board: list, keys: list[Key], copper: Copper) -> None:
    inner_ports = {}
    for net in ROWS:
        row = sorted(
            (key for key in keys if key.cathode.net == net),
            key=lambda key: key.cathode.center.x,
        )
        inner_ports[net] = route_row_halves(row, copper)

    # The battery opening is the Edge.Cuts contour wholly between the inner
    # alpha keys. The outer outline spans past those keys.
    left, right = inner_ports["R1"]
    cutout = []
    for edge in children(board, "gr_line"):
        if str(next(children(edge, "layer"))[1]) != "Edge.Cuts":
            continue
        start, end = (Vec2(next(children(edge, tag))[1:]) for tag in ("start", "end"))
        if all(left.x < p.x < right.x for p in (start, end)):
            cutout.extend((start, end))
    if not cutout:
        raise ValueError("Expected a battery cutout between the inner columns")
    top = min(p.y for p in cutout)
    bottom = max(p.y for p in cutout)

    # R1 goes ahead of the opening. Its right lane passes inside the
    # mirrored socket drills. R2 goes behind the opening and crosses
    # over R3 on the other copper layer.
    route_front_bridge(
        copper,
        "R1",
        left,
        (left + (4.5, 1.5), right),
        crossing=top - 2.0,
        right_lane=right.x - 12.5,
    )
    left, right = inner_ports["R2"]
    route_front_bridge(
        copper, "R2", left, (left + (5.6, 1.5), right), bottom + 1.2, right.x
    )

    # R4 stays ahead of the connector and fuse. Place R3 opposite R4
    # across the center of the back-copper column bundle.
    r4_crossing = inner_ports["R4"][0].y - 8.6
    bundle_center = (
        BACK_COLUMN_CROSSING.y + (len(BACK_COLUMN_ORDER) - 1) * BACK_COLUMN_PITCH / 2
    )
    for net, crossing in (
        ("R3", 2 * bundle_center - r4_crossing),
        ("R4", r4_crossing),
    ):
        left, right = inner_ports[net]
        copper.trace(
            net,
            BACK,
            left,
            Vec2(left.x + abs(crossing - left.y), crossing),
            Vec2(right.x - abs(crossing - right.y), crossing),
            right,
        )


def terminals(footprint: list, net: str, *numbers: str) -> list[Vec2]:
    pads = [
        (number, pad.center)
        for number, pad in footprint_pads(footprint)
        if number in numbers and pad.net == net
    ]
    if sorted(number for number, _ in pads) != sorted(numbers):
        raise ValueError(f"Expected {len(numbers)} {net} pads on {footprint[1]}")
    return sorted((center for _, center in pads), key=lambda center: center.x)


def route_mcu_columns(mcu: list, keys: list[Key], copper: Copper) -> None:
    """Connect both banks of XIAO column pads in pin order."""
    column_vias = {(key.column.net, key.cathode.net): key.column_via for key in keys}
    # Follow the stagger below the left thumb switches in their local frame.
    thumb_origin = column_vias["C3", "R4"]
    along_thumbs = (column_vias["C5", "R4"] - thumb_origin).normalize()
    below_thumbs = along_thumbs.orthogonal()
    slope = along_thumbs.y / along_thumbs.x
    lane_spacing = 0.85

    # Leave the west column vias in a straight line outside the module.
    for net, number, lane_y in zip(
        COLUMNS[:5], MCU_COLUMN_PADS[:5], (39.8, 40.65, 43.0, 43.85, 44.7), strict=True
    ):
        (pad,) = terminals(mcu, net, number)
        via = Vec2(pad.x, 67.25)
        copper.trace(net, BACK, pad, via)
        copper.via(net, via)
        escape = Vec2(pad.x + 2, lane_y)
        departure = escape + (-2, 2)
        if net in ("C1", "C2"):
            # The two outer columns end in the bottom alpha row.
            target = column_vias[net, "R3"]
            approach = target + (0, 2.5)
            bend = jog(escape, approach, axial_first=True)
            copper.trace(net, FRONT, via, departure, escape, bend, approach, target)
        else:
            # Nest the three fan-out lanes so each can turn into its thumb via
            # without crossing the next lane or the existing column links.
            target = column_vias[net, "R4"]
            inset = 4.4 + lane_spacing * (int(net[1:]) - 3)
            peel = target + below_thumbs * inset - along_thumbs * 1.25
            approach = target + below_thumbs * (inset - 1.25)
            shoulder = Vec2(6, lane_y)
            # Intersect the 45° shoulder with the lane parallel to the thumbs.
            x = (peel.y - slope * peel.x - shoulder.y + shoulder.x) / (1 - slope)
            bend = Vec2(x, shoulder.y + x - shoulder.x)
            copper.trace(
                net,
                FRONT,
                via,
                departure,
                escape,
                shoulder,
                bend,
                peel,
                approach,
                target,
            )

    # Bring the two banks together between the R3 and R4 bridges.
    pad_numbers = dict(zip(COLUMNS, MCU_COLUMN_PADS, strict=True))
    for index, net in enumerate(BACK_COLUMN_ORDER):
        (pad,) = terminals(mcu, net, pad_numbers[net])
        offset = BACK_COLUMN_PITCH * index
        lead = Vec2(5, 42.2 + offset)
        rise = Vec2(17, lead.y)
        around_antenna = net in ("C6", "C7")
        if around_antenna:
            # Turn together below the antenna, then rise outside its east edge.
            lane_offset = (index - 3) * BACK_COLUMN_PITCH
            lower_y = 62.4 + lane_offset
            upright_x = 12.4 + lane_offset
            # Keep the same perpendicular spacing through both 45° bends.
            clip_offset = lane_offset * (2 - math.sqrt(2))
            lower_clip = 1.2 + clip_offset
            upper_clip = 1.2 - clip_offset
            path = [
                pad,
                (pad.x, lower_y + 0.6),
                (pad.x + 0.6, lower_y),
                (upright_x - lower_clip, lower_y),
                (upright_x, lower_y - lower_clip),
                (upright_x, rise.y + upper_clip),
                (upright_x + upper_clip, rise.y),
            ]
        else:
            departure = Vec2(pad.x, lead.y + (lead.x - pad.x) / 2)
            path = [pad, departure, lead]
        crossing = BACK_COLUMN_CROSSING + (0, offset)
        east_lane = BACK_COLUMN_EAST_LANE + (0, offset)
        # Center the bundle between the R3 and R4 bridges, then turn all
        # five lanes together to clear the right thumb switches.
        path.extend((rise, crossing, (120, crossing.y), east_lane))

        thumb_link = net in RIGHT_COLUMN_TAP_Y
        target = column_vias[net, "R4" if thumb_link else "R3"]
        tap = Vec2(target.x, RIGHT_COLUMN_TAP_Y.get(net, OUTER_COLUMN_TAP_Y + offset))
        if not around_antenna:
            # Lift the three outer columns together past the C7 thumb switch.
            turn = Vec2(151, east_lane.y)
            exit_lane = Vec2(turn.x + 2 * (turn.y - tap.y), tap.y)
            path.extend((turn, exit_lane))

        copper.via(net, tap)
        copper.trace(net, BACK, *path, tap)
        if not thumb_link:
            copper.trace(net, FRONT, tap, target)


def route_mcu_rows(mcu: list, keys: list[Key], copper: Copper) -> None:
    # Tap the west end of each row. R1 is the outside lane so R2 and R3
    # can turn off in order without crossing the rest of the bundle.
    targets = {
        net: sorted(
            (key for key in keys if key.cathode.net == net),
            key=lambda key: key.cathode.center.x,
        )
        for net in ROWS
    }
    pitch = 0.80
    for index, (net, number) in enumerate(zip(ROWS[:3], ("1", "15", "2"), strict=True)):
        (pad,) = terminals(mcu, net, number)
        lane_x = -13.12 + index * pitch
        lane_y = 46.65 - index * pitch
        clip = 0.70 + (2 - index) * pitch * (2 - math.sqrt(2))
        target = west_row_entry(targets[net])
        copper.trace(
            net,
            BACK,
            pad,
            (pad.x, lane_y + 0.60),
            (pad.x - 0.60, lane_y),
            (lane_x + clip, lane_y),
            (lane_x, lane_y - clip),
            (lane_x, target.y + clip),
            (lane_x + clip, target.y),
            target,
        )

    # Follow the top and outboard edges of the antenna keepout on back copper.
    # Switch layers below the keepout to cross the rising column pair.
    (pad,) = terminals(mcu, "R4", "16")
    via = Vec2(11.55, 60.6)
    target = row_junction(targets["R4"][0])
    copper.trace(
        "R4",
        BACK,
        pad,
        (pad.x, 49.4),
        (pad.x + 0.6, 50.0),
        (11.2, 50.0),
        (via.x, 50.35),
        via,
    )
    copper.via("R4", via)
    copper.trace("R4", FRONT, via, jog(via, target, axial_first=True), target)
    copper.via("R4", target)


def route_power(board: list, footprints: dict[str, list], copper: Copper) -> None:
    mcu = footprints[MCU]
    fuse = footprints["Fuse_1206_3216Metric"]
    connector = footprints["JST_S2B-PH-SM4-TB"]
    (raw_source,) = terminals(connector, "BAT_RAW", "1")
    (raw_fuse,) = terminals(fuse, "BAT_RAW", "1")
    (bat_source,) = terminals(fuse, "BAT+", "2")
    (bat_mcu,) = terminals(mcu, "BAT+", "28")
    (gnd_source,) = terminals(connector, "GND", "2")
    (gnd_edge,) = terminals(mcu, "GND", "13")
    (gnd_left,) = terminals(mcu, "GND", "27")
    (gnd_right,) = terminals(mcu, "GND", "29")

    def trace(net: str, layer: str, *points: Vec2 | tuple[float, float]) -> None:
        copper.trace(net, layer, *points, width=0.50)

    raw_corner = jog(raw_fuse, raw_source, axial_first=True)
    trace("BAT_RAW", BACK, raw_fuse, raw_corner, raw_source)

    # Escape between the inside pads and the antenna, then follow the
    # lower board edge together on front copper.
    via_x = 3.90
    bat_via = Vec2(via_x, bat_mcu.y - 1.7)
    gnd_via = Vec2(via_x, gnd_right.y + 1.7)
    fuse_via = bat_source + (0, 2)
    connector_via = gnd_source + (0, 2.3)
    for net, via in (
        ("BAT+", bat_via),
        ("BAT+", fuse_via),
        ("GND", gnd_via),
        ("GND", connector_via),
    ):
        copper.via(net, via)
    trace("BAT+", BACK, bat_mcu, jog(bat_mcu, bat_via, axial_first=True), bat_via)
    trace("GND", BACK, gnd_right, jog(gnd_right, gnd_via, axial_first=True), gnd_via)
    trace("BAT+", BACK, fuse_via, bat_source)
    trace("GND", BACK, connector_via, gnd_source)

    junction = Vec2(gnd_edge.x, gnd_left.y)
    trace("GND", BACK, gnd_edge, junction, gnd_left)
    trace("GND", BACK, junction, jog(junction, gnd_right, axial_first=True), gnd_right)

    # Separate the two parallel front copper escapes before they reach the lower bank.
    bat_lane = bat_via + (1.08, 2.1)
    trace("BAT+", FRONT, bat_via, jog(bat_via, bat_lane, axial_first=True), bat_lane)

    # Follow the lower-left Edge.Cuts arc and the straight edge into the
    # battery area. The concentric arcs keep the pair evenly spaced.
    for edge in children(board, "gr_arc"):
        if str(next(children(edge, "layer"))[1]) != "Edge.Cuts":
            continue
        ends = [Vec2(next(children(edge, tag))[1:]) for tag in ("start", "end")]
        left, right = sorted(ends, key=lambda point: point.x)
        if left.x < 0 < right.x < fuse_via.x and left.y > 60:
            mid = Vec2(next(children(edge, "mid"))[1:])
            shoulder = ConstructionArc.from_3p(left, right, mid)
            break
    else:
        raise ValueError("Expected the lower-left board shoulder arc")

    for edge in children(board, "gr_line"):
        if str(next(children(edge, "layer"))[1]) != "Edge.Cuts":
            continue
        ends = [Vec2(next(children(edge, tag))[1:]) for tag in ("start", "end")]
        start, end = sorted(ends, key=lambda point: point.x)
        if start.isclose(right, abs_tol=0.001) and end.x > start.x:
            slope = (end.y - start.y) / (end.x - start.x)
            break
    else:
        raise ValueError("Expected the straight edge below the thumb keys")

    # Start the concentric arcs on the same radius line.
    center = shoulder.center
    start_dx = 13 - center.x
    start_radius = Vec2(start_dx, -math.sqrt(shoulder.radius**2 - start_dx**2))
    for net, origin, destination, inset, split_x in (
        ("BAT+", bat_lane, fuse_via, 2.31, 84.5),
        ("GND", gnd_via, connector_via, 1.16, 87.5),
    ):
        radius = shoulder.radius + inset
        start = center + start_radius.normalize(radius)
        end = center + (right - center).normalize(radius)
        mid = center + (start.lerp(end) - center).normalize(radius)
        split = Vec2(split_x, end.y + (split_x - end.x) * slope)

        # Use matching 1:2 diagonals into the shoulder arcs.
        turn = Vec2(origin.x, start.y - (start.x - origin.x) / 2)
        trace(net, FRONT, origin, turn, start)
        copper.arc(net, FRONT, start, mid, end, width=0.50)
        trace(
            net,
            FRONT,
            end,
            split,
            jog(split, destination, axial_first=False),
            destination,
        )


def route_swd(footprints: dict[str, list], copper: Copper) -> None:
    mcu = footprints[MCU]
    probe = footprints["SWD_Probe"]
    (swdio,) = terminals(mcu, "SWDIO", "24")
    via_x = swdio.x - 1.6
    for net, source_number, probe_number in (
        ("SWDIO", "24", "1"),
        ("SWDCLK", "25", "2"),
        ("GND", "27", "3"),
    ):
        (source,) = terminals(mcu, net, source_number)
        (pad,) = terminals(probe, net, probe_number)
        via = Vec2(via_x, pad.y)
        copper.trace(net, BACK, source, jog(source, via, axial_first=False), via)
        copper.via(net, via)
        copper.trace(net, FRONT, via, pad)

    (source,) = terminals(mcu, "3V3", "12")
    (pad,) = terminals(probe, "3V3", "4")
    via = source + (0, 1.7)
    copper.trace("3V3", BACK, source, via)
    copper.via("3V3", via)
    copper.trace("3V3", FRONT, via, jog(via, pad, axial_first=False), pad)


def route_reset(footprints: dict[str, list], copper: Copper) -> None:
    """Route the reset signal and its ground return to the reset switch."""
    mcu = footprints[MCU]
    switch = footprints["Panasonic_EVQPUC02K"]
    (reset_mcu,) = terminals(mcu, "RESET", "26")
    (gnd_left,) = terminals(mcu, "GND", "27")
    (gnd_edge,) = terminals(mcu, "GND", "13")
    # Each terminal number corresponds to two separate pads on the switch.
    reset_left, reset_right = terminals(switch, "RESET", "1", "1")
    gnd_switch_left, gnd_switch_right = terminals(switch, "GND", "2", "2")

    # Route the pair on front copper, offsetting the 45° bend to maintain
    # the same centerline spacing as on the straight runs.
    width = 0.25
    spacing = 1.15
    bend_offset = spacing * (math.sqrt(2) - 1)
    reset_lane = -12.3
    ground_lane = reset_lane + spacing
    reset_crossing = -9.25
    ground_crossing = reset_crossing + spacing
    reset_bend = -3.15
    reset_corner = Vec2(reset_lane, reset_bend)
    ground_corner = Vec2(ground_lane, reset_bend + bend_offset)
    reset_turn = Vec2(reset_lane + reset_bend - reset_crossing, reset_crossing)
    ground_turn = reset_turn + (bend_offset, spacing)

    reset_via = reset_mcu + (0, -1.8)
    ground_via = Vec2(-6.05, reset_via.y - spacing)
    copper.via("RESET", reset_via)
    copper.via("GND", ground_via)
    copper.trace("RESET", BACK, reset_mcu, reset_via, width=width)
    ground_tap = Vec2(gnd_edge.x, gnd_left.y)
    ground_departure = jog(ground_tap, ground_via, axial_first=False)
    copper.trace("GND", BACK, ground_tap, ground_departure, ground_via, width=width)

    reset_exit = Vec2(reset_lane, reset_via.y - 0.6)
    ground_exit = Vec2(ground_lane, ground_via.y - 0.6)
    reset_approach = Vec2(reset_left.x - 4, reset_crossing)
    ground_approach = Vec2(reset_approach.x, ground_crossing)
    copper.via("RESET", reset_approach)
    copper.via("GND", ground_approach)
    copper.trace(
        "RESET",
        FRONT,
        reset_via,
        jog(reset_via, reset_exit, axial_first=True),
        reset_exit,
        reset_corner,
        reset_turn,
        reset_approach,
        width=width,
    )
    # Pass between the rear locating hole and the center mounting hole.
    ground_branch = gnd_switch_left + (0, 1.50)
    copper.trace(
        "GND",
        FRONT,
        ground_via,
        jog(ground_via, ground_exit, axial_first=True),
        ground_exit,
        ground_corner,
        ground_turn,
        ground_approach,
        width=width,
    )
    copper.trace(
        "GND",
        BACK,
        ground_approach,
        jog(ground_approach, ground_branch, axial_first=False),
        ground_branch,
        width=width,
    )

    # Pass between the alignment holes, outside the ground pads' 0.50 mm clearance.
    reset_switch_y = gnd_switch_left.y - 1.16
    reset_entry = Vec2(reset_left.x, reset_switch_y)
    copper.trace(
        "RESET",
        BACK,
        reset_approach,
        jog(reset_approach, reset_entry, axial_first=False),
        reset_entry,
        (reset_right.x, reset_switch_y),
        reset_right,
        width=width,
    )
    copper.trace("RESET", BACK, reset_entry, reset_left, width=width)
    copper.trace(
        "GND",
        BACK,
        gnd_switch_left,
        ground_branch,
        (gnd_switch_right.x, ground_branch.y),
        gnd_switch_right,
        width=width,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Unrouted Ergogen .kicad_pcb")
    parser.add_argument("output", type=Path, help="Destination .kicad_pcb")
    args = parser.parse_args()
    pcb_paths = {args.input.resolve(), args.output.resolve()}
    if len(pcb_paths) != 2:
        parser.error("Output must be separate from input")
    text = args.input.read_text().rstrip()
    opening = re.match(r"(?:\s|;[^\n]*\n)*\(", text)
    if opening is None:
        parser.error("Input must begin with a KiCad board expression")
    try:
        # Start inside the root list so the parser returns its closing position.
        closing, board = Parser(text, nil=None, true=None).parse_sexp(opening.end())
    except (ExpectClosingBracket, ExpectSExp, AttributeError, IndexError):
        parser.error("Input contains an invalid KiCad board expression")
    if closing != len(text) - 1 or text[closing] != ")":
        parser.error("Input must end at the KiCad board's closing parenthesis")
    if (
        not board
        or board[0] != Symbol("kicad_pcb")
        or any(next(children(board, tag), None) for tag in ("segment", "arc", "via"))
    ):
        parser.error("Input must be an unrouted KiCad board")
    try:
        keys = read_keys(board)
        copper = Copper(board)
        route_contacts(keys, copper)
        route_columns(keys, copper)
        route_rows(board, keys, copper)
        footprints = {
            footprint[1]: footprint for footprint in children(board, "footprint")
        }
        mcu = footprints[MCU]
        route_mcu_columns(mcu, keys, copper)
        route_mcu_rows(mcu, keys, copper)
        route_power(board, footprints, copper)
        route_reset(footprints, copper)
        route_swd(footprints, copper)
        # Pour ground on both sides. KiCad clips a fill to the board outline and
        # cutouts, so the bounding box of Edge.Cuts is enough to cover the board.
        xs, ys = [], []
        for tag in ("gr_line", "gr_arc"):
            for edge in children(board, tag):
                if str(next(children(edge, "layer"))[1]) != "Edge.Cuts":
                    continue
                for point in (*children(edge, "start"), *children(edge, "end")):
                    xs.append(point[1])
                    ys.append(point[2])
        pour = " ".join(
            f"(xy {x:.6f} {y:.6f})"
            for x, y in (
                (min(xs) - 2, min(ys) - 2),
                (max(xs) + 2, min(ys) - 2),
                (max(xs) + 2, max(ys) + 2),
                (min(xs) - 2, max(ys) + 2),
            )
        )
        for layer in (FRONT, BACK):
            copper.entries.append(
                f'(zone (net {copper.net_ids["GND"]}) (net_name "GND") '
                f'(layer "{layer}") (name "GND plane {layer}") (hatch edge 0.5) '
                "(connect_pads (clearance 0.5)) (min_thickness 0.25) "
                "(fill yes (thermal_gap 0.5) (thermal_bridge_width 0.35) "
                f"(island_removal_mode 0)) (polygon (pts {pour})))"
            )

        # Hold the pour back from the antenna. The footprint's own rule area
        # already keeps copper out of the antenna itself; this keeps the much
        # larger plane a further margin away without moving any trace.
        antenna_zone = next(children(mcu, "zone"))
        antenna_outline = next(children(antenna_zone, "polygon"))
        antenna_pts = list(children(next(children(antenna_outline, "pts")), "xy"))
        ax = [point[1] for point in antenna_pts]
        ay = [point[2] for point in antenna_pts]
        margin = 2.5
        setback = " ".join(
            f"(xy {x:.6f} {y:.6f})"
            for x, y in (
                (min(ax) - margin, min(ay) - margin),
                (max(ax) + margin, min(ay) - margin),
                (max(ax) + margin, max(ay) + margin),
                (min(ax) - margin, max(ay) + margin),
            )
        )
        for layer in (FRONT, BACK):
            copper.entries.append(
                f'(zone (net 0) (net_name "") (layer "{layer}") '
                '(name "Antenna pour setback") (hatch edge 0.5) '
                "(connect_pads (clearance 0)) (min_thickness 0.25) "
                "(keepout (tracks allowed) (vias allowed) (pads allowed) "
                f"(copperpour not_allowed) (footprints allowed)) "
                f"(polygon (pts {setback})))"
            )
    except (KeyError, StopIteration, ValueError) as exc:
        parser.error(str(exc) or "Incomplete footprint or outline data")
    # Append tracks and vias to leave the generated footprints and outline intact.
    args.output.write_text(
        text[:closing] + "\n  " + "\n  ".join(copper.entries) + "\n)\n"
    )


if __name__ == "__main__":
    main()
