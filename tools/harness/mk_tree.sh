#!/bin/sh
# usage: mk_tree.sh <dir>
# A clean pokeemerald-expansion at the pinned commit with both packs applied. About a minute, needs GitHub access.
set -e
D=$1; P="$(cd "$(dirname "$0")/../.." && pwd)/packs"
rm -rf "$D"; mkdir -p "$D"; cd "$D"; git init -q; git remote add o https://github.com/rh-hideout/pokeemerald-expansion.git
git fetch -q --depth 1 o "$(cat "$P/quest_log/expansion/BASE_COMMIT")"; git checkout -q FETCH_HEAD
git apply --whitespace=nowarn "$P/quest_log/expansion/hooks.patch"; cp -r "$P/quest_log/expansion/new/." .
git apply --whitespace=nowarn "$P/help_system/expansion/hooks.patch"; cp -r "$P/help_system/expansion/new/." .
xargs -a "$P/help_system/expansion/delete.txt" rm -f; touch .histignore
