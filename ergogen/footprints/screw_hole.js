module.exports = {
  params: { designator: "H", drill: 2.2, size: 2.2 },
  body: p => `
    (footprint "Mounting_Hole" (layer "F.Cu") ${p.at}
      (fp_text reference "${p.ref}" (at 0 0) (layer "F.Fab") ${p.ref_hide}
        (effects (font (size 1 1) (thickness 0.15))))
      (attr board_only exclude_from_pos_files exclude_from_bom)
      (pad "" np_thru_hole circle (at 0 0) (size ${p.size} ${p.size})
        (drill ${p.drill}) (layers "*.Cu" "*.Mask"))
    )`,
};
