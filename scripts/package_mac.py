"""Verificar o pacote Apple Silicon e gerar o instalador com as somas reais."""
import hashlib
from pathlib import Path
import plistlib
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
import versions
import continuity_update


def package():
    if sys.platform != 'darwin':
        raise SystemExit('Executa a preparação do pacote no macOS.')
    app = root / 'build' / 'Orchard AI.app'
    versions.validate(app)
    expected = versions.digest(app)
    version = plistlib.loads((app / 'Contents/Info.plist').read_bytes())['CFBundleShortVersionString']
    if version != continuity_update.CURRENT or version != '3.6.0':
        raise ValueError('Confere a versão da aplicação e do instalador.')
    out = root / 'artifacts'
    out.mkdir(exist_ok=True)
    archive = out / f'Orchard-AI-{version}-Mac-arm64.zip'
    subprocess.run(['/usr/bin/ditto','-c','-k','--keepParent','--norsrc',str(app),str(archive)],check=True)
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run(['/usr/bin/ditto','-x','-k',str(archive),folder],check=True)
        copy = Path(folder).resolve() / app.name
        versions.validate(copy)
        if versions.digest(copy) != expected:
            raise ValueError('O conteúdo mudou durante a compressão.')
        if (copy / 'Contents/Resources/ui/Orchard-AI-LICENSE.txt').read_bytes() != (root / 'LICENSE.txt').read_bytes():
            raise ValueError('Falta o aviso de direitos de autor.')
    source = (root / 'scripts/mac-upgrade.command.in').read_text(encoding='utf-8')
    source = source.replace('@DIGEST@', expected).replace('@SHA256@', hashlib.sha256(archive.read_bytes()).hexdigest())
    script = out / f'Instalar-Orchard-AI-{version}.command'
    script.write_text(source, encoding='utf-8')
    script.chmod(0o755)
    subprocess.run(['/bin/bash','-n',str(script)],check=True)
    compile(source.split("<<'PY'\n",1)[1].rsplit('\nPY',1)[0],str(script),'exec')
    print(archive.name,expected)


if __name__ == '__main__':
    package()
