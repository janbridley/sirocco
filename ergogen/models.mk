.PHONY: models

MODEL_FILES := build/models/HS_CPG135001S30_Choc.step \
               build/models/S2B-PH-SM4-TB.step \
               build/models/XIAO-nRF52840.step

models: $(MODEL_FILES)
	mkdir -p build/ergogen/pcbs
	cp $^ build/ergogen/pcbs/

build/models/HS_CPG135001S30_Choc.step: MODEL_URL := https://raw.githubusercontent.com/ebastler/marbastlib/6b0a9a73f579e377816d60b58eac2b3252de7868/3dmodels/HS_CPG135001S30_Choc.step
build/models/HS_CPG135001S30_Choc.step: MODEL_SHA256 := 8c0f065c9a1ffc0efdfff52c517ef3142ffbc9f08e5ed23f0d4d7fc12ccca845
build/models/S2B-PH-SM4-TB.step: MODEL_URL := https://raw.githubusercontent.com/AcheronProject/acheron_3D/4d9d420dfb02e4c7346ce7c05ca6e1c95a868e05/JST-S2B-PH-SM4-TB.STEP
build/models/S2B-PH-SM4-TB.step: MODEL_SHA256 := 67493412dbd25960c100685f6bc193c6bb7a29cac04f6e8e5e8221894478aee1
build/models/XIAO-nRF52840.step: MODEL_URL := https://files.seeedstudio.com/wiki/XIAO-BLE/seeed-studio-xiao-nrf52840-3d-model.zip
build/models/XIAO-nRF52840.step: MODEL_SHA256 := 7aae140f838ec4ccf624e1902c56fb5ad1161d8dc3b0d759ba379d1a83d75890
build/models/XIAO-nRF52840.step: MODEL_ARCHIVE_MEMBER := XIAO-nRF52840 v15.step

$(MODEL_FILES): build/models/%.step: ergogen/models.mk | build/models
	@set -eu; tmp=$$(mktemp -d "$(@D)/.model.XXXXXX"); \
	  trap 'rm -rf "$$tmp"' EXIT; \
	  candidate="$$tmp/download"; \
	  curl -fsSL --max-time 60 '$(MODEL_URL)' -o "$$candidate"; \
	  if [ -n '$(MODEL_ARCHIVE_MEMBER)' ]; then \
	    candidate="$$tmp/model.step"; \
	    unzip -p "$$tmp/download" '$(MODEL_ARCHIVE_MEMBER)' > "$$candidate"; \
	  fi; \
	  printf '%s  %s\n' '$(MODEL_SHA256)' "$$candidate" | shasum -a 256 -c; \
	  mv "$$candidate" "$@"

build/models:
	mkdir -p $@
