#!/bin/sh
set -eu

if [ "$#" -ne 2 ]; then
    printf 'Usage: %s BOARD.kicad_pcb OUTPUT.zip\n' "$0" >&2
    exit 2
fi

board=$1
archive=$2
staging=$(mktemp -d "$(dirname "$archive")/.gerbers.XXXXXX")
trap 'rm -rf "$staging"' EXIT
plots=$staging/plots/

kicad-cli pcb export gerbers \
    --layers F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts \
    --subtract-soldermask --check-zones --output "$plots" "$board"
kicad-cli pcb export drill --excellon-separate-th --output "$plots" "$board"

zip -q -j "$staging/gerbers.zip" "$plots"*
mv -f "$staging/gerbers.zip" "$archive"
