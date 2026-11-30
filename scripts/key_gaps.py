from itertools import combinations
from pathlib import Path
from statistics import mean, median

import yaml
from shapely.affinity import rotate, translate
from shapely.geometry import box

directory = Path("build/ergogen/points")
units = yaml.safe_load((directory / "units.yaml").read_text())
points = yaml.safe_load((directory / "points.yaml").read_text())
caps = {}
for name, point in points.items():
    if point["meta"].get("row_net") not in {"R1", "R2", "R3", "R4"}:
        continue
    half_width = (units["mbk_width"] + point["meta"]["width"] - units["cx"]) / 2
    half_height = units["mbk_height"] / 2
    cap = box(-half_width, -half_height, half_width, half_height)
    caps[name] = translate(rotate(cap, point["r"]), point["x"], point["y"])

# Measure neighbors within 1.25u center-to-center, including the wider thumb spacing.
gaps = sorted(
    (a.distance(b), left, right)
    for (left, a), (right, b) in combinations(caps.items(), 2)
    if a.centroid.distance(b.centroid) <= 1.25 * units["u"]
)
if not gaps:
    raise SystemExit("No adjacent keycaps found")
minimum, left, right = gaps[0]
distances = [gap for gap, _, _ in gaps]
print(
    f"MBK gaps ({len(gaps)} pairs): mean {mean(distances):.2f}, "
    f"median {median(distances):.2f}, min {minimum:.2f} mm ({left}, {right})"
)
if minimum < 1e-9:
    raise SystemExit("Adjacent keycaps touch or overlap")
