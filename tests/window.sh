#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
tmp="$(mktemp -d "$PWD/build-test/scenario.XXXXXX")"
mkdir -p "$tmp/project"
if [[ "${1:-}" == studio ]]; then /usr/bin/sips -s format png Orchard.icns --out "$tmp/project/pomar.png" >/dev/null; fi
echo 'O ingrediente especial do bolo é o cardamomo.' > "$tmp/project/receita.txt"
python3 - "$tmp" "${1:-}" <<'PY'
from pathlib import Path
import sys
base,scenario=sys.argv[1:]
s=Path('tests/window.js').read_text()
if scenario:
    s=s.replace('//SCENARIO',Path('tests/'+scenario+'.js').read_text().replace('ROOT_FOLDER',str(Path(base).resolve()/'project')))
Path(base,'test.js').write_text(s)
PY
export ORCHARD_TEST_JS="$tmp/test.js"
export ORCHARD_TEST_SHOT="$tmp/shot.png"
export ORCHARD_TEST_DATA="$tmp/support"
export ORCHARD_TEST_HIDDEN=1
'build-test/Orchard AI.app/Contents/MacOS/OrchardAI' | while IFS= read -r line; do
 echo "$line"
 if [[ "$line" == SHOT* ]]; then name="${line#SHOT }"; fi
 if [[ "$line" == SCREENSHOT_OK ]]; then /usr/bin/sips -Z 1160 "$tmp/shot.png" --out "$PWD/build-test/$name.png" >/dev/null; fi
done
echo "$tmp"
