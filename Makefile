.PHONY: build
build: node_modules/.installed build/models/XIAO-nRF52840.step
	npm run build
	cp build/models/XIAO-nRF52840.step build/ergogen/pcbs/XIAO-nRF52840.step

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
