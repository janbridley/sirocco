"""Convert KiCad placement CSV to JLCPCB CPL format."""

import csv
import sys
from pathlib import Path

# C79174's EasyEDA footprint has the actuator on the right at zero degrees.
# Malice's reset actuator faces the front edge in the bottom-side view.
ROTATION_OFFSETS = {("Panasonic_EVQPUC02K", "C79174"): 90}


def export_cpl(positions: Path, bom: Path, output: Path) -> None:
    with bom.open(newline="", encoding="utf-8") as file:
        offsets = {
            ref: ROTATION_OFFSETS.get((row["Footprint"], row["LCSC Part #"]), 0)
            for row in csv.DictReader(file)
            for ref in row["Designator"].split(",")
        }
    with positions.open(newline="", encoding="utf-8") as file:
        rows = [row for row in csv.DictReader(file) if row["Ref"] in offsets]

    exported = {row["Ref"] for row in rows}
    if missing := offsets.keys() - exported:
        raise SystemExit(f"Missing KiCad placements for: {', '.join(sorted(missing))}")
    if len(exported) != len(rows):
        raise SystemExit("KiCad placement export contains duplicate designators")

    with output.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for row in rows:
            rotation = row["Rot"]
            if offset := offsets[row["Ref"]]:
                rotation = f"{(float(rotation) + offset) % 360:.6f}"
            writer.writerow(
                [
                    row["Ref"],
                    row["PosX"],
                    row["PosY"],
                    row["Side"].capitalize(),
                    rotation,
                ]
            )


if __name__ == "__main__":
    export_cpl(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
