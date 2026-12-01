![sirocco](doc/static/sirocco-logo.svg)
<br>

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

## BOM

| Part                   | Use                                      | Quantity | Link                                                 |
| ---------------------- | ---------------------------------------- | -------: | ---------------------------------------------------- |
| 1N4148W                | Switching Diode                          |       36 | [C81598](https://www.lcsc.com/search?q=C81598)       |
| CPG135001S30           | Choc V1 Hot-Swap Socket                  |       36 | [C5333465](https://www.lcsc.com/search?q=C5333465)   |
| JST_S2B-PH-SM4-TB      | JST PH 2-pin Battery Connector           |        1 | [C295747](https://www.lcsc.com/search?q=C295747)     |
| MFU1206FF00500P500     | 0.5A Fast-Acting Fuse                    |        1 | [C3160019](https://www.lcsc.com/search?q=C3160019)   |
| Panasonic_EVQPUC02K    | Reset Tactile Switch                     |        1 | [C79174](https://www.lcsc.com/search?q=C79174)       |
| XIAO_nRF52840_Plus_SMD | XIAO nRF52840 Plus Microcontroller Board |        1 | [C48405120](https://www.lcsc.com/search?q=C48405120) |
