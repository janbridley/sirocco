"""Route Sirocco's switch matrix, MCU, battery, ground, and reset."""

from __future__ import annotations

import argparse
import math
import re
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

from ezdxf.math import Vec2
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
OutlineEdge = tuple[str, Vec2, Vec2]
Point = Vec2 | tuple[float, float]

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
    kind: str = ""  # KiCad pad type: smd, thru_hole or np_thru_hole
    paste: bool = False  # SMD land with a paste aperture, i.e. machine-placed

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


def footprint_pads(footprint: list) -> Iterator[tuple[str, Pad]]:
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
        layers = next(children(pad, "layers"), [])
        paste = any(str(layer).endswith(".Paste") for layer in layers[1:])
        yield pad[1], Pad(center, rotation, net[-1], str(pad[2]), paste)


def read_keys(board: list) -> list[Key]:
    """Match the socket and diode by their shared per-key net."""
    switches, diodes = {}, {}
    groups = {"CPG135001S30_Choc_V1": switches, "D_SOD-123": diodes}
    for footprint in children(board, "footprint"):
        group = groups.get(footprint[1])
        if group is None:
            continue
        pads = {}
        for number, pad in footprint_pads(footprint):
            if number not in ("1", "2"):
                continue
            # Dual-mount keys carry a plated pin hole and a copper neck under
            # the land's number. Route from the pasted land, which is what the
            # assembler solders the socket to.
            if number not in pads or (pad.paste and not pads[number].paste):
                pads[number] = pad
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

    def path(
        self, net: str, layer: str, start: Point, width: float = 0.20
    ) -> TracePath:
        return TracePath(self, net, layer, Vec2(start), width)

    def trace(self, net: str, layer: str, *points: Point, width: float = 0.20) -> None:
        coordinates = (f"{x:.6f} {y:.6f}" for x, y in points)
        for start, end in pairwise(coordinates):
            if start != end:
                self.entries.append(
                    f"(segment (start {start}) (end {end}) "
                    f'(width {width:.2f}) (layer "{layer}") (net {self.net_ids[net]}))'
                )

    def via(self, net: str, at: Vec2) -> None:
        self.entries.append(
            f"(via (at {at.x:.6f} {at.y:.6f}) (size 0.62) (drill 0.30) "
            f'(layers "{FRONT}" "{BACK}") (net {self.net_ids[net]}))'
        )


@dataclass
class TracePath:
    copper: Copper
    net: str
    layer: str
    at: Vec2
    width: float

    def to(self, *points: Point) -> TracePath:
        self.copper.trace(self.net, self.layer, self.at, *points, width=self.width)
        if points:
            self.at = Vec2(points[-1])
        return self

    def jog_to(self, end: Vec2, *, first: str) -> TracePath:
        return self.to(jog(self.at, end, first=first), end)

    def via(self) -> TracePath:
        self.copper.via(self.net, self.at)
        self.layer = BACK if self.layer == FRONT else FRONT
        return self


def jog(start: Vec2, end: Vec2, *, first: str) -> Vec2:
    """Locate the corner between an axial run and a 45° jog."""
    if first not in ("axial", "diagonal"):
        raise ValueError(f"Unknown first jog leg: {first}")
    delta = end - start
    diagonal = min(abs(delta.x), abs(delta.y))
    step = Vec2(math.copysign(diagonal, delta.x), math.copysign(diagonal, delta.y))
    return end - step if first == "axial" else start + step


def route_columns(keys: list[Key], columns: dict, taps: dict, copper: Copper) -> None:
    for key in keys:
        copper.trace(key.contact.net, BACK, key.contact.center, key.anode.center)
        copper.path(key.column.net, BACK, key.column.center).to(key.column_via).via()

    for net, column in columns.items():
        for upper, lower in pairwise(column):
            start, end = upper.column_via, lower.column_via
            # Keep the jog clear of the contact drills.
            first = "axial" if end.x < start.x else "diagonal"
            if lower.cathode.net == "R4" and net in taps:
                corner = jog(start, end, first=first)
                tap = taps[net]
                if not (corner.x == end.x and corner.y < tap.y < end.y):
                    raise ValueError(f"Expected a vertical thumb link at the {net} tap")
                copper.trace(net, FRONT, start, corner, tap, end)
            # Absorb the small alpha-row stagger into a straight run.
            elif abs(end.x - start.x) <= 0.55:
                copper.trace(net, FRONT, start, end)
            else:
                copper.path(net, FRONT, start).jog_to(end, first=first)


def row_port(key: Key) -> Vec2:
    return key.contact.offset(10.275, 10.6)


def row_junction(key: Key) -> Vec2:
    # Below the switch and outboard of its alignment drill.
    return key.cathode.offset(-7.3, -0.7)


def route_row_halves(keys: list[Key], entry: Vec2, copper: Copper) -> tuple[Vec2, Vec2]:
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
    for half, port in ((keys[:middle], left_port), (keys[middle:], right_port)):
        junctions = {port}
        west_alpha = half[0] is keys[0] and net != "R4"
        for key in half:
            cathode = key.cathode
            junction = entry if key is keys[0] else row_junction(key)
            corner = cathode.offset(-0.7, -0.7)
            copper.trace(net, BACK, cathode.center, corner, junction)
            junctions.add(junction)
        # Keep the west alpha jogs clear of the column bundle. Elsewhere
        # take the step on the south side of the switch drills.
        for start, end in pairwise(sorted(junctions, key=lambda p: (p.x, p.y))):
            axial = start.y < end.y if west_alpha else start.y > end.y
            first = "axial" if axial else "diagonal"
            copper.path(net, BACK, start).jog_to(end, first=first)
    return left_port, right_port


def route_front_bridge(copper, net, port, right, crossing, lane, ring=None) -> None:
    left = port + ((4.5 if net == "R1" else 5.6), 1.5)
    bridge = copper.path(net, BACK, port).jog_to(left, first="diagonal").via()
    path = [left, Vec2(left.x, crossing), Vec2(lane, crossing)]
    if ring is not None:
        # A plated contact ring and the center drill leave 0.17 mm too little
        # for a straight lane between them, so step west past the ring.
        step, reach = 0.35, 2.55
        path += [
            Vec2(lane, ring.y + reach + step),
            Vec2(lane - step, ring.y + reach),
            Vec2(lane - step, ring.y - reach),
            Vec2(lane, ring.y - reach - step),
        ]
    if lane != right.x:
        path.append(Vec2(lane, right.y))
    path.append(right)
    bridge.to(*clipped_bends(path), right).via()


def clipped_bends(points, clips=None):
    """Yield the two ends of each chamfer, with optional per-corner cuts."""
    triples = zip(points, points[1:], points[2:])
    for index, (before, corner, after) in enumerate(triples):
        incoming, outgoing = before - corner, after - corner
        cut = (
            clips[index]
            if clips
            else min(0.75, incoming.magnitude / 2, outgoing.magnitude / 2)
        )
        yield corner + incoming.normalize(cut)
        yield corner + outgoing.normalize(cut)


def route_rows(edges, rows, entries, copper: Copper) -> None:
    ports = {
        net: route_row_halves(row, entries[net], copper) for net, row in rows.items()
    }
    # The battery opening lies wholly between the inner alpha keys.
    left, right = ports["R1"]
    cutout = [
        p.y
        for tag, start, end in edges
        if tag == "gr_line" and all(left.x < p.x < right.x for p in (start, end))
        for p in (start, end)
    ]
    if not cutout:
        raise ValueError("Expected a battery cutout between the inner columns")
    # R1 passes inside the mirrored socket drills. R2 crosses over R3.
    route_front_bridge(copper, "R1", left, right, min(cutout) - 2, right.x - 12.5)
    left, right = ports["R2"]
    # Between the crossing and its via, the east lane threads the center drill
    # and contact ring of the R3 row's first east key.
    r3 = rows["R3"]
    ring = r3[len(r3) // 2].column.offset(-3.175, 0)
    if not right.y < ring.y < max(cutout) + 1.2:
        raise ValueError("Expected the R2 lane to pass an R3 contact ring")
    route_front_bridge(copper, "R2", left, right, max(cutout) + 1.2, right.x, ring)

    # R4 stays ahead of the connector and fuse. Place R3 opposite R4
    # across the center of the back-copper column bundle.
    r4_crossing = ports["R4"][0].y - 8.6
    bundle_center = (
        BACK_COLUMN_CROSSING.y + (len(BACK_COLUMN_ORDER) - 1) * BACK_COLUMN_PITCH / 2
    )
    crossings = {"R3": 2 * bundle_center - r4_crossing, "R4": r4_crossing}
    for net, crossing in crossings.items():
        left, right = ports[net]
        entry = (left.x + abs(crossing - left.y), crossing)
        exit_point = (right.x - abs(crossing - right.y), crossing)
        copper.trace(net, BACK, left, entry, exit_point, right)


@dataclass(frozen=True)
class Part:
    footprint: list

    def terminals(self, net: str, *numbers: str) -> list[Vec2]:
        pads = [
            (number, pad.center)
            for number, pad in footprint_pads(self.footprint)
            if number in numbers and pad.net == net
        ]
        if sorted(number for number, _ in pads) != sorted(numbers):
            raise ValueError(
                f"Expected {len(numbers)} {net} pads on {self.footprint[1]}"
            )
        return sorted((center for _, center in pads), key=lambda center: center.x)

    def pad(self, number: str, net: str) -> Vec2:
        return self.terminals(net, number)[0]


def route_mcu_columns(mcu: Part, vias: dict, taps: dict, copper: Copper) -> None:
    # Follow the stagger below the left thumb switches in their local frame.
    thumb_origin = vias["C3", "R4"]
    along_thumbs = (vias["C5", "R4"] - thumb_origin).normalize()
    below_thumbs = along_thumbs.orthogonal()
    slope = along_thumbs.y / along_thumbs.x

    # Leave the west column vias in a straight line outside the module.
    pins = dict(zip(COLUMNS, MCU_COLUMN_PADS, strict=True))
    west_lanes = (39.8, 40.65, 43.0, 43.85, 44.7)
    for net, lane_y in zip(COLUMNS[:5], west_lanes, strict=True):
        pad = mcu.pad(pins[net], net)
        via = Vec2(pad.x, 67.25)
        path = copper.path(net, BACK, pad).to(via).via()
        escape = Vec2(pad.x + 2, lane_y)
        departure = escape + (-2, 2)
        if net in ("C1", "C2"):
            # The two outer columns end in the bottom alpha row.
            target = vias[net, "R3"]
            approach = target + (0, 2.5)
            path.to(departure, escape).jog_to(approach, first="axial").to(target)
        else:
            # Nest the three fan-out lanes so each can turn into its thumb via
            # without crossing the next lane or the existing column links.
            target = vias[net, "R4"]
            inset = 4.4 + 0.85 * (int(net[1:]) - 3)
            peel = target + below_thumbs * inset - along_thumbs * 1.25
            approach = target + below_thumbs * (inset - 1.25)
            shoulder = Vec2(6, lane_y)
            # Intersect the 45° shoulder with the lane parallel to the thumbs.
            x = (peel.y - slope * peel.x - shoulder.y + shoulder.x) / (1 - slope)
            bend = Vec2(x, shoulder.y + x - shoulder.x)
            path.to(departure, escape, shoulder, bend, peel, approach, target)

    # Bring the two banks together between the R3 and R4 bridges.
    for index, net in enumerate(BACK_COLUMN_ORDER):
        pad = mcu.pad(pins[net], net)
        offset = BACK_COLUMN_PITCH * index
        lead = Vec2(5, 42.2 + offset)
        rise = Vec2(17, lead.y)
        around_antenna = net in ("C6", "C7")
        if around_antenna:
            # Turn together below the antenna, then rise outside its east edge.
            lane_offset = (index - 3) * BACK_COLUMN_PITCH
            lower_y = 62.18 + lane_offset
            upright_x = 14.95 + lane_offset
            # Keep the same perpendicular spacing through both 45° bends.
            clip_offset = lane_offset * (2 - math.sqrt(2))
            lower_clip = 1.2 + clip_offset
            upper_clip = 1.2 - clip_offset
            # Clear the battery ground via, then jog above the screw head.
            jog_start = Vec2(8.0 + clip_offset, lower_y)
            jog_end = jog_start + (1.15, -1.15)
            path = [
                Vec2(pad.x, lower_y + 0.6),
                Vec2(pad.x + 0.6, lower_y),
                jog_start,
                jog_end,
                *clipped_bends(
                    (
                        jog_end,
                        Vec2(upright_x, jog_end.y),
                        Vec2(upright_x, rise.y),
                        rise,
                    ),
                    (lower_clip, upper_clip),
                ),
            ]
        else:
            departure = Vec2(pad.x, lead.y + (lead.x - pad.x) / 2)
            path = [departure, lead]
        crossing = BACK_COLUMN_CROSSING + (0, offset)
        east_lane = BACK_COLUMN_EAST_LANE + (0, offset)
        # Center the bundle between the R3 and R4 bridges, then turn all
        # five lanes together to clear the right thumb switches.
        trunk = (rise, crossing, (120, crossing.y), east_lane)
        feed = copper.path(net, BACK, pad).to(*path, *trunk)

        target = vias[net, "R4" if net in taps else "R3"]
        tap = taps.get(net, Vec2(target.x, OUTER_COLUMN_TAP_Y + offset))
        if not around_antenna:
            # Lift the three outer columns together past the C7 thumb switch.
            turn = Vec2(151, east_lane.y)
            exit_lane = Vec2(turn.x + 2 * (turn.y - tap.y), tap.y)
            feed.to(turn, exit_lane)
        feed.to(tap).via()
        if net not in taps:
            feed.to(target)


def route_mcu_rows(mcu: Part, entries: dict[str, Vec2], copper: Copper) -> None:
    # R1 is the outside lane so R2 and R3 can turn off in order.
    pitch = 0.80
    for index, (net, number) in enumerate(zip(ROWS[:3], ("1", "15", "2"), strict=True)):
        pad = mcu.pad(number, net)
        lane_x = -13.12 + index * pitch
        lane_y = 46.65 - index * pitch
        clip = 0.70 + (2 - index) * pitch * (2 - math.sqrt(2))
        target = entries[net]
        corners = (Vec2(pad.x, lane_y), Vec2(lane_x, lane_y), Vec2(lane_x, target.y))
        bends = clipped_bends((pad, *corners, target), (0.60, clip, clip))
        copper.trace(net, BACK, pad, *bends, target)

    # Follow the top and outboard edges of the antenna keepout on back copper.
    # Switch layers below the keepout to cross the rising column pair.
    pad = mcu.pad("16", "R4")
    via = Vec2(14.05, 59.5)
    corners = (Vec2(pad.x, 50.0), Vec2(via.x, 50.0))
    bends = clipped_bends((pad, *corners, via), (0.6, 0.6))
    path = copper.path("R4", BACK, pad).to(*bends, via)
    path.via().jog_to(entries["R4"], first="axial").via()
    # Give the return current a nearby path between the ground pours.
    copper.via("GND", Vec2(16.7, 60.9))


def route_power(mcu: Part, fuse: Part, connector: Part, copper: Copper) -> Vec2:
    raw_source = connector.pad("1", "BAT_RAW")
    raw_fuse = fuse.pad("1", "BAT_RAW")
    bat_source = fuse.pad("2", "BAT+")
    bat_mcu = mcu.pad("28", "BAT+")
    gnd_source = connector.pad("2", "GND")
    gnd_edge = mcu.pad("13", "GND")
    gnd_left = mcu.pad("27", "GND")
    gnd_right = mcu.pad("29", "GND")
    junction = Vec2(gnd_edge.x, gnd_left.y)

    copper.path("BAT_RAW", BACK, raw_fuse, 0.50).jog_to(raw_source, first="axial")

    # Run BAT+ inboard of the antenna on front copper and GND on back.
    # Bring the pair together below the keepout before following the board edge.
    via_x = 3.90
    bat_via = Vec2(via_x, bat_mcu.y - 1.7)
    gnd_via = Vec2(via_x, 61.95)
    fuse_via = bat_source + (0, 2)
    connector_via = gnd_source + (0, 2.3)
    copper.trace("GND", BACK, gnd_edge, junction, gnd_left, width=0.50)
    copper.path("GND", BACK, junction, 0.50).jog_to(gnd_right, first="axial")

    # Two shallow, parallel runs follow the shoulder and clear the thumb sockets.
    for net, source, via, destination, pad, offset, split_x in (
        ("BAT+", bat_mcu, bat_via, fuse_via, bat_source, 0, 84.5),
        ("GND", gnd_right, gnd_via, connector_via, gnd_source, 1.15, 87.5),
    ):
        path = copper.path(net, BACK, source, 0.50).jog_to(via, first="axial").via()
        if net == "BAT+":
            turn = Vec2(via.x, 60.1)
            path.to(turn, turn + (1.08, 1.08))
        start = Vec2(13.15, 67.9 + offset)
        bend = Vec2(29.35, 69.05 + offset)
        split = Vec2(split_x, bend.y + (split_x - bend.x) * 0.165)
        origin = path.at
        # Match the 1:2 diagonals leading into the parallel runs.
        turn = Vec2(origin.x, start.y - (start.x - origin.x) / 2)
        path.to(turn, start, bend, split)
        path.jog_to(destination, first="diagonal").via().to(pad)
    return junction


def route_swd(mcu: Part, probe: Part, copper: Copper) -> None:
    via_x = mcu.pad("24", "SWDIO").x - 1.6
    signals = (("SWDIO", "24", "1"), ("SWDCLK", "25", "2"), ("GND", "27", "3"))
    for net, pin, probe_pin in signals:
        target = probe.pad(probe_pin, net)
        path = copper.path(net, BACK, mcu.pad(pin, net))
        path.jog_to(Vec2(via_x, target.y), first="diagonal").via().to(target)
    source = mcu.pad("12", "3V3")
    path = copper.path("3V3", BACK, source)
    path.to(source + (0, 1.7)).via().jog_to(probe.pad("4", "3V3"), first="diagonal")


def route_reset(mcu: Part, switch: Part, junction: Vec2, copper: Copper) -> None:
    reset_mcu = mcu.pad("26", "RESET")
    # Each terminal number corresponds to two separate pads on the switch.
    reset_left, reset_right = switch.terminals("RESET", "1", "1")
    gnd_switch_left, gnd_switch_right = switch.terminals("GND", "2", "2")

    # Route the pair on front copper, offsetting the 45° bend to maintain
    # the same centerline spacing as on the straight runs.
    width = 0.25
    spacing = 1.15
    bend_offset = spacing * (math.sqrt(2) - 1)
    corner = Vec2(-12.3, -3.15)
    crossing = -9.25
    turn = Vec2(corner.x + corner.y - crossing, crossing)
    approach = Vec2(reset_left.x - 4, crossing)
    reset_via = reset_mcu + (0, -1.8)
    ground_via = Vec2(-6.05, reset_via.y - spacing)
    reset = copper.path("RESET", BACK, reset_mcu, width).to(reset_via).via()
    ground = copper.path("GND", BACK, junction, width)
    ground.jog_to(ground_via, first="diagonal").via()
    reset_points = corner, turn, approach
    ground_points = (
        corner + (spacing, bend_offset),
        turn + (bend_offset, spacing),
        approach + (0, spacing),
    )
    for path, (bend, exit_turn, target) in (
        (reset, reset_points),
        (ground, ground_points),
    ):
        exit_point = Vec2(bend.x, path.at.y - 0.6)
        points = [bend, exit_turn]
        if path is ground:
            # The top-row contact rings reach 0.2 mm below the old drills, so
            # the long rear run drops clear of them and rises back before the
            # via it shares with RESET.
            points += [
                exit_turn + (0.3, -0.3),
                Vec2(target.x - 1.0, target.y - 0.3),
                Vec2(target.x - 0.7, target.y),
            ]
        points.append(target)
        path.jog_to(exit_point, first="axial").to(*points).via()

    # Pass between the rear locating hole and the center mounting hole.
    ground_branch = gnd_switch_left + (0, 1.50)
    ground.jog_to(ground_branch, first="diagonal")
    ground_right = (gnd_switch_right.x, ground_branch.y)
    copper.trace(
        "GND",
        BACK,
        gnd_switch_left,
        ground_branch,
        ground_right,
        gnd_switch_right,
        width=width,
    )
    # Pass between the alignment holes, outside the ground pads' 0.50 mm clearance.
    reset_entry = Vec2(reset_left.x, gnd_switch_left.y - 1.16)
    reset.jog_to(reset_entry, first="diagonal")
    reset.to((reset_right.x, reset_entry.y), reset_right)
    copper.trace("RESET", BACK, reset_entry, reset_left, width=width)


def edge_cuts(board: list) -> Iterator[OutlineEdge]:
    for tag in ("gr_line", "gr_arc"):
        for edge in children(board, tag):
            if str(next(children(edge, "layer"))[1]) != "Edge.Cuts":
                continue
            start = Vec2(next(children(edge, "start"))[1:])
            end = Vec2(next(children(edge, "end"))[1:])
            yield tag, start, end


def add_rear_screw_keepouts(board: list, copper: Copper) -> None:
    # Even the flat sides of the polygon clear each 2.25 mm head by 0.30 mm.
    radius = 2.57
    for reference in ("H4", "H6"):
        screw = next(
            footprint
            for footprint in children(board, "footprint")
            if footprint[1] == "Mounting_Hole"
            and any(
                field[1:3] == [Symbol("reference"), reference]
                for field in children(footprint, "fp_text")
            )
        )
        _, x, y, *_ = next(children(screw, "at"))
        outline = " ".join(
            f"(xy {x + radius * math.cos(angle):.6f} "
            f"{y + radius * math.sin(angle):.6f})"
            for angle in (math.tau * index / 32 for index in range(32))
        )
        copper.entries.append(
            '(zone (net 0) (net_name "") (layers "F.Cu" "B.Cu") '
            f'(name "Screw head {reference}") (hatch edge 0.5) '
            "(keepout (tracks not_allowed) (vias not_allowed) (pads allowed) "
            "(copperpour not_allowed) (footprints allowed)) "
            f"(polygon (pts {outline})))"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Unrouted Ergogen .kicad_pcb")
    parser.add_argument("output", type=Path, help="Destination .kicad_pcb")
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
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
        rows = {net: [] for net in ROWS}
        columns = {net: [] for net in COLUMNS}
        ordered = sorted(keys, key=lambda key: (key.cathode.net, key.cathode.center.x))
        for key in ordered:
            rows[key.cathode.net].append(key)
            columns[key.column.net].append(key)
        vias = {(key.column.net, key.cathode.net): key.column_via for key in keys}
        # Drop the first alpha cathode to the second switch's horizontal run.
        entries = {net: row_junction(row[0]) for net, row in rows.items()}
        for net in ROWS[:3]:
            entries[net] = Vec2(entries[net].x, row_junction(rows[net][1]).y)
        thumb_taps = {
            net: Vec2(vias[net, "R4"].x, y) for net, y in RIGHT_COLUMN_TAP_Y.items()
        }
        edges = list(edge_cuts(board))
        copper = Copper(board)
        route_columns(keys, columns, thumb_taps, copper)
        route_rows(edges, rows, entries, copper)
        footprints = {fp[1]: Part(fp) for fp in children(board, "footprint")}
        mcu = footprints[MCU]
        route_mcu_columns(mcu, vias, thumb_taps, copper)
        route_mcu_rows(mcu, entries, copper)
        fuse = footprints["Fuse_1206_3216Metric"]
        connector = footprints["JST_S2B-PH-SM4-TB"]
        junction = route_power(mcu, fuse, connector, copper)
        route_reset(mcu, footprints["Panasonic_EVQPUC02K"], junction, copper)
        route_swd(mcu, footprints["SWD_Probe"], copper)
        add_rear_screw_keepouts(board, copper)
        # KiCad clips the ground pours to the outline and cutouts.
        xs, ys = zip(*(point for _, start, end in edges for point in (start, end)))
        left, right = min(xs) - 2, max(xs) + 2
        top, bottom = min(ys) - 2, max(ys) + 2
        corners = (left, top), (right, top), (right, bottom), (left, bottom)
        pour = " ".join(f"(xy {x:.6f} {y:.6f})" for x, y in corners)
        for layer in (FRONT, BACK):
            copper.entries.append(
                f'(zone (net {copper.net_ids["GND"]}) (net_name "GND") '
                f'(layer "{layer}") (name "GND plane {layer}") (hatch edge 0.5) '
                "(connect_pads (clearance 0.5)) (min_thickness 0.25) "
                "(fill yes (thermal_gap 0.5) (thermal_bridge_width 0.35) "
                f"(island_removal_mode 0)) (polygon (pts {pour})))"
            )
    except (KeyError, StopIteration, ValueError) as exc:
        parser.error(str(exc) or "Incomplete footprint or outline data")
    # Append tracks and vias to leave the generated footprints and outline intact.
    routed = "\n  ".join(copper.entries)
    args.output.write_text(f"{text[:closing]}\n  {routed}\n)\n")


if __name__ == "__main__":
    main()
