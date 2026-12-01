"""Export a JLCPCB BOM from the generated KiCad PCB."""

import csv
import sys
from collections import defaultdict
from pathlib import Path

from route_matrix import children
from sexpdata import loads


def export_bom(board_path: Path, output: Path) -> None:
    board = loads(board_path.read_text(), nil=None, true=None, false=None)
    groups = defaultdict(list)
    missing_parts = []
    for footprint in children(board, "footprint"):
        attributes = {
            str(flag) for attr in children(footprint, "attr") for flag in attr[1:]
        }
        if attributes & {"exclude_from_bom", "dnp"}:
            continue
        fields = {str(text[1]): text[2] for text in children(footprint, "fp_text")}
        fields.update(
            {prop[1].lower(): prop[2] for prop in children(footprint, "property")}
        )
        reference = fields["reference"]
        package = footprint[1]
        part = fields.get("lcsc", "")
        groups[fields.get("value") or package, package, part].append(reference)
        if not part:
            missing_parts.append(reference)

    with output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(
            ["Comment", "Designator", "Footprint", "LCSC Part #", "Quantity"]
        )
        for (value, package, part), references in sorted(groups.items()):
            writer.writerow(
                [value, ",".join(references), package, part, len(references)]
            )
    if missing_parts:
        print(f"BOM entries without LCSC part numbers: {', '.join(missing_parts)}")


if __name__ == "__main__":
    export_bom(Path(sys.argv[1]), Path(sys.argv[2]))
