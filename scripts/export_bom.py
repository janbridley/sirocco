"""Export a JLCPCB BOM from the generated KiCad PCB."""

import csv
import sys
from collections import defaultdict
from pathlib import Path

from kicad_sexp import children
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
        package = footprint[1]
        texts = {str(text[1]): text[2] for text in children(footprint, "fp_text")}
        properties = {
            prop[1].lower(): prop[2] for prop in children(footprint, "property")
        }
        legacy_reference = texts.get("reference")
        property_reference = properties.get("reference")
        if (
            legacy_reference
            and property_reference
            and legacy_reference != property_reference
        ):
            raise SystemExit(
                f"Conflicting references on {package}: "
                f"{legacy_reference!r} and {property_reference!r}"
            )
        reference = legacy_reference or property_reference
        if not reference:
            raise SystemExit(f"Missing reference on {package}")

        part = properties.get("lcsc", texts.get("lcsc", "")).strip()
        if not part:
            missing_parts.append(reference)
        value = properties.get("value", texts.get("value")) or package
        groups[value, package, part].append(reference)

    if missing_parts:
        raise SystemExit(
            f"BOM entries without LCSC part numbers: {', '.join(missing_parts)}"
        )

    with output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(
            ["Comment", "Designator", "Footprint", "LCSC Part #", "Quantity"]
        )
        for (value, package, part), references in sorted(groups.items()):
            writer.writerow(
                [value, ",".join(references), package, part, len(references)]
            )


if __name__ == "__main__":
    export_bom(Path(sys.argv[1]), Path(sys.argv[2]))
