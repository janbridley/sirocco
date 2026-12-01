// SPDX-License-Identifier: CC-BY-SA-4.0
// Pad geometry from the KiCad Library Contributors' D_SOD-123.
module.exports = {
  params: { designator: "D", anode: undefined, cathode: undefined },
  body: p => `
    (footprint "D_SOD-123" (layer "B.Cu") ${p.at}
      (fp_text reference "${p.ref}" (at 0 0) (layer "B.Fab") ${p.ref_hide}
        (effects (font (size 0.6 0.6) (thickness 0.1)) (justify mirror)))
      (fp_text value "1N4148W" (at 0 1.5) (layer "B.Fab") hide
        (effects (font (size 0.6 0.6) (thickness 0.1)) (justify mirror)))
      (property "LCSC" "C81598" (at 0 0) (layer "B.Fab")
        (hide yes) (effects (font (size 0.6 0.6) (thickness 0.1)) (justify mirror)))
      (attr smd)
      (fp_rect (start -2.35 -1.25) (end 2.35 1.25)
        (stroke (width 0.05) (type solid)) (fill none) (layer "B.CrtYd"))
      (fp_line (start -2.47 -0.8) (end -2.47 0.8)
        (stroke (width 0.20) (type solid)) (layer "B.SilkS"))
      (pad "1" smd roundrect (at -1.65 0 ${p.r}) (size 0.9 1.2)
        (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.25) ${p.cathode})
      (pad "2" smd roundrect (at 1.65 0 ${p.r}) (size 0.9 1.2)
        (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.25) ${p.anode})
      (model "\${KICAD10_3DMODEL_DIR}/Diode_SMD.3dshapes/D_SOD-123.step"
        (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))
    )`,
};
