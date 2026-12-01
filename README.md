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
