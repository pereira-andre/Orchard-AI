#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
python="$HOME/Library/Application Support/Orchard Works/Pilotagem/v4/mlx/bin/python"
if [[ ! -x "$python" ]]; then
    echo "Falta o Python local do Orchard. Mantive a instalação atual."
    exit 1
fi
echo "Orchard AI 1.4 · Atualização local"
echo "A versão 1.3 será guardada para recuperação. As conversas e os modelos mantêm-se."
echo "Fecha o Orchard AI com ⌘Q antes de continuar."
read -r -p "Escreve INSTALAR para atualizar e abrir a versão 1.4 ou carrega em Enter para cancelar. " answer
if [[ "$answer" != INSTALAR ]]; then
    echo "Instalação cancelada."
    exit 0
fi
if /usr/bin/pgrep -x OrchardAI >/dev/null; then
    echo "O Orchard AI ainda está aberto. Fecha-o e volta a executar este instalador."
    exit 1
fi
"$python" -I -B -u - <<'PY'
import hashlib, subprocess, sys, tempfile, time
from pathlib import Path
archive=Path('Orchard-AI-1.4.zip')
expected='b1ac1252530bf2c2786e28c9bbffc907d816f8b172e15c0dd65e1105050211f3'
if hashlib.sha256(archive.read_bytes()).hexdigest()!='6f655a17ea7905889836dff77347a7c72b6c96f7237a7878328024368529feb6':
    sys.exit('O pacote foi alterado. Instalação cancelada.')
with tempfile.TemporaryDirectory() as folder:
    subprocess.run(['/usr/bin/ditto','-x','-k',archive,folder],check=True)
    package=Path(folder).resolve()/'Orchard AI.app'
    sys.path.insert(0,str(package/'Contents/Resources'))
    import versions
    versions.validate(package)
    if versions.digest(versions.TARGET)!='a46e49340c8a4cb14cfcc66b7e4ab6f7e2ec800b1b6a071407653ba6cd83d423':
        sys.exit('A aplicação instalada já não é a versão 1.3 prevista. Mantive a versão atual.')
    versions.install(package,expected,versions.BASE,watch=False)
    record=versions._record(versions.BASE)
    try:
        subprocess.run(['/usr/bin/open',versions.TARGET],check=True,timeout=15)
        print('A confirmar o arranque da nova versão…')
        for _ in range(90):
            if (record[0]/'confirmada').is_file():
                print('Orchard AI 1.4 instalado. Abre Conversa → Desenvolver o Orchard AI.')
                break
            time.sleep(1)
        else:
            raise TimeoutError('O novo arranque não foi confirmado.')
    except BaseException:
        with versions._locked(versions.BASE):
            if record==versions._record(versions.BASE) and not (record[0]/'confirmada').is_file():
                print(versions._restore(record))
        raise
PY
