#!/bin/sh
# Snapshot the Help System port into packs/help_system/expansion.
# usage: tools/snapshot_help_pack.sh <working clone> <clone with the Quest Log pack applied (git repo)>
# The hooks.patch is relative to the Quest Log pack applied tree, so apply order is: quest_log, then help_system.
set -e
W=$1; U=$2; P=$(dirname "$0")/../packs/help_system/expansion
NEW="graphics/help_system include/constants/help_system.h include/help_message.h include/help_system.h include/help_system_text.h src/data/text/help_system.h src/help_message.c src/help_system.c src/help_system_text.c src/help_system_util.c"
rm -rf "$P/new" "$P/hooks.patch"; mkdir -p "$P/new"; : > "$P/hooks.patch"
for n in $NEW; do mkdir -p "$P/new/$(dirname $n)"; cp -r "$W/$n" "$P/new/$n"; done
rm -f "$P/new/graphics/help_system/"*.4bpp "$P/new/graphics/help_system/"*.gbapal "$P/new/graphics/help_system/"*.lz 2>/dev/null || true
echo "src/help_system_stub.c" > "$P/delete.txt"
cp "$U/../BASE_COMMIT" "$P/BASE_COMMIT" 2>/dev/null || true
(cd "$U" && git ls-files) | while read f; do
  case "$f" in *.png|*.bin|*.lz|*.4bpp|*.gbapal|*.json|*.s|*.mk|*.pal|*.rl|*.gba) continue;; esac
  [ "$f" = src/help_system_stub.c ] && continue
  [ "$f" = include/help_system.h ] && continue
  if [ -f "$W/$f" ] && ! cmp -s "$U/$f" "$W/$f"; then diff -u --label a/$f --label b/$f "$U/$f" "$W/$f" >> "$P/hooks.patch" || true; echo $f; fi
done > "$P/modified_files.txt"
echo "patch lines: $(wc -l < $P/hooks.patch), modified: $(wc -l < $P/modified_files.txt)"
