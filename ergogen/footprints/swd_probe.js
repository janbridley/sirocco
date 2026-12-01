module.exports = {
  params: {
    designator: "TP",
    io: undefined,
    clock: undefined,
    ground: undefined,
    reference_voltage: undefined,
  },
  body: p => `
    (footprint "SWD_Probe" (layer "F.Cu") ${p.at}
      (fp_text reference "${p.ref}" (at 0 0) (layer "F.Fab") hide
        (effects (font (size 1 1) (thickness 0.15))))
      (attr board_only exclude_from_pos_files exclude_from_bom)
      ${
    [[p.io, "SWDIO"], [p.clock, "SWDCLK"], [p.ground, "GND"], [
      p.reference_voltage,
      "3V3",
    ]]
      .map(([net, label], i) => `
      (pad "${i + 1}" smd circle (at 0 ${2.54 * i}) (size 1.5 1.5)
        (layers "F.Cu" "F.Mask") ${net})
      (fp_text user "${label}" (at 1.3 ${2.54 * i}) (layer "F.SilkS")
        (effects (font (size 1 1) (thickness 0.16)) (justify left)))`).join("\n")
  }
    )`,
};
