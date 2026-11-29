// SPDX-License-Identifier: CC-BY-SA-4.0
// Pad pattern adapted from the KiCad Library Contributors' Molex_Pico-EZmate_78171-0002.
// Mirror left-to-right on the PCB so the part retains its front-to-back orientation.
module.exports = {
  params: {
    designator: "J",
    pad_1: { type: "net", value: "BAT+" },
    pad_2: { type: "net", value: "GND" },
  },
  body: p => {
    const pad = (number, x, y, width, height, net = "") => `
      (pad "${number}" smd roundrect (at ${-x} ${y} ${p.r})
        (size ${width} ${height}) (layers "B.Cu" "B.Paste" "B.Mask")
        (roundrect_rratio 0.25) ${net})`;
    return `
      (footprint "Molex_78171-0002" (layer "B.Cu") ${p.at}
        (fp_text reference "${p.ref}" (at 0 0) (layer "B.Fab") ${p.ref_hide}
          (effects (font (size 0.6 0.6) (thickness 0.1))))
        (attr smd)
        (fp_rect (start -2.1 -1.98) (end 2.1 2.52)
          (stroke (width 0.1) (type solid)) (fill none) (layer "B.Fab"))
        ${pad(1, -0.6, -1.875, 0.6, 0.85, p.pad_1)}
        ${pad(2, 0.6, -1.875, 0.6, 0.85, p.pad_2)}
        ${pad("MP", -1.75, 1.9, 0.7, 0.8)}
        ${pad("MP", 1.75, 1.9, 0.7, 0.8)}
        (model "\${KIPRJMOD}/781710002.stp"
          (offset (xyz -0.58 2.3 0.24)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 180)))
      )`;
  },
};
