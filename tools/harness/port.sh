#!/bin/bash
# usage: [EXTRA=--no-cries] bash port.sh <rom> <tree> <log> [vanilla_dir]
# Runs a whole conversion: clean tree, export, resolve, make. Takes 4 to 10 minutes. Results:
#   <log>          exit code, resolve summary, build errors, the built ROM, then DONE
#   <log>.export   the export's JSON report
# <vanilla_dir> holds pokefirered.gba/.map, pokefirered_rev1, pokeleafgreen, pokeleafgreen_rev1 built from pret/pokefirered
# (default /home/claude/pret/pokefirered). Run it with `bash`, not as a command: some sessions cannot set the executable bit.
ROM="$1"; TREE="$2"; LOG="$3"; V="${4:-/home/claude/pret/pokefirered}"
HERE="$(cd "$(dirname "$0")" && pwd)"; REPO="$(cd "$HERE/../.." && pwd)"
H=$(python3 -c "import sys;d=open(sys.argv[1],'rb').read(0xC0);print(d[0xAC:0xB0].decode(),d[0xBC])" "$ROM")
case "$H" in "BPRE 0") D=pokefirered;; "BPRE 1") D=pokefirered_rev1;; "BPGE 0") D=pokeleafgreen;; *) D=pokeleafgreen_rev1;; esac
bash "$HERE/mk_tree.sh" "$TREE" >/dev/null 2>&1
cd "$REPO"
python3 -m upc export "$ROM" "$TREE" --maps all --tilesets --all $EXTRA --base "$V/$D.gba" >"$LOG.export" 2>&1; echo "export exit $?" > "$LOG"
python3 -m upc resolve "$ROM" "$TREE" --base "$V/$D.gba" --map "$V/$D.map" 2>&1 | tail -3 >> "$LOG"
cd "$TREE" && make firered -j8 2>&1 | grep -E "error:|undefined|Error |Failed" | grep -v "se_rg\|_error" | head -25 >> "$LOG"
ls -la pokefirered.gba >> "$LOG" 2>&1
echo DONE >> "$LOG"
