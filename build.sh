#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
out=build
flags=(-O)
if [[ "${ORCHARD_DEBUG:-0}" == 1 ]]; then
    flags=(-Onone -D DEBUG)
    out=build-test
fi
mkdir -p "$out"
staging="$(mktemp -d "$PWD/$out/compilar.XXXXXX")"
cleanup_orchard_build() {
    if [[ -d "$staging/Anterior.app" && ! -e "$out/Orchard AI.app" ]]; then
        mv "$staging/Anterior.app" "$out/Orchard AI.app" || return
    fi
    if [[ "$staging" == "$PWD/$out/compilar."* ]]; then
        rm -R -- "$staging"
    fi
}
trap cleanup_orchard_build EXIT
app="$staging/Orchard AI.app"
resources="$app/Contents/Resources"
mkdir -p "$resources/ui" "$app/Contents/MacOS"

xcrun swiftc -swift-version 5 -target arm64-apple-macosx26.0 "${flags[@]}" -parse-as-library Mac.swift -o "$app/Contents/MacOS/OrchardAI"
plutil -lint Info.plist
cp Info.plist "$app/Contents"
if [[ "$out" == build-test ]]; then
    plutil -replace CFBundleIdentifier -string local.orchardworks.orchard-ai.debug "$app/Contents/Info.plist"
fi
cp ./*.py "$resources/"
cp desktop/ollama_local.py "$resources/"
cp -R ui/. "$resources/ui"
cp LICENSE.txt "$resources/ui/Orchard-AI-LICENSE.txt"
cp Orchard.icns "$resources/"
test -f "$resources/service.py"
test -f "$resources/ui/index.html"
xattr -cr "$app"
codesign --force --sign - --timestamp=none "$app"
codesign --verify --strict "$app"
if [[ -e "$out/Orchard AI.app" ]]; then
    mv "$out/Orchard AI.app" "$staging/Anterior.app"
fi
mv "$app" "$out/"
echo "Aplicação compilada em $PWD/$out/Orchard AI.app"
