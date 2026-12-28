#!/bin/bash
# build.sh SDK SITE KEYSTORE OUT.apk [APP]: the Android app, with nothing but the SDK's own programs and a JDK.
# APP: a folder with another app's AndroidManifest.xml and res, on the same Java (app/hardmode/android)
# SDK: a folder with build-tools (aapt2, d8 ...) and a platform's android.jar somewhere in it    SITE: what app/tools/make_app.py made
set -euo pipefail
here=$(dirname "$(realpath "$0")"); sdk=$(realpath "$1"); site=$(realpath "$2"); keys=$(realpath "$3"); out=$(realpath -m "$4"); app=$(realpath "${5:-$here}")
tools=$(dirname "$(find "$sdk" -name aapt2 -type f | sort | tail -1)"); jar=$(find "$sdk" -name android.jar -path '*android-35*' | head -1)
work=$(mktemp -d); trap 'rm -rf "${work:?}"' EXIT
mkdir -p "$work/res/drawable" "$work/classes" "$work/assets"
cp -r "$app/res/." "$work/res/"; cp "$site/icon.png" "$work/res/drawable/icon.png"; cp "$here/small.png" "$work/res/drawable/small.png"
cp -r "$site" "$work/assets/site"; rm -f "$work/assets/site/sw.js"
"$tools/aapt2" compile --dir "$work/res" -o "$work/res.zip"
"$tools/aapt2" link -o "$work/app.apk" -I "$jar" --manifest "$app/AndroidManifest.xml" --custom-package au.xbaconator.upgrade -A "$work/assets" -0 .gz -0 .zip -0 .woff2 --java "$work/gen" "$work/res.zip"
javac -nowarn -source 17 -target 17 -cp "$jar" -d "$work/classes" $(find "$here/src" "$work/gen" -name '*.java') 2>&1 | grep -v "warning\|^Picked\|Note:" || true
"$tools/d8" --release --min-api 26 --lib "$jar" --output "$work" $(find "$work/classes" -name '*.class')
(cd "$work" && zip -q app.apk classes.dex)
"$tools/zipalign" -f -p 4 "$work/app.apk" "$work/aligned.apk"
"$tools/apksigner" sign --ks "$keys" --ks-pass env:KEYPASS --out "$out" "$work/aligned.apk"
"$tools/apksigner" verify "$out"; ls -la "$out"
