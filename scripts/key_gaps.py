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

minimum_clearance = 0.45  # mm
nearby_clearance = 2.0  # mm
# Compare cap edges for every pair, including corner-to-corner neighbors.
gaps = sorted(
    (a.distance(b), left, right)
    for (left, a), (right, b) in combinations(caps.items(), 2)
)
if not gaps:
    raise SystemExit("Expected at least two keycaps")
minimum, left, right = gaps[0]
print(f"MBK minimum gap across {len(gaps)} pairs: {minimum:.2f} mm ({left}, {right})")
if minimum < minimum_clearance:
    raise SystemExit(f"MBK gap below {minimum_clearance:.2f} mm: {left} and {right}")

nearby = [gap for gap, _, _ in gaps if gap < nearby_clearance]
if nearby:
    print(
        f"MBK gaps below {nearby_clearance:.1f} mm ({len(nearby)} pairs): "
        f"mean {mean(nearby):.2f} mm, median {median(nearby):.2f} mm"
    )
