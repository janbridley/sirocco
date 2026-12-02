// Kailh PG1350 and CPG135001S30, viewed from the top of the PCB.
// Dual mount: the socket's contact holes are plated and tied to its lands, so a build
// can either solder a CPG135001S30 socket to the lands or solder Choc V1 pins into the
// 3.0 mm holes. The rings are tented and reach the lands under mask, which keeps reflow
// solder on the land from wicking into the barrel. Contact and land positions were
// checked against marbastlib's SW_choc_v1_HS_CPG135001S30_1u (same plated-hole scheme)
module.exports = {
  params: {
    designator: "SW",
    from: undefined,
    to: undefined,
    socket_x: 0,
    socket_y: 0,
  },
  body: p => {
    // Ergogen places the footprint at the socket's assembly centroid.
    const at = (x, y) => `(at ${x - p.socket_x} ${y + p.socket_y} ${p.r})`;
    const hole = (x, y, diameter) => `
      (pad "" np_thru_hole circle ${at(x, y)} (size ${diameter} ${diameter})
        (drill ${diameter}) (layers "*.Cu" "*.Mask"))`;
    // A tented 3.0 mm plated contact hole (0.25 mm ring, JLCPCB's recommendation)
    // plus a mask-covered copper neck from x = neck[0] to neck[1] that reaches its
    // socket land.
    const contact = (number, x, y, neck, net) => {
      const [from, to] = neck;
      return `
      (pad "${number}" thru_hole circle ${at(x, y)} (size 3.5 3.5) (drill 3)
        (layers "*.Cu") ${net})
      (pad "${number}" smd rect ${at((from + to) / 2, y)} (size ${to - from} 2.6)
        (layers "B.Cu") ${net})`;
    };
    const land = (number, x, y, width, net) => `
      (pad "${number}" smd rect ${at(x, y)} (size ${width} 2.6)
        (layers "B.Cu" "B.Paste" "B.Mask") ${net})`;
    // Register the STEP bosses to the contact drills and seat its terminals on bottom copper.
    const modelOffset = `${10 - p.socket_x} ${p.socket_y - 5.95} 0.1`;
    // Mark the end with pad 1 and its offset contact hole.
    const socketMarker = [
      [9.65, -5.55],
      [10.65, -5.55],
      [10.65, -2.5],
      [10.45, -2.5],
      [10.45, -5.35],
      [9.65, -5.35],
    ].map(([x, y]) => `(xy ${x - p.socket_x} ${y + p.socket_y})`).join(" ");
    return `
      (footprint "CPG135001S30_Choc_V1" (layer "B.Cu") ${p.at}
        (attr smd)
        (fp_rect (start ${-5.2 - p.socket_x} ${-9.25 + p.socket_y}) (end ${
      10.2 - p.socket_x
    } ${-0.145 + p.socket_y})
          (stroke (width 0.05) (type solid)) (fill none) (layer "B.CrtYd"))
        (fp_text reference "${p.ref}" (at 0 0) (layer "B.Fab") ${p.ref_hide}
          (effects (font (size 0.8 0.8) (thickness 0.12)) (justify mirror)))
        (fp_poly (pts ${socketMarker})
          (stroke (width 0) (type solid)) (fill solid) (layer "B.SilkS"))
        (fp_text value "CPG135001S30" (at 0 0) (layer "B.Fab") hide
          (effects (font (size 0.8 0.8) (thickness 0.12)) (justify mirror)))
        (property "LCSC" "C5333465" (at 0 0) (layer "B.Fab") (hide yes)
          (effects (font (size 0.8 0.8) (thickness 0.12)) (justify mirror)))
        (fp_rect (start ${-7.5 - p.socket_x} ${-7.5 + p.socket_y})
          (end ${7.5 - p.socket_x} ${7.5 + p.socket_y})
          (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab"))
        ${hole(0, 0, 3.4)}
        ${hole(-5.5, 0, 1.9)}
        ${hole(5.5, 0, 1.9)}
        ${contact(2, 0, -5.95, [-2.4, -1.4], p.to)}
        ${contact(1, 5, -3.75, [6.4, 7.4], p.from)}
        ${land(1, 8.175, -3.75, 2.4, p.from)}
        ${land(2, -3.275, -5.95, 2.6, p.to)}
        (model "\${KIPRJMOD}/HS_CPG135001S30_Choc.step"
          (offset (xyz ${modelOffset})) (scale (xyz 1 1 1)) (rotate (xyz 90 0 0)))
      )`;
  },
};
