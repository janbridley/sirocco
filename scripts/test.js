const fs = require("fs");
const yaml = require("js-yaml");

function check(condition, message) {
  if (!condition) throw new Error(message);
}

const drcPath = "build/route-drc.json";
const drc = JSON.parse(fs.readFileSync(drcPath, "utf8"));
check(
  drc.violations.length === 0 && drc.unconnected_items.length === 0,
  `KiCad DRC found ${drc.violations.length} violations and `
    + `${drc.unconnected_items.length} unconnected items in ${drcPath}`,
);
console.log("KiCad DRC passed with zero violations and zero unconnected items");

const boardPath = process.argv[2];
check(boardPath, "Pass the routed Ergogen board path, or run make test");
const board = fs.readFileSync(boardPath, "utf8");
const footprints = board.split("(footprint \"").slice(1).map(block => {
  const type = block.split("\"")[0];
  const reference = block.match(/\(fp_text reference "([^"]+)"/)?.[1];
  // Mounting holes, the bare SWD probe pads, and the silkscreen logo are
  // fabricated into the board.
  if (!["Mounting_Hole", "SWD_Probe", "Sirocco_Logo"].includes(type)) {
    const flags = block.match(/\(attr\s+([^)]*)\)/)?.[1].trim().split(/\s+/) ?? [];
    for (
      const flag of ["dnp", "exclude_from_bom", "exclude_from_pos_files", "board_only"]
    ) {
      check(
        !flags.includes(flag),
        `${reference} (${type}) must be assembled, found ${flag}`,
      );
    }
    if (flags.includes("smd") || /\(pad\s+"[^"]*"\s+smd\b/.test(block)) {
      check(
        /^[^"]+" \(layer "B\.Cu"\)/.test(block),
        `${reference} must be assembled on the bottom`,
      );
      check(
        block.includes("(layer \"B.CrtYd\")"),
        `${reference} must have a back courtyard`,
      );
    }
  }
  const pads = {};
  const padNets = [];
  for (const pad of block.split("(pad \"").slice(1)) {
    const number = pad.split("\"")[0];
    const net = pad.match(/\(net \d+ "([^"]+)"\)/)?.[1];
    if (!net) continue;
    padNets.push({ number, net });
    if (number) {
      check(
        !pads[number] || pads[number] === net,
        `${reference} pad ${number} has inconsistent nets`,
      );
      pads[number] = net;
    }
  }
  return { type, reference, pads, padNets };
});
const ofType = type => footprints.filter(footprint => footprint.type === type);
const one = type => {
  const found = ofType(type);
  check(found.length === 1, `Expected one ${type}, found ${found.length}`);
  return found[0];
};
const controllerPins = {
  1: "R1",
  15: "R2",
  2: "R3",
  16: "R4",
  11: "C1",
  23: "C2",
  10: "C3",
  22: "C4",
  9: "C5",
  21: "C6",
  8: "C7",
  3: "C8",
  4: "C9",
  5: "C10",
  13: "GND",
  12: "3V3",
  24: "SWDIO",
  25: "SWDCLK",
  26: "RESET",
  27: "GND",
  28: "BAT+",
  29: "GND",
};
const batteryPins = { 1: "BAT_RAW", 2: "GND" };
const fusePins = { 1: "BAT_RAW", 2: "BAT+" };
const resetPins = { 1: "RESET", 2: "GND" };

// The complete netlist the matrix requires, used to catch stray or missing
// pads that the named checks below do not cover.
const expectedPads = {};
const expectNetPad = (net, pad) => {
  (expectedPads[net] ??= new Set()).add(pad);
};

const points = yaml.load(fs.readFileSync("build/ergogen/points/points.yaml", "utf8"));
const keys = Object.entries(points).filter(([, point]) =>
  /^R[1-4]$/.test(point.meta?.row_net || "")
);
const switches = ofType("CPG135001S30_Choc_V1");
const diodes = ofType("D_SOD-123");
check(
  keys.length === 36 && switches.length === 36 && diodes.length === 36,
  "Expected 36 keys, sockets and diodes",
);
for (const [name, point] of keys) {
  const { colrow, column_net, row_net } = point.meta;
  const matchingSwitch = switches.filter(item => item.pads["2"] === colrow);
  const matchingDiode = diodes.filter(item => item.pads["2"] === colrow);
  check(
    matchingSwitch.length === 1 && matchingDiode.length === 1,
    `${name}: expected one socket and one diode`,
  );
  expectNetPad(column_net, `${matchingSwitch[0].reference}.1`);
  expectNetPad(colrow, `${matchingSwitch[0].reference}.2`);
  expectNetPad(colrow, `${matchingDiode[0].reference}.2`);
  expectNetPad(row_net, `${matchingDiode[0].reference}.1`);
}
for (
  const [type, pins] of [
    ["XIAO_nRF52840_Plus_SMD", controllerPins],
    ["JST_S2B-PH-SM4-TB", batteryPins],
    ["Fuse_1206_3216Metric", fusePins],
    ["Panasonic_EVQPUC02K", resetPins],
    ["SWD_Probe", { 1: "SWDIO", 2: "SWDCLK", 3: "GND", 4: "3V3" }],
  ]
) {
  const { reference } = one(type);
  for (const [pad, net] of Object.entries(pins)) {
    expectNetPad(net, `${reference}.${pad}`);
  }
}

// Electrical rules: every net must contain only the pads the key map and pins require.
const actualPads = {};
for (const { reference, padNets } of footprints) {
  for (const { number, net } of padNets) {
    (actualPads[net] ??= new Set()).add(`${reference}.${number || "(unnumbered)"}`);
  }
}
for (const net of new Set([...Object.keys(expectedPads), ...Object.keys(actualPads)])) {
  const expected = [...(expectedPads[net] ?? [])].sort();
  const actual = [...(actualPads[net] ?? [])].sort();
  check(
    expected.join(", ") === actual.join(", "),
    `Net ${net}: expected pads [${expected.join(", ")}], got [${actual.join(", ")}]`,
  );
}
console.log("Matrix, diode polarity, controller, battery and reset nets passed");

// Conservative rectangles enclose the nominal caps and the underside relief pockets.
function rectangle(name, point, width, height, x = 0, y = 0) {
  const angle = point.r * Math.PI / 180;
  const c = Math.cos(angle), s = Math.sin(angle);
  return {
    name,
    corners: [[-width / 2, -height / 2], [width / 2, -height / 2], [
      width / 2,
      height / 2,
    ], [-width / 2, height / 2]].map((
      [dx, dy],
    ) => [
      point.x + (dx + x) * c - (dy + y) * s,
      point.y + (dx + x) * s + (dy + y) * c,
    ]),
  };
}
function overlap(a, b) {
  for (const shape of [a, b]) {
    for (let i = 0; i < 2; i++) {
      const p = shape.corners[i], q = shape.corners[i + 1];
      const axis = [q[1] - p[1], p[0] - q[0]];
      const project = rectangle =>
        rectangle.corners.map(([x, y]) => x * axis[0] + y * axis[1]);
      const ap = project(a), bp = project(b);
      if (Math.max(...ap) <= Math.min(...bp) || Math.max(...bp) <= Math.min(...ap)) {
        return false;
      }
    }
  }
  return true;
}
function noOverlap(a, b, sameGroup = false) {
  for (let i = 0; i < a.length; i++) {
    for (let j = sameGroup ? i + 1 : 0; j < b.length; j++) {
      check(!overlap(a[i], b[j]), `${a[i].name} overlaps ${b[j].name}`);
    }
  }
}
const caps = keys.map(([name, p]) => rectangle(name + " cap", p, 17.5, 16.5));
const sockets = keys.map(([name, p]) =>
  rectangle(name + " socket pocket", p, 14.9, 8.6, 2.5, 4.695)
);
const diodePockets = keys.map(([name, p]) =>
  rectangle(name + " diode pocket", p, 2.4, 5.2, -6.48, 4.3)
);
noOverlap(caps, caps, true);
noOverlap(sockets, sockets, true);
noOverlap(sockets, diodePockets);
noOverlap(diodePockets, diodePockets, true);
console.log("Nominal keycap, socket pocket and diode pocket overlaps passed");
