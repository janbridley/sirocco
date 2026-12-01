// Pad dimensions and numbers from Seeed's XIAO-nRF52840-Plus-SMD drawing.
// Rotate the supplier's +X USB axis into this footprint's -Y axis.
const castellatedPads = [
  ...[7.62, 5.08, 2.54, 0, -2.54, -5.08, -7.62].map(x => [x, -8.255]),
  ...[-7.62, -5.08, -2.54, 0, 2.54, 5.08, 7.62].map(x => [x, 8.255]),
];
const plusPads = [
  ...[6.35, 3.81, 1.27, -1.27, -3.81, -6.35].map(x => [x, -8.655]),
  ...[-6.35, -3.81, -1.27].map(x => [x, 8.655]),
];
const bottomPads = [
  [8.5725, -1.27],
  [8.5725, 1.27],
  [6.0325, -1.27],
  [6.0325, 1.27],
];
const netDefaults = { 13: "GND", 26: "RESET", 27: "GND", 28: "BAT+", 29: "GND" };

module.exports = {
  params: {
    designator: { type: "string", value: "U" },
    ...Object.fromEntries(Array.from({ length: 29 }, (_, i) => {
      const number = i + 1;
      return [`P${number}`, { type: "net", value: netDefaults[number] || "" }];
    })),
  },
  body: p => {
    const pad = (number, x, y, angle, width, height, shape, options = "") => `
      (pad "${number}" smd ${shape} (at ${y} ${-x} ${p.r + angle})
        (size ${width} ${height}) (layers "F.Cu" "F.Paste" "F.Mask")
        ${options} ${p[`P${number}`].name ? p[`P${number}`] : ""})`;
    const radius = "(roundrect_rratio 0.1)";
    const chamfer = `${radius} (chamfer_ratio 0.35) (chamfer top_left bottom_left)`;
    // Keep the supplier's centers and lengths. Narrow the 0.95 mm edge lands
    // to leave 0.41 mm between the interleaved pads on a 1.27 mm pitch.
    const edgePadWidth = 0.86;
    // Center Seeed's STEP castellation grid on the footprint's land grid.
    const modelOffset = "6.1114 -1.7407 0.25";
    return `
      (footprint "XIAO_nRF52840_Plus_SMD" (layer "F.Cu") ${p.at}
        (fp_text reference "${p.ref}" (at 0 0) (layer "F.Fab") ${p.ref_hide}
          (effects (font (size 1 1) (thickness 0.15))))
        (property "LCSC" "C9900282874" (at 0 0) (layer "F.Fab")
          (hide yes) (effects (font (size 0.6 0.6) (thickness 0.1))))
        (attr smd)
        (fp_rect (start -8.9 -10.55) (end 8.9 10.4)
          (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab"))
        (fp_rect (start -3.81 -12.065) (end 3.81 -5.715)
          (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab"))
        ${
      castellatedPads.map(([x, y], i) =>
        pad(i + 1, x, y, 0, 2.032, edgePadWidth, "roundrect", radius)
      ).join("\n")
    }
        ${
      plusPads.map(([x, y], i) =>
        pad(i + 15, x, y, y < 0 ? 180 : 0, 1.232, edgePadWidth, "roundrect", chamfer)
      ).join("\n")
    }
        ${
      bottomPads.map(([x, y], i) => pad(i + 24, x, y, 0, 1.7, 1.7, "circle")).join("\n")
    }
        ${pad(28, -5.517823, -0.993988, 90, 2.5, 1.1, "roundrect", radius)}
        ${pad(29, -5.517823, 1.006012, 90, 2.5, 1.1, "roundrect", radius)}
        (zone (net 0) (net_name "") (layers "F.Cu" "B.Cu")
          (name "XIAO antenna")
          (hatch edge 0.5)
          (connect_pads (clearance 0))
          (min_thickness 0.25)
          (keepout (tracks not_allowed) (vias not_allowed) (pads not_allowed)
            (copperpour not_allowed) (footprints allowed))
          (polygon (pts (xy ${p.eaxy(-6.3, 7.8)}) (xy ${p.eaxy(2.7, 7.8)})
                        (xy ${p.eaxy(2.7, 12.5)}) (xy ${p.eaxy(-6.3, 12.5)}))))
        (model "\${KIPRJMOD}/XIAO-nRF52840.step"
          (offset (xyz ${modelOffset})) (scale (xyz 1 1 1)) (rotate (xyz -90 0 -90)))
      )`;
  },
};
