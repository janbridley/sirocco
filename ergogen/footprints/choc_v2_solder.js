// Kailh PG1353 drawing CPG135301D03, page 1 (pattern side).
// Viewed from the switch side, with contact 2 on the top edge.
module.exports = {
  params: { designator: "SW", from: undefined, to: undefined },
  body: p => `
    (footprint "Choc_V2_Solder" (layer "F.Cu") ${p.at}
      (fp_text reference "${p.ref}" (at 0 0) (layer "F.Fab") ${p.ref_hide}
        (effects (font (size 1 1) (thickness 0.15))))
      (attr through_hole)
      (fp_rect (start -7.5 -7.5) (end 7.5 7.5)
        (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab"))
      (pad "" np_thru_hole circle (at 0 0) (size 5 5) (drill 5) (layers "*.Cu" "*.Mask"))
      (pad "" np_thru_hole circle (at -5 5.15) (size 1.6 1.6) (drill 1.6) (layers "*.Cu" "*.Mask"))
      (pad "1" thru_hole circle (at 5 -3.8) (size 2 2) (drill 1.2) (layers "*.Cu" "*.Mask") ${p.from})
      (pad "2" thru_hole circle (at 0 -5.9) (size 2 2) (drill 1.2) (layers "*.Cu" "*.Mask") ${p.to})
    )`,
};
