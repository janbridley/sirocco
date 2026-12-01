.PHONY: build route test gerber bom cpl checked-board
PYTHON ?= .venv/bin/python
build: node_modules/.installed build/models/XIAO-nRF52840.step build/models/S2B-PH-SM4-TB.step build/models/HS_CPG135001S30_Choc.step
	npm run build
	cp ergogen/malice.kicad_dru build/ergogen/pcbs/malice.kicad_dru
	cp build/models/XIAO-nRF52840.step build/ergogen/pcbs/XIAO-nRF52840.step
	cp build/models/S2B-PH-SM4-TB.step build/ergogen/pcbs/S2B-PH-SM4-TB.step
	cp build/models/HS_CPG135001S30_Choc.step build/ergogen/pcbs/HS_CPG135001S30_Choc.step

route: test

test: gerber

checked-board: build
	@set -eu; pcb_dir=build/ergogen/pcbs; \
	  tmp=$$(mktemp -d "$$pcb_dir/.route.XXXXXX"); \
	  trap 'rm -rf "$$tmp"' EXIT; \
		cp "$$pcb_dir/malice.kicad_dru" "$$tmp/"; \
		if [ -f "$$pcb_dir/malice.kicad_pro" ]; then cp "$$pcb_dir/malice.kicad_pro" "$$tmp/"; fi; \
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

build/models/HS_CPG135001S30_Choc.step: Makefile
	mkdir -p build/models
	@set -eu; tmp="$@.tmp"; trap 'rm -f "$$tmp"' EXIT; \
	  curl -fsSL --max-time 60 'https://raw.githubusercontent.com/ebastler/marbastlib/6b0a9a73f579e377816d60b58eac2b3252de7868/3dmodels/HS_CPG135001S30_Choc.step' -o "$$tmp"; \
	  printf '%s  %s\n' 8c0f065c9a1ffc0efdfff52c517ef3142ffbc9f08e5ed23f0d4d7fc12ccca845 "$$tmp" | shasum -a 256 -c; \
	  mv "$$tmp" "$@"

build/models/S2B-PH-SM4-TB.step: Makefile
	mkdir -p build/models
	@set -eu; tmp="$@.tmp"; trap 'rm -f "$$tmp"' EXIT; \
	  curl -fsSL --max-time 60 'https://raw.githubusercontent.com/AcheronProject/acheron_3D/4d9d420dfb02e4c7346ce7c05ca6e1c95a868e05/JST-S2B-PH-SM4-TB.STEP' -o "$$tmp"; \
	  printf '%s  %s\n' 67493412dbd25960c100685f6bc193c6bb7a29cac04f6e8e5e8221894478aee1 "$$tmp" | shasum -a 256 -c; \
	  mv "$$tmp" "$@"

build/models/XIAO-nRF52840.step: Makefile
	mkdir -p build/models
	@set -eu; tmp=$$(mktemp -d build/models/.xiao.XXXXXX); \
	  trap 'rm -rf "$$tmp"' EXIT; \
	  curl -fsSL --max-time 60 'https://files.seeedstudio.com/wiki/XIAO-BLE/seeed-studio-xiao-nrf52840-3d-model.zip' -o "$$tmp/model.zip"; \
	  unzip -p "$$tmp/model.zip" 'XIAO-nRF52840 v15.step' > "$$tmp/model.step"; \
	  printf '%s  %s\n' 7aae140f838ec4ccf624e1902c56fb5ad1161d8dc3b0d759ba379d1a83d75890 "$$tmp/model.step" | shasum -a 256 -c; \
	  mv "$$tmp/model.step" "$@"

node_modules/.installed: package.json package-lock.json
	npm ci --ignore-scripts
	touch $@
