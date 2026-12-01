// SPDX-License-Identifier: CC-BY-SA-4.0
// Land pattern from the KiCad Library Contributors' JST_PH_S2B-PH-SM4-TB.
// Mirror X to place the connector on the back while retaining the mating direction.
module.exports = {
  // Match the VBAT contact on Adafruit's Feather RP2040 reference layout.
  params: {
    designator: "J",
    positive: { type: "net", value: "BAT_RAW" },
    negative: { type: "net", value: "GND" },
  },
  body: p => {
    const pad = (number, x, y, width, height, radius, net = "") => `
      (pad "${number}" smd roundrect (at ${x} ${y} ${p.r})
        (size ${width} ${height}) (layers "B.Cu" "B.Paste" "B.Mask")
        (roundrect_rratio ${radius}) ${net})`;
    return `
      (footprint "JST_S2B-PH-SM4-TB" (layer "B.Cu") ${p.at}
        (fp_text reference "${p.ref}" (at -3.45 -6.5 ${p.r - 180}) (layer "B.SilkS")
          (effects (font (size 1 1) (thickness 0.17)) (justify mirror)))
        (property "LCSC" "C295747" (at 0 0) (layer "B.Fab")
          (hide yes) (effects (font (size 0.6 0.6) (thickness 0.1)) (justify mirror)))
        (attr smd)
        (fp_rect (start -4.35 -4.85) (end 4.35 4.85)
          (stroke (width 0.05) (type solid)) (fill none) (layer "B.CrtYd"))
        (fp_rect (start -3.95 -3.2) (end 3.95 4.4)
          (stroke (width 0.1) (type solid)) (fill none) (layer "B.Fab"))
        (fp_text user "+" (at 1 -5.45 ${p.r - 180}) (layer "B.SilkS")
          (effects (font (size 1.1 1.1) (thickness 0.20)) (justify mirror)))
        (fp_text user "-" (at -1 -5.45 ${p.r - 180}) (layer "B.SilkS")
          (effects (font (size 1.1 1.1) (thickness 0.20)) (justify mirror)))
        (fp_line (start -4.6 2.9) (end -4.6 4.5)
          (stroke (width 0.20) (type solid)) (layer "B.SilkS"))
        (fp_line (start 4.6 2.9) (end 4.6 4.5)
          (stroke (width 0.20) (type solid)) (layer "B.SilkS"))
        ${pad(1, 1, -2.85, 1, 3.5, 0.25, p.positive)}
        ${pad(2, -1, -2.85, 1, 3.5, 0.25, p.negative)}
        ${pad("MP", 3.35, 2.9, 1.5, 3.4, 0.166667)}
        ${pad("MP", -3.35, 2.9, 1.5, 3.4, 0.166667)}
        (model "\${KIPRJMOD}/S2B-PH-SM4-TB.step"
          (offset (xyz 0 4.4 0.055)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 180)))
      )`;
  },
};
