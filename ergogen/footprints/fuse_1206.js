// SPDX-License-Identifier: CC-BY-SA-4.0
// Pad geometry from the KiCad Library Contributors' Fuse_1206_3216Metric.
module.exports = {
  params: { designator: "F", input: undefined, output: undefined },
  body: p => `
    (footprint "Fuse_1206_3216Metric" (layer "B.Cu") ${p.at}
      (fp_text reference "${p.ref}" (at 0 -2.30 ${p.r - 90}) (layer "B.SilkS")
        (effects (font (size 1 1) (thickness 0.17)) (justify mirror)))
      (fp_text value "MFU1206FF00500P500" (at 0 1.2) (layer "B.Fab") hide
        (effects (font (size 0.6 0.6) (thickness 0.1)) (justify mirror)))
      (property "LCSC" "C3160019" (at 0 0) (layer "B.Fab")
        (hide yes) (effects (font (size 0.6 0.6) (thickness 0.1)) (justify mirror)))
      (attr smd)
      (fp_rect (start -1.6 -0.8) (end 1.6 0.8)
        (stroke (width 0.1) (type solid)) (fill none) (layer "B.Fab"))
      (fp_rect (start -2.28 -1.13) (end 2.28 1.13)
        (stroke (width 0.05) (type solid)) (fill none) (layer "B.CrtYd"))
      (pad "1" smd roundrect (at 1.4 0 ${p.r}) (size 1.25 1.75)
        (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.25) ${p.input})
      (pad "2" smd roundrect (at -1.4 0 ${p.r}) (size 1.25 1.75)
        (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.25) ${p.output})
      (model "\${KICAD10_3DMODEL_DIR}/Fuse.3dshapes/Fuse_1206_3216Metric.step"
        (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))
    )`,
};
