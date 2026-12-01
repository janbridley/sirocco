.PHONY: build route test gerber bom cpl checked-board
PYTHON ?= .venv/bin/python
build: node_modules/.installed
	npm run build
	cp ergogen/malice.kicad_dru build/ergogen/pcbs/malice.kicad_dru

route: test

test: gerber

checked-board: build
	@set -eu; pcb_dir=build/ergogen/pcbs; \
	  tmp=$$(mktemp -d "$$pcb_dir/.route.XXXXXX"); \
	  trap 'rm -rf "$$tmp"' EXIT; \
		cp "$$pcb_dir/malice.kicad_dru" "$$tmp/"; \
		$(PYTHON) scripts/route_matrix.py "$$pcb_dir/malice.kicad_pcb" "$$tmp/malice.kicad_pcb"; \
		cp "$$tmp/malice.kicad_pcb" "$$tmp/unfilled.kicad_pcb"; \
		kicad-cli pcb drc --refill-zones --save-board --exit-code-violations --format json -o build/route-drc.json "$$tmp/malice.kicad_pcb"; \
		node scripts/test.js "$$tmp/unfilled.kicad_pcb"; \
		mv "$$tmp/malice.kicad_pcb" "$$pcb_dir/malice.kicad_pcb"
	$(PYTHON) scripts/key_gaps.py

bom: checked-board
	$(PYTHON) scripts/export_bom.py build/ergogen/pcbs/malice.kicad_pcb build/malice-bom.csv

cpl: bom
	@set -eu; tmp=$$(mktemp -d build/.cpl.XXXXXX); \
	  trap 'rm -rf "$$tmp"' EXIT; \
	  kicad-cli pcb export pos --format csv --units mm --side both --exclude-dnp \
	    --output "$$tmp/positions.csv" build/ergogen/pcbs/malice.kicad_pcb; \
	  $(PYTHON) scripts/export_cpl.py "$$tmp/positions.csv" build/malice-bom.csv "$$tmp/cpl.csv"; \
	  mv -f "$$tmp/cpl.csv" build/malice-cpl.csv

gerber: cpl
	sh scripts/export_gerbers.sh build/ergogen/pcbs/malice.kicad_pcb build/malice-gerbers.zip
	@echo 'JLCDFM scan requires a manual upload of build/malice-gerbers.zip at https://jlcdfm.com/'

node_modules/.installed: package.json package-lock.json
	npm ci --ignore-scripts
	touch $@

include ergogen/models.mk
