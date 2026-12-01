.PHONY: build route test gerber bom cpl checked-board
PYTHON ?= .venv/bin/python
build: node_modules/.installed ergogen/footprints/sirocco_logo.js
	npm run build
	cp ergogen/sirocco.kicad_dru build/ergogen/pcbs/sirocco.kicad_dru

# Front silkscreen logo, generated from the SVG so it regenerates with the board.
ergogen/footprints/sirocco_logo.js: doc/static/sirocco-logo.svg scripts/logo_footprint.py
	$(PYTHON) scripts/logo_footprint.py $< $@

route: test

test: gerber

checked-board: build
	@set -eu; pcb_dir=build/ergogen/pcbs; \
	  tmp=$$(mktemp -d "$$pcb_dir/.route.XXXXXX"); \
	  trap 'rm -rf "$$tmp"' EXIT; \
		cp "$$pcb_dir/sirocco.kicad_dru" "$$tmp/"; \
		$(PYTHON) scripts/route_matrix.py "$$pcb_dir/sirocco.kicad_pcb" "$$tmp/sirocco.kicad_pcb"; \
		cp "$$tmp/sirocco.kicad_pcb" "$$tmp/unfilled.kicad_pcb"; \
		kicad-cli pcb drc --refill-zones --save-board --exit-code-violations --format json -o build/route-drc.json "$$tmp/sirocco.kicad_pcb"; \
		node scripts/test.js "$$tmp/unfilled.kicad_pcb"; \
		mv "$$tmp/sirocco.kicad_pcb" "$$pcb_dir/sirocco.kicad_pcb"
	$(PYTHON) scripts/key_gaps.py

bom: checked-board
	$(PYTHON) scripts/export_bom.py build/ergogen/pcbs/sirocco.kicad_pcb build/sirocco-bom.csv

cpl: bom
	@set -eu; tmp=$$(mktemp -d build/.cpl.XXXXXX); \
	  trap 'rm -rf "$$tmp"' EXIT; \
	  kicad-cli pcb export pos --format csv --units mm --side both --exclude-dnp \
	    --output "$$tmp/positions.csv" build/ergogen/pcbs/sirocco.kicad_pcb; \
	  $(PYTHON) scripts/export_cpl.py "$$tmp/positions.csv" build/sirocco-bom.csv "$$tmp/cpl.csv"; \
	  mv -f "$$tmp/cpl.csv" build/sirocco-cpl.csv

gerber: cpl
	sh scripts/export_gerbers.sh build/ergogen/pcbs/sirocco.kicad_pcb build/sirocco-gerbers.zip
	@echo 'JLCDFM scan requires a manual upload of build/sirocco-gerbers.zip at https://jlcdfm.com/'

node_modules/.installed: package.json package-lock.json
	npm ci --ignore-scripts
	touch $@

include ergogen/models.mk
