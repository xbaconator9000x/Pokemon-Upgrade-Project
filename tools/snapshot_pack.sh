#!/bin/sh
# Snapshot the Quest Log port from a working expansion clone into packs/quest_log/expansion.
# usage: tools/snapshot_pack.sh <working clone> <pristine clone at BASE_COMMIT>
set -e
W=$1; U=$2; P=$(dirname "$0")/../packs/quest_log/expansion
NEW="graphics/quest_log graphics/text_window/quest_log.png include/constants/quest_log.h include/gflib.h include/help_system.h include/quest_log.h include/quest_log_battle.h include/quest_log_objects.h include/quest_log_player.h src/data/text/quest_log.h src/help_system_stub.c src/quest_log.c src/quest_log_battle.c src/quest_log_compat.c src/quest_log_events.c src/quest_log_objects.c src/quest_log_player.c"
rm -rf "$P/new" "$P/hooks.patch"; mkdir -p "$P/new"; : > "$P/hooks.patch"
for n in $NEW; do mkdir -p "$P/new/$(dirname $n)"; cp -r "$W/$n" "$P/new/$n"; done
(cd "$U" && git ls-files) | while read f; do
  case "$f" in *.png|*.bin|*.lz|*.4bpp|*.gbapal|*.json|*.s|*.mk|*.pal|*.rl|*.gba) continue;; esac
  if [ -f "$W/$f" ] && ! cmp -s "$U/$f" "$W/$f"; then diff -u --label a/$f --label b/$f "$U/$f" "$W/$f" >> "$P/hooks.patch" || true; echo $f; fi
done > "$P/modified_files.txt"
echo "patch lines: $(wc -l < $P/hooks.patch), modified: $(wc -l < $P/modified_files.txt)"
