"""Generate the ergogen footprint for the Sirocco logo from its SVG source.

The wordmark in doc/static/sirocco-logo.svg is composited exactly as rendered, scaled to
6 mm of ink height and emitted as solid front-silkscreen polygons.

KiCad exempts graphics that share a footprint from silkscreen clearance checks,
so the filled area is emitted as one constrained Delaunay triangulation inside a
board_only footprint.

Usage: logo_footprint.py SVG OUT.js
"""

import sys
from pathlib import Path

import numpy as np
from shapely import constrained_delaunay_triangles
from shapely.geometry import LineString, Polygon
from shapely.ops import polygonize, unary_union
from svgelements import SVG, Close, Color, Move
from svgelements import Path as SvgPath

FLATNESS = 0.05  # SVG units; the logo is ~629 units tall, so ~0.0005 mm
SIMPLIFY_MM = 0.002
PROBES = np.linspace(0, 1, 17)


def flatten(segment) -> np.ndarray:
    """Sample a segment finely enough to stay within FLATNESS of its chords.

    Halving the parameter step quarters a Bézier's chord deviation, so about
    sqrt(deviation / FLATNESS) steps suffice, with a margin for the probe spacing.
    """
    probe = segment.npoint(PROBES)
    offsets = probe - probe[0]
    chord = probe[-1] - probe[0]
    length = np.hypot(*chord)
    if length < 1e-9:
        deviation = np.hypot(*offsets.T).max()
    else:
        deviation = np.abs(offsets @ (np.array([-chord[1], chord[0]]) / length)).max()
    steps = max(1, int(np.ceil(np.sqrt(deviation / FLATNESS) * 1.5)))
    return segment.npoint(np.linspace(0, 1, steps + 1))


def subpath_rings(path: SvgPath) -> list[np.ndarray]:
    """Flatten each subpath of a parsed Path into one closed ring."""
    rings = []
    for sub in path.as_subpaths():
        # Subpath iterators lack __iter__, which inlined comprehensions reject.
        parts = [flatten(s) for s in list(sub) if not isinstance(s, (Move, Close))]
        if parts:
            ring = np.vstack(parts)
            if not np.allclose(ring[0], ring[-1]):
                ring = np.vstack([ring, ring[:1]])
            rings.append(ring)
    return rings


def fill_region(rings: list[np.ndarray], rule: str):
    """Repair rings into oriented polygons, then fill with nonzero or evenodd."""
    polygons = []
    for ring in rings:
        x, y = ring[:, 0], ring[:, 1]
        area = np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y) / 2
        polygon = Polygon(ring)
        if not polygon.is_valid:
            polygon = polygon.buffer(0)
        if not polygon.is_empty and area:
            polygons.append((polygon, 1.0 if area > 0 else -1.0))
    boundaries = unary_union(
        [p.exterior for p, _ in polygons]
        + [i for p, _ in polygons for i in p.interiors]
    )
    kept = []
    for face in polygonize(boundaries):
        probe = face.representative_point()
        signs = [sign for polygon, sign in polygons if polygon.contains(probe)]
        filled = sum(signs) % 2 if rule == "evenodd" else sum(signs)
        if filled:
            kept.append(face)
    return unary_union(kept)


def stroke_band(rings: list[np.ndarray], width: float):
    return unary_union([LineString(ring) for ring in rings]).buffer(
        width / 2, cap_style="flat", join_style="mitre"
    )


def is_paint(color) -> bool:
    """SVG paints are Color objects; unpainted is a Color sentinel or None."""
    return color is not None and str(color).lower() != "none"


def blend(canvas, region, erase=False):
    """Painter's-order union, or difference for a white knockout fill."""
    if region.is_empty:
        return canvas
    if canvas is None:
        return region
    return canvas.difference(region) if erase else canvas.union(region)


def composite(svg_path: Path):
    """Reproduce the SVG's painter's-order rendering as one black region."""
    canvas = None
    for element in SVG.parse(svg_path).elements():
        if not isinstance(element, SvgPath) or not len(element):
            continue
        rings = subpath_rings(element)
        if is_paint(element.fill):
            rule = str(element.values.get("fill-rule", "nonzero"))
            canvas = blend(
                canvas, fill_region(rings, rule), element.fill == Color("#ffffff")
            )
        # SVG paints the fill first, then the stroke on top of it.
        if is_paint(element.stroke) and element.stroke_width:
            canvas = blend(canvas, stroke_band(rings, element.stroke_width))
    if canvas is None:
        msg = f"no filled paths found in {svg_path}"
        raise SystemExit(msg)
    return canvas


def emit(region) -> str:
    minx, miny, maxx, maxy = region.bounds
    scale = 6.0 / (maxy - miny)
    center = np.array([(minx + maxx) / 2, (miny + maxy) / 2])
    simplified = region.simplify(SIMPLIFY_MM / scale, preserve_topology=True)
    triangles = [
        np.asarray(t.exterior.coords)[:-1]
        for t in constrained_delaunay_triangles(simplified).geoms
    ]
    print(f"logo: {(maxx - minx) * scale:.2f} x 6.00 mm, {len(triangles)} polygons")
    polys = [
        f"(fp_poly (pts {' '.join(f'(xy {x} {y})' for x, y in np.round((t - center) * scale, 3))})"
        ' (stroke (width 0) (type solid)) (fill solid) (layer "F.SilkS"))'
        for t in triangles
    ]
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
    svg, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.write_text(emit(composite(svg)))


if __name__ == "__main__":
    main()
