# Ultima1CabbyCodes - Ultima I save editor (Python + Qt, nothing to compile)
PY ?= python3

# Per-machine paths, kept out of git: copy config.mk.example to config.mk and set
# them there (or pass them on the command line). They may contain spaces and are
# only ever used quoted below.
#   SAVES        folder with PLAYER1.U1..PLAYER4.U1 (default: the folder above this one)
#   GAME         the Ultima I game folder (MAP.BIN, EGATILES.BIN); found from SAVES if empty
#   INSTALL_DIR  where `make install` puts a ready-to-run copy of the editor
SAVES       ?= ..
GAME        ?=
INSTALL_DIR ?=
-include config.mk

export PYTHONDONTWRITEBYTECODE = 1

.PHONY: run test check install

run:            ## start the editor on $(SAVES)
	$(PY) u1editor.py "$(SAVES)"

test:           ## unit + headless GUI tests (real saves are only ever read)
	U1_SAVES="$(SAVES)" U1_GAME="$(GAME)" QT_QPA_PLATFORM=offscreen $(PY) -m unittest discover -s tests

check:          ## verify every save in $(SAVES) reads and writes back identically
	$(PY) -m u1save check "$(SAVES)"

install:        ## copy the editor to $(INSTALL_DIR) and verify the copy
	@test -n "$(INSTALL_DIR)" || { echo "Set INSTALL_DIR in config.mk (e.g. <your save folder>/u1-save-editor)"; exit 1; }
	$(PY) tools/install.py "$(INSTALL_DIR)"
