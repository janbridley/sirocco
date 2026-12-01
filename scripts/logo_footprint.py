"""Generate the ergogen footprint for the Sirocco logo from its SVG source.

The wordmark in doc/static/sirocco-logo.svg is composited exactly as rendered, scaled to
the requested ink height, and emitted as solid front-silkscreen polygons.

Usage: logo_footprint.py SVG OUT.js [--height MM]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from shapely import constrained_delaunay_triangles
from shapely.geometry import LineString, Polygon
from shapely.ops import polygonize, unary_union
from svgelements import SVG, Close, Color, Move
from svgelements import Path as SvgPath

FLATNESS = 0.05  # SVG units; the logo is ~629 units tall, so ~0.0005 mm
SIMPLIFY_MM = 0.002
MAX_DEPTH = 18


def flatten_segment(segment, t0=0.0, t1=1.0, depth=0) -> list[np.ndarray]:
    """Adaptively sample any path segment until it lies within FLATNESS."""

    def point(t):
        p = segment.point(t)
        return np.array([p.x, p.y])

    def deviation(t):
        p0, p1 = point(t0), point(t1)
        chord = p1 - p0
        length = np.hypot(*chord)
        if length < 1e-9:
            return np.hypot(*(point(t) - p0))
        normal = np.array([-chord[1], chord[0]]) / length
        return abs((point(t) - p0) @ normal)

    span = t1 - t0
    if (
        depth >= MAX_DEPTH
        or max(deviation(t0 + span * f) for f in (0.25, 0.5, 0.75)) < FLATNESS
    ):
        return [point(t0), point(t1)]
    mid = t0 + span / 2
    left = flatten_segment(segment, t0, mid, depth + 1)
    right = flatten_segment(segment, mid, t1, depth + 1)
    return left[:-1] + right


def subpath_rings(path: SvgPath) -> list[np.ndarray]:
    """Split a parsed Path into closed rings of flattened points."""
    rings: list[np.ndarray] = []
    current: list[np.ndarray] = []

    def close():
        nonlocal current
        if len(current) > 2:
            rings.append(np.array(current))
        current = []

    for segment in path:
        if isinstance(segment, Move):
            close()
        elif isinstance(segment, Close):
            if current:
                current.append(current[0])
            close()
        else:
            points = flatten_segment(segment)
            if current and np.allclose(current[-1], points[0]):
                current.extend(points[1:])
            else:
                current.extend(points)
    close()
    return rings


def oriented_polygons(rings: list[np.ndarray]):
    """Repair each ring into a valid polygon, keeping its raw winding sign."""
    polygons = []
    for ring in rings:
        if len(ring) < 3:
            continue
        x, y = ring[:, 0], ring[:, 1]
        area = 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)
        polygon = Polygon(ring)
        if not polygon.is_valid:
            polygon = polygon.buffer(0)
        if polygon.is_empty or area == 0:
            continue
        polygons.append((polygon, 1.0 if area > 0 else -1.0))
    return polygons


def fill_region(rings: list[np.ndarray], rule: str):
    """Fill oriented rings with SVG's nonzero or evenodd rule."""
    polygons = oriented_polygons(rings)
    boundaries = unary_union(
        [polygon.exterior for polygon, _ in polygons]
        + [ring for polygon, _ in polygons for ring in polygon.interiors]
    )
    kept = []
    for face in polygonize(boundaries):
        probe = face.representative_point()
        containing = [sign for polygon, sign in polygons if polygon.contains(probe)]
        filled = len(containing) % 2 == 1 if rule == "evenodd" else sum(containing) != 0
        if filled:
            kept.append(face)
    return unary_union(kept)


def stroke_band(rings: list[np.ndarray], width: float):
    lines = unary_union([LineString(ring) for ring in rings])
    return lines.buffer(width / 2, cap_style="flat", join_style="mitre")


def is_paint(color) -> bool:
    """SVG paints are Color objects; unpainted is a Color sentinel or None."""
    return color is not None and str(color).lower() != "none"


def composite(svg_path: Path):
    """Reproduce the SVG's painter's-order rendering as one black region."""
    canvas = None
    svg = SVG.parse(svg_path)
    for element in svg.elements():
        if not isinstance(element, SvgPath) or not len(element):
            continue
        rings = subpath_rings(element)
        rule = str(element.values.get("fill-rule", "nonzero")).lower()
        # SVG paints the fill first, then the stroke on top of it.
        if is_paint(element.fill):
            fill = fill_region(rings, rule)
            if not fill.is_empty:
                if canvas is None:
                    canvas = fill
                elif element.fill == Color("#ffffff"):
                    canvas = canvas.difference(fill)
                else:
                    canvas = canvas.union(fill)
        if is_paint(element.stroke) and element.stroke_width:
            band = stroke_band(rings, element.stroke_width)
            if not band.is_empty:
                canvas = band if canvas is None else canvas.union(band)
    if canvas is None:
        msg = f"no filled paths found in {svg_path}"
        raise SystemExit(msg)
    return canvas


def emit(region, height_mm: float) -> str:
    minx, miny, maxx, maxy = region.bounds
    scale = height_mm / (maxy - miny)
    cx, cy = (minx + maxx) / 2, (miny + maxy) / 2

    def to_mm(x, y):
        return round((x - cx) * scale, 3), round((y - cy) * scale, 3)

    simplified = region.simplify(SIMPLIFY_MM / scale, preserve_topology=True)
    triangles = constrained_delaunay_triangles(simplified)
    polys = []
    for triangle in triangles.geoms:
        pts = " ".join(
            f"(xy {x} {y})"
            for x, y in (to_mm(x, y) for x, y in triangle.exterior.coords[:-1])
        )
        polys.append(
            f'(fp_poly (pts {pts}) (stroke (width 0) (type solid)) (fill solid) (layer "F.SilkS"))'
        )
    width_mm = (maxx - minx) * scale
    print(f"logo: {width_mm:.2f} x {height_mm:.2f} mm, {len(polys)} polygons")
    return f"""// Generated by scripts/logo_footprint.py from doc/static/sirocco-logo.svg.
module.exports = {{
  params: {{ designator: "LOGO" }},
  body: p => `
    (footprint "Sirocco_Logo" (layer "F.Cu") ${{p.at}}
      (attr board_only exclude_from_pos_files exclude_from_bom)
      (fp_text reference "${{p.ref}}" (at 0 0) (layer "F.Fab") ${{p.ref_hide}}
        (effects (font (size 1 1) (thickness 0.15))))
      {" ".join(polys)}
    )`,
}};
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("svg", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--height", type=float, default=6.0, help="ink height in mm")
    args = parser.parse_args()
    args.out.write_text(emit(composite(args.svg), args.height))


if __name__ == "__main__":
    main()
