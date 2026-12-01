# malice

Inspired by the [Heatwave](https://github.com/dohn-joh/heatwave) keyboard layout, this
is a from-scratch redesign for Choc V1 switches.

## Battery

The PCB uses the [Adafruit 3898](https://www.adafruit.com/product/3898) 3.7 V, 400 mAh
LiPo and a bottom-mounted
[JST S2B-PH-SM4-TB](https://www.jst-mfg.com/product/pdf/eng/ePH.pdf) side-entry header.
The 18.3 × 37.8 mm PCB opening adds 0.8 mm to each overall dimension of the maximum cell
footprint. The lower case outline includes an 18 mm wide relief between the cell and
socket for the 25 mm leads. The case must provide room for the
[8.2 mm maximum cell thickness](https://cdn-shop.adafruit.com/product-files/3898/3898_specsheet_LP801735_400mAh_3.7V_20161129.pdf#page=8),
plus assembly clearance.

## Switch matrix routing

Run `make route` from the repo root, then open `build/ergogen/pcbs/malice.kicad_pcb` in
KiCad. The target regenerates the PCB, routes the matrix, and checks it with KiCad
before installing the routed board at that path. The DRC report is saved to
`build/route-drc.json`. The board rules require 0.40 mm between copper on
different nets, from holes to copper, and between holes. They require 0.50 mm
from copper to the board edge, between RESET and other nets, and between BAT+ and
GND.

The router uses `sexpdata` for KiCad input, and repeats the switch-to-diode trace in
each key's local coordinates. It links adjacent cathodes on back copper and uses front
copper for the column chains. The row bridges follow the battery cutout. The geometry
assumes Malice's current Choc and diode footprints, four rows, and ten columns. Run the
DRC check after changing the layout, or use `make route`.
