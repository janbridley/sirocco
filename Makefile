.PHONY: build
build: node_modules/.installed build/models/XIAO-nRF52840.step build/models/781710002.stp
	npm run build
	cp build/models/XIAO-nRF52840.step build/ergogen/pcbs/XIAO-nRF52840.step
	cp build/models/781710002.stp build/ergogen/pcbs/781710002.stp

build/models/781710002.stp: Makefile
	mkdir -p build/models
	@set -eu; tmp="$@.tmp"; trap 'rm -f "$$tmp"' EXIT; \
	  curl -fsSL --max-time 60 'https://raw.githubusercontent.com/AcheronProject/acheron_3D/4d9d420dfb02e4c7346ce7c05ca6e1c95a868e05/781710002.stp' -o "$$tmp"; \
	  printf '%s  %s\n' a90e7a38784a4b534a8b7a24266368674929caad684a39d09bb4cbe64e9a7524 "$$tmp" | shasum -a 256 -c; \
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
