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
if scenario in ('bookshelf','citations'):
    project=Path(base)/'project'
    (project/'fatura.txt').write_text('A água do mês de março custou 42 euros.')
    # Duas páginas com texto selecionável, sem dependências nem ficheiros privados.
    objects=['<< /Type /Catalog /Pages 2 0 R >>',
             '<< /Type /Pages /Kids [4 0 R 6 0 R] /Count 2 >>',
             '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>']
    for number,line in enumerate(('Contrato de compra da loja do Porto.',
                                  'A garantia da chaleira termina em 17 de setembro de 2029.')):
        objects.append('<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents %d 0 R >>'%(5+number*2))
        stream='BT /F1 14 Tf 50 710 Td ('+line+') Tj ET'
        objects.append('<< /Length %d >>\nstream\n%s\nendstream'%(len(stream),stream))
    pdf='%PDF-1.4\n'
    entries='0000000000 65535 f \n'
    for i,body in enumerate(objects,1):
        entries+='%010d 00000 n \n'%len(pdf)
        pdf+='%d 0 obj\n%s\nendobj\n'%(i,body)
    start=len(pdf)
    pdf+='xref\n0 8\n'+entries+'trailer\n<< /Size 8 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n'%start
    (project/'contrato.pdf').write_bytes(pdf.encode('ascii'))

s=Path('tests/window.js').read_text()
if scenario=='models':
    import json, os
    expected=os.getenv('ORCHARD_WINDOW_MODELS')
    if expected:
        s='window.expectedModels='+json.dumps(expected.split(','))+';\n'+s
if scenario:
    s=s.replace('//SCENARIO',Path('tests/'+scenario+'.js').read_text().replace('ROOT_FOLDER',str(Path(base).resolve()/'project')))
Path(base,'test.js').write_text(s)
PY
export ORCHARD_LANGUAGE=pt
case "${1:-}" in en_*) export ORCHARD_LANGUAGE=en ;; esac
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
