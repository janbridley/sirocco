"""Route the four-by-ten switch matrix on Malice's generated KiCad board."""

import argparse
import math
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

from ezdxf.math import Vec2
from sexpdata import Symbol, loads

FRONT = "F.Cu"
BACK = "B.Cu"
ROWS = ("R1", "R2", "R3", "R4")
COLUMNS = tuple(f"C{i}" for i in range(1, 11))
THUMB_COLUMNS = {"C3", "C4", "C5", "C6", "C7", "C8"}


@dataclass(frozen=True)
class Pad:
    center: Vec2
    rotation: float  # KiCad angle, in degrees
    net: str

    def offset(self, x: float, y: float) -> Vec2:
        """Locate a point in the pad's frame, with board Y increasing down."""
        return self.center + Vec2(x, y).rotate_deg(-self.rotation)


@dataclass(frozen=True)
class Key:
    column: Pad
    contact: Pad
    anode: Pad
    cathode: Pad

    @property
    def column_via(self) -> Vec2:
        return self.column.offset(0, 1.9)


def children(node: list, name: str):
    tag = Symbol(name)
    return (part for part in node if isinstance(part, list) and part and part[0] == tag)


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
        _, x, y, *angle = next(children(footprint, "at"))
        origin = Vec2(x, y)
        rotation = angle[0] if angle else 0
        pads = {}
        for pad in children(footprint, "pad"):
            if pad[1] not in ("1", "2"):
                continue
            _, dx, dy, *pad_angle = next(children(pad, "at"))
            _, _, net = next(children(pad, "net"))
            # Footprint `at` rotates the pad center. The exported pad
            # angle already includes footprint rotation.
            center = origin + Vec2(dx, dy).rotate_deg(-rotation)
            pads[pad[1]] = Pad(center, pad_angle[0] if pad_angle else 0, net)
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

    def trace(self, net: str, layer: str, *points: Vec2) -> None:
        coordinates = (f"{point.x:.6f} {point.y:.6f}" for point in points)
        for start, end in pairwise(coordinates):
            if start != end:
                self.entries.append(
                    f"(segment (start {start}) (end {end}) "
                    f'(width 0.20) (layer "{layer}") (net {self.net_ids[net]}))'
                )

    def via(self, net: str, at: Vec2) -> None:
        self.entries.append(
            f"(via (at {at.x:.6f} {at.y:.6f}) (size 0.55) (drill 0.30) "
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
        # The first bend clears the contact drill. The last segment
        # approaches the anode along the diode's long axis.
        copper.trace(
            key.contact.net,
            BACK,
            key.contact.center,
            key.contact.offset(1.5, 1.5),
            key.anode.offset(2.3, 0),
            key.anode.center,
        )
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
            copper.trace(
                net, FRONT, start, jog(start, end, axial_first=end.x < start.x), end
            )


def route_row_halves(cathodes: list[Pad], copper: Copper) -> tuple[Pad, Pad]:
    """Route both halves and return their inner pads for the center bridge."""
    middle = len(cathodes) // 2
    net = cathodes[0].net
    for half in (cathodes[:middle], cathodes[middle:]):
        exits = []
        for pad in half:
            exit_point = pad.offset(-1.1, 0)
            copper.trace(net, BACK, pad.center, exit_point)
            exits.append(exit_point)
        for start, end in pairwise(exits):
            copper.trace(
                net, BACK, start, jog(start, end, axial_first=start.y < end.y), end
            )
    return cathodes[middle - 1], cathodes[middle]


def route_front_bridge(
    copper: Copper,
    pads: tuple[Pad, Pad],
    vias: tuple[Vec2, Vec2],
    crossing: float,
    right_lane: float,
) -> None:
    """Cross the cutout on front copper with clipped right-angle bends."""
    net = pads[0].net
    for pad, via in zip(pads, vias, strict=True):
        copper.trace(
            net, BACK, pad.center, jog(pad.center, via, axial_first=False), via
        )
        copper.via(net, via)

    left, right = vias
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
    inner_pads = {}
    for net in ROWS:
        cathodes = sorted(
            (key.cathode for key in keys if key.cathode.net == net),
            key=lambda pad: pad.center.x,
        )
        inner_pads[net] = route_row_halves(cathodes, copper)

    # The battery opening is the Edge.Cuts contour wholly between the inner
    # alpha keys. The outer outline spans past those keys.
    left, right = inner_pads["R1"]
    cutout = []
    for edge in children(board, "gr_line"):
        if str(next(children(edge, "layer"))[1]) != "Edge.Cuts":
            continue
        start, end = (Vec2(next(children(edge, tag))[1:]) for tag in ("start", "end"))
        if all(left.center.x < p.x < right.center.x for p in (start, end)):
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
        (left, right),
        (left.center + (4.5, 1.5), right.center + (-3.5, 1.5)),
        crossing=top - 2.0,
        right_lane=right.center.x - 16,
    )
    left, right = inner_pads["R2"]
    left_via, right_via = left.center + (5.6, 1.5), right.center + (-5.15, 1.5)
    route_front_bridge(
        copper, (left, right), (left_via, right_via), bottom + 1.2, right_via.x
    )

    # R3 clears the opening on back copper. R4 runs ahead of the battery
    # connector and fuse, in the space between the bottom and thumb rows.
    for net, crossing in (
        ("R3", bottom + 3.5),
        ("R4", inner_pads["R4"][0].center.y - 8.6),
    ):
        left, right = (pad.center for pad in inner_pads[net])
        copper.trace(
            net,
            BACK,
            left,
            Vec2(left.x + abs(crossing - left.y), crossing),
            Vec2(right.x - abs(crossing - right.y), crossing),
            right,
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
    board = loads(text, nil=None, true=None)
    if board[0] != Symbol("kicad_pcb") or any(
        next(children(board, tag), None) for tag in ("segment", "arc", "via")
    ):
        parser.error("Input must be an unrouted KiCad board")
    try:
        keys = read_keys(board)
        copper = Copper(board)
        route_contacts(keys, copper)
        route_columns(keys, copper)
        route_rows(board, keys, copper)
    except (StopIteration, ValueError) as exc:
        parser.error(str(exc) or "Incomplete footprint or outline data")
    # Append tracks and vias to leave the generated footprints and outline intact.
    args.output.write_text(text[:-1] + "\n  " + "\n  ".join(copper.entries) + "\n)\n")


if __name__ == "__main__":
    main()
