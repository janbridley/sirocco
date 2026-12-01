![sirocco](doc/static/sirocco-logo.svg)

`sirocco` is a choc-spaced ergonomic keyboard in a pseudo-Alice style. Loosely inspired
by the [heatwave](https://github.com/dohn-joh/heatwave) keyboard layout, we use a
uniform -3.5° splay to improve typing comfort. The spacing between the keyboard halves
is configurable in `ergogen`, and defaults to 24.25mm.

## Build and Test

Rather than directly storing PCB and routing data, this repo programatically generates
PCBs with ergogen, routes them with a custom autorouter, and does a finishing pass with
the kicad cli to validate and export for fabrication. Use the Makefile in the repo route
to build, route, and export the PCB:

```bash
make test  # Generate via ergogen and do a first-pass validation with kicad
make route # Run the autorouter
make gerber # Export for fab
```

See `ergogen/sirocco.kicad_dru` for our fabrication tolerances. These are intentionally
*looser* than required by most fabs, which is helpful in ensuring we have sufficient
tolerance for modifications down the line. For a full scan before fabrication, upload
the Gerber ZIP to [JLCDFM](https://jlcdfm.com/) and run **DFM Check**. You will need to
upload `build/sirocco-bom.csv` and `build/sirocco-cpl.csv` to run the SMT DFM.

## Battery

The PCB uses the [Adafruit 3898](https://www.adafruit.com/product/3898) 3.7 V, 400 mAh
LiPo and a bottom-mounted
[JST S2B-PH-SM4-TB](https://www.jst-mfg.com/product/pdf/eng/ePH.pdf) side-entry header.
The 19.5 × 39.0 mm PCB opening gives 1.0 mm of nominal clearance on each side of the
maximum-size cell. The lower case outline includes an 18 mm wide relief between the cell
and socket for the leads. The case must provide room for the
[8.2 mm maximum cell thickness](https://cdn-shop.adafruit.com/product-files/3898/3898_specsheet_LP801735_400mAh_3.7V_20161129.pdf#page=8),
plus assembly clearance.

## Switch matrix routing

Run `make route` from the repo root, then open `build/ergogen/pcbs/sirocco.kicad_pcb` in
KiCad. `make route` runs `make test`, which generates and routes the PCB, checks it with
KiCad before installing it at that path, then checks the netlist and nominal mechanical
fit. The DRC report is saved to `build/route-drc.json`. The board rules require 0.40 mm
between copper on different nets, from holes to copper, and between holes. U1 permits
0.30 mm between pads to fit its 0.95 mm lands on a 1.27 mm pitch. Via-to-track copper
clearance is 0.38 mm to accommodate 0.62 mm via lands with 0.30 mm drills. The rules
require 0.50 mm from copper to the board edge, between RESET and other nets, and between
BAT+ and GND.

The router uses `sexpdata` for KiCad input, and repeats the switch-to-diode trace in
each key's local coordinates. It links adjacent cathodes on back copper and uses front
copper for the column chains. The row bridges follow the battery cutout. The geometry
assumes Sirocco's current Choc and diode footprints, four rows, and ten columns. Run the
DRC check after changing the layout, or use `make route`.

## Fabrication prechecks

Run `make gerber` to export `build/sirocco-gerbers.zip` from the routed board after the
local checks pass. `make test` and `make route` also run this target. The ZIP contains
copper, paste, silkscreen, solder mask, the board profile and cutouts, and separate
plated and unplated drill files.

For the full vendor scan, upload that ZIP to [JLCDFM](https://jlcdfm.com/) and run **DFM
Check**.
