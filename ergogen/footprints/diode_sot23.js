// Nexperia BAV70 (SOT23): anodes 1/2, common cathode 3.
module.exports = {
  params: {
    designator: "D",
    side: "B",
    from1: undefined,
    from2: undefined,
    to: undefined,
    pad_width: 0.6,
    pad_height: 0.8,
  },
  body: p => {
    // The bottom copper footprint is flipped relative to the top-side drawing.
    const y = p.side === "B" ? -1 : 1;
    const pad = (number, x, offset, net) => `
      (pad "${number}" smd roundrect (at ${x} ${offset * y} ${p.r})
        (size ${p.pad_width} ${p.pad_height})
        (layers "${p.side}.Cu" "${p.side}.Paste" "${p.side}.Mask")
        (roundrect_rratio 0.2) ${net})`;
    return `
      (footprint "BAV70" (layer "${p.side}.Cu") ${p.at}
        (fp_text reference "${p.ref}" (at 0 0) (layer "${p.side}.Fab") ${p.ref_hide}
          (effects (font (size 0.6 0.6) (thickness 0.1))))
        (attr smd)
        ${pad(1, -0.95, 0.95, p.from1)}
        ${pad(2, 0.95, 0.95, p.from2)}
        ${pad(3, 0, -0.95, p.to)}
      )`;
  },
};
