"""Convert KiCad placement CSV to JLCPCB CPL format."""

import csv
import sys
from pathlib import Path

ROTATION_OFFSETS = {
    # The catalog actuator points right at zero degrees. Sirocco faces it forward.
    ("Panasonic_EVQPUC02K", "C79174"): 90,
    # The catalog model swaps the six- and three-contact rows at KiCad's angle.
    ("XIAO_nRF52840_Plus_SMD", "C48405120"): 180,
}

# After rotation the castellation rows are about 0.50 mm left of the carrier
# lands. The bottom-side view mirrors CPL X.
BOTTOM_X_OFFSETS_MM = {
    ("XIAO_nRF52840_Plus_SMD", "C48405120"): -0.50,
}

# On the bottom, JLCDFM interprets the matrix splay in the opposite direction.
# Reflect the angle around each footprint's unsplayed KiCad orientation.
MATRIX_BASE_ANGLES = {
    ("D_SOD-123", "C81598"): 90,
    ("CPG135001S30_Choc_V1", "C5333465"): 0,
}


def export_cpl(positions: Path, bom: Path, output: Path) -> None:
    with bom.open(newline="", encoding="utf-8") as file:
        packages = {
            ref: (row["Footprint"], row["LCSC Part #"])
            for row in csv.DictReader(file)
            for ref in row["Designator"].split(",")
        }
    with positions.open(newline="", encoding="utf-8") as file:
        rows = [row for row in csv.DictReader(file) if row["Ref"] in packages]

    exported = {row["Ref"] for row in rows}
    if missing := packages.keys() - exported:
        raise SystemExit(f"Missing KiCad placements for: {', '.join(sorted(missing))}")
    if len(exported) != len(rows):
        raise SystemExit("KiCad placement export contains duplicate designators")

    bottom_packages = MATRIX_BASE_ANGLES.keys() | BOTTOM_X_OFFSETS_MM.keys()
    known_packages = ROTATION_OFFSETS.keys() | bottom_packages
    for row in rows:
        reference = row["Ref"]
        footprint, part = package = packages[reference]
        if package not in known_packages and any(
            footprint == expected_footprint or part == expected_part
            for expected_footprint, expected_part in known_packages
        ):
            raise SystemExit(
                f"No CPL placement rule for {reference}: {footprint} ({part})"
            )
        if package in bottom_packages and row["Side"].lower() != "bottom":
            raise SystemExit(f"CPL placement for {reference} must be on the bottom")
    if missing := known_packages.difference(packages.values()):
        descriptions = ", ".join(
            f"{footprint} ({part})" for footprint, part in sorted(missing)
        )
        raise SystemExit(f"Missing expected parts from CPL: {descriptions}")

    with output.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for row in rows:
            package = packages[row["Ref"]]
            side = row["Side"].lower()
            x = row["PosX"]
            if x_offset := BOTTOM_X_OFFSETS_MM.get(package):
                x = f"{float(x) + x_offset:.6f}"
            rotation = row["Rot"]
            offset = ROTATION_OFFSETS.get(package, 0)
            if side == "bottom" and package in MATRIX_BASE_ANGLES:
                angle = 2 * MATRIX_BASE_ANGLES[package] - float(rotation)
                rotation = f"{(angle + offset) % 360:.6f}"
            elif offset:
                rotation = f"{(float(rotation) + offset) % 360:.6f}"
            writer.writerow(
                [
                    row["Ref"],
                    x,
                    row["PosY"],
                    row["Side"].capitalize(),
                    rotation,
                ]
            )


if __name__ == "__main__":
    export_cpl(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
