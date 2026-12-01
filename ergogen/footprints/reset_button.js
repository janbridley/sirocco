// SPDX-License-Identifier: CC-BY-SA-4.0
// Pad pattern adapted from the KiCad Library Contributors' Panasonic_EVQPUL_EVQPUC.
// The case presses the actuator from the PCB's front (-Y).
// Mirror left-to-right on the PCB so the part retains its front-to-back orientation.
module.exports = {
  params: {
    designator: "SW",
    reset: { type: "net", value: "RESET" },
    ground: { type: "net", value: "GND" },
  },
  body: p => {
    const terminal = (number, y, net) =>
      [-2.625, 2.625].map(x => `
      (pad "${number}" smd rect (at ${x} ${y} ${p.r}) (size 1.55 1)
        (layers "B.Cu" "B.Paste" "B.Mask") ${net})`).join("\n");
    return `
      (footprint "Panasonic_EVQPUC02K" (layer "B.Cu") ${p.at}
        (fp_text reference "${p.ref}" (at 4.45 2.75 ${p.r}) (layer "B.SilkS")
          (effects (font (size 1 1) (thickness 0.17)) (justify mirror)))
        (property "LCSC" "C79174" (at 0 0) (layer "B.Fab")
          (hide yes) (effects (font (size 0.6 0.6) (thickness 0.1))))
        (attr smd)
        (fp_rect (start -3.65 -3) (end 3.65 2)
          (stroke (width 0.05) (type solid)) (fill none) (layer "B.CrtYd"))
        (fp_rect (start -2.35 -1.75) (end 2.35 1.75)
          (stroke (width 0.1) (type solid)) (fill none) (layer "B.Fab"))
        (fp_rect (start -1.3 -2.75) (end 1.3 -1.75)
          (stroke (width 0.1) (type solid)) (fill none) (layer "B.Fab"))
        (fp_poly (pts (xy -1.65 -1.85) (xy -1.65 -3.02) (xy 1.65 -3.02)
          (xy 1.65 -1.85) (xy 1.45 -1.85) (xy 1.45 -2.82)
          (xy -1.45 -2.82) (xy -1.45 -1.85))
          (stroke (width 0) (type solid)) (fill solid) (layer "B.SilkS"))
        (pad "" np_thru_hole circle (at 0 -1.375) (size 0.75 0.75)
          (drill 0.75) (layers "*.Cu" "*.Mask"))
        (pad "" np_thru_hole circle (at 0 1.375) (size 0.75 0.75)
          (drill 0.75) (layers "*.Cu" "*.Mask"))
        ${terminal(1, -0.85, p.reset)}
        ${terminal(2, 0.85, p.ground)}
        (model "\${KICAD10_3DMODEL_DIR}/Button_Switch_SMD.3dshapes/Panasonic_EVQPUL_EVQPUC.step"
          (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 180)))
      )`;
  },
};
