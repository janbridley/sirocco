"""Convert KiCad placement CSV to JLCPCB CPL format."""

import csv
import sys
from pathlib import Path


def export_cpl(positions: Path, bom: Path, output: Path) -> None:
    with bom.open(newline="", encoding="utf-8") as file:
        designators = {
            ref for row in csv.DictReader(file) for ref in row["Designator"].split(",")
        }
    with positions.open(newline="", encoding="utf-8") as file:
        rows = [row for row in csv.DictReader(file) if row["Ref"] in designators]

    exported = {row["Ref"] for row in rows}
    if missing := designators - exported:
        raise SystemExit(f"Missing KiCad placements for: {', '.join(sorted(missing))}")
    if len(exported) != len(rows):
        raise SystemExit("KiCad placement export contains duplicate designators")

    with output.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for row in rows:
            writer.writerow(
                [
                    row["Ref"],
                    row["PosX"],
                    row["PosY"],
                    row["Side"].capitalize(),
                    row["Rot"],
                ]
            )


if __name__ == "__main__":
    export_cpl(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
