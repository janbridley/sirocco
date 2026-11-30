// SPDX-License-Identifier: CC-BY-SA-4.0
// Pad geometry from the KiCad Library Contributors' Fuse_0603_1608Metric.
module.exports = {
  params: { designator: "F", input: undefined, output: undefined },
  body: p => `
    (footprint "Fuse_0603_1608Metric" (layer "B.Cu") ${p.at}
      (fp_text reference "${p.ref}" (at 0 0) (layer "B.Fab") ${p.ref_hide}
        (effects (font (size 0.6 0.6) (thickness 0.1)) (justify mirror)))
      (fp_text value "MFU0603FF00500P100" (at 0 1.2) (layer "B.Fab") hide
        (effects (font (size 0.6 0.6) (thickness 0.1)) (justify mirror)))
      (property "LCSC" "C1972649" (at 0 0) (layer "B.Fab")
        (hide yes) (effects (font (size 0.6 0.6) (thickness 0.1)) (justify mirror)))
      (attr smd)
      (fp_rect (start -0.8 -0.4) (end 0.8 0.4)
        (stroke (width 0.1) (type solid)) (fill none) (layer "B.Fab"))
      (fp_rect (start -1.48 -0.73) (end 1.48 0.73)
        (stroke (width 0.05) (type solid)) (fill none) (layer "B.CrtYd"))
      (pad "1" smd roundrect (at 0.7875 0 ${p.r}) (size 0.875 0.95)
        (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.25) ${p.input})
      (pad "2" smd roundrect (at -0.7875 0 ${p.r}) (size 0.875 0.95)
        (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.25) ${p.output})
      (model "\${KICAD10_3DMODEL_DIR}/Fuse.3dshapes/Fuse_0603_1608Metric.step"
        (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))
    )`,
};
