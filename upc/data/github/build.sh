#!/bin/bash
# Run by the workflow "Build the game": builds what is in the repo and puts the ROM under Releases.
set -uo pipefail
say() { echo "$*" | tee -a "${GITHUB_STEP_SUMMARY:-/dev/null}"; }
about() { python3 -c "import json; print(json.load(open('upc-github/game.json'))['$1'])"; }
name=$(about file); target=$(about target)
sudo apt-get update -qq
sudo apt-get install -y -qq --no-install-recommends build-essential binutils-arm-none-eabi gcc-arm-none-eabi libnewlib-arm-none-eabi libpng-dev python3 > /dev/null || { say "The build tools wouldn't install. Run it again in a while."; exit 1; }
if ! make -j"$(nproc)" "$target" RELEASE=1 > "$RUNNER_TEMP/build.log" 2>&1; then
  tail -60 "$RUNNER_TEMP/build.log"
  say "### It didn't build"
  say "These lines say what's wrong. The start of each is the file and the line:"
  say '```'
  say "$(grep -iE 'error|undefined reference|will not fit|overflowed|No rule' "$RUNNER_TEMP/build.log" | head -20)"
  say '```'
  say "The last game that did build is still under Releases."
  exit 1
fi
rom=$(ls -t ./*-release.gba ./*.gba 2>/dev/null | head -1)
cp "$rom" "$RUNNER_TEMP/$name.gba"
say "### $name.gba is ready"
say "It's under Releases. It was made from: $(git log -1 --format=%s)"
gh release delete build --yes --cleanup-tag > /dev/null 2>&1
gh release create build "$RUNNER_TEMP/$name.gba" --target "$(git rev-parse HEAD)" --title "$(about name)" --notes "The newest build, made from: $(git log -1 --format='%s (%h)')"
