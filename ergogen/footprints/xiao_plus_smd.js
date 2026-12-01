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

module.exports = {
  params: {
    designator: { type: "string", value: "U" },
    ...Object.fromEntries(Array.from({ length: 29 }, (_, i) => {
      const number = i + 1;
      return [`P${number}`, { type: "net", value: "" }];
    })),
  },
  body: p => {
    // Mirror across the USB axis when mounting on the back.
    const pad = (number, x, y, angle, width, height, shape, options = "") => `
      (pad "${number}" smd ${shape} (at ${-y} ${-x} ${p.r + angle})
        (size ${width} ${height}) (layers "B.Cu" "B.Paste" "B.Mask")
        ${options} ${p[`P${number}`].name ? p[`P${number}`] : ""})`;
    const radius = "(roundrect_rratio 0.1)";
    // The GND pads sit on a 1.27 mm pitch with no room for two thermal
    // spokes, so bond them straight to the plane.
    const solid = "(zone_connect 2)";
    const edgePadWidth = 0.95;
    // Turn Seeed's STEP in plane for KiCad's back-side model transform.
    const modelOffset = "-6.1114 1.7407 0.25";
    // Seeed's Plus v1.1 ANT1 body spans local x 0.20 to 3.40 and y 8.61 to 10.21.
    // Chamfer the outboard corner along the front-layer thumb column fan-out.
    // Recess the inboard edge only at the two battery lands.
    const antennaKeepout = [
      [6.55, 6.575],
      [2.025, 6.575],
      [1.75, 6.85],
      [-1.75, 6.85],
      [-2.025, 6.575],
      [-3.60, 6.575],
      [-3.60, 15.60],
      [2.9255, 15.60],
      [6.55, 11.975],
    ];
    // Align the lands to BAT0 and GND0 in Seeed's Plus v1.1 board.
    const batteryPad = (number, y, options = "") =>
      pad(
        number,
        -5.0362,
        y,
        90,
        2.50,
        1.10,
        "roundrect",
        `${radius} ${options}`.trim(),
      );
    // Keep tracks, vias, and both pours at the original setback across the recess.
    const batteryPadClearance = [[2.025, 6.575], [-2.025, 6.575], [-2.025, 6.95], [
      2.025,
      6.95,
    ]];
    return `
      (footprint "XIAO_nRF52840_Plus_SMD" (layer "B.Cu") ${p.at}
        (fp_text reference "${p.ref}" (at 0 0) (layer "B.Fab") ${p.ref_hide}
          (effects (font (size 1 1) (thickness 0.15)) (justify mirror)))
        (property "LCSC" "C48405120" (at 0 0) (layer "B.Fab")
          (hide yes) (effects (font (size 0.6 0.6) (thickness 0.1)) (justify mirror)))
        (attr smd)
        (fp_rect (start -9.55 -12.35) (end 9.55 10.65)
          (stroke (width 0.05) (type solid)) (fill none) (layer "B.CrtYd"))
        (fp_rect (start -8.9 -10.55) (end 8.9 10.4)
          (stroke (width 0.1) (type solid)) (fill none) (layer "B.Fab"))
        (fp_rect (start -3.81 -12.065) (end 3.81 -5.715)
          (stroke (width 0.1) (type solid)) (fill none) (layer "B.Fab"))
        (fp_circle (center 9.90 -7.62) (end 10.20 -7.62)
          (stroke (width 0) (type solid)) (fill solid) (layer "B.SilkS"))
        (fp_line (start -3.60 -10.54) (end -3.60 -11.76)
          (stroke (width 0.17) (type solid)) (layer "B.SilkS"))
        (fp_line (start -4.02 -11.28) (end -3.60 -11.76)
          (stroke (width 0.17) (type solid)) (layer "B.SilkS"))
        (fp_line (start -3.18 -11.28) (end -3.60 -11.76)
          (stroke (width 0.17) (type solid)) (layer "B.SilkS"))
        (fp_text user "USB" (at -6 -11.15 ${p.r}) (layer "B.SilkS")
          (effects (font (size 1 1) (thickness 0.17)) (justify mirror)))
        ${
      castellatedPads.map(([x, y], i) => {
        const number = i + 1;
        // Pads 11–14 need more lead coverage at the inner edge. Keep the
        // outer edge fixed by moving the center half the added length.
        const innerExtension = number >= 11 ? 0.15 : 0;
        // Add 0.02 mm per side for the catalog lead overhang on these pads.
        const width = number >= 11 ? 0.99 : edgePadWidth;
        return pad(
          number,
          x,
          y - innerExtension / 2,
          0,
          2.032 + innerExtension,
          width,
          "roundrect",
          `${radius} ${number === 13 ? solid : ""}`.trim(),
        );
      }).join("\n")
    }
        ${
      plusPads.map(([x, y], i) =>
        pad(i + 15, x, y, 0, 1.232, edgePadWidth, "roundrect", radius)
      ).join("\n")
    }
        ${
      bottomPads.map(([x, y], i) =>
        pad(i + 24, x, y, 0, 1.7, 1.7, "circle", i + 24 === 27 ? solid : "")
      ).join("\n")
    }
        ${batteryPad(28, -0.993988)}
        ${batteryPad(29, 1.006012, solid)}
        (zone (net 0) (net_name "") (layers "F.Cu" "B.Cu")
          (name "XIAO antenna")
          (hatch edge 0.5)
          (connect_pads (clearance 0))
          (min_thickness 0.25)
          (keepout (tracks not_allowed) (vias not_allowed) (pads not_allowed)
            (copperpour not_allowed) (footprints allowed))
          (polygon (pts ${
      antennaKeepout.map(([x, y]) => `(xy ${p.eaxy(x, y)})`).join(" ")
    })))
        (zone (net 0) (net_name "") (layers "F.Cu" "B.Cu")
          (name "XIAO battery land recess")
          (hatch edge 0.5)
          (connect_pads (clearance 0))
          (min_thickness 0.25)
          (keepout (tracks not_allowed) (vias not_allowed) (pads allowed)
            (copperpour not_allowed) (footprints allowed))
          (polygon (pts ${
      batteryPadClearance.map(([x, y]) => `(xy ${p.eaxy(x, y)})`).join(" ")
    })))
        (model "\${KIPRJMOD}/XIAO-nRF52840.step"
          (offset (xyz ${modelOffset})) (scale (xyz 1 1 1)) (rotate (xyz -90 0 90)))
      )`;
  },
};
