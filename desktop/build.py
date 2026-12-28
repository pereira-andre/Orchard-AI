"""Empacotar o Orchard AI localmente no Windows x64 ou no Linux x64."""
from importlib.metadata import distribution
from pathlib import Path
import hashlib
import os
import platform
import urllib.request
from render import render, VERSION
import shutil
import struct
import subprocess
import sys
import sysconfig
import tarfile
import zipfile


ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'build' / 'desktop'
DIST = ROOT / 'dist' / 'OrchardAI'
ARTIFACTS = ROOT / 'artifacts'



def windows_icon(source, target):
    """Reutilizar os PNG do ícone do projeto, sem conversor ou biblioteca gráfica."""
    raw = source.read_bytes()
    if raw[:4] != b'icns' or int.from_bytes(raw[4:8], 'big') != len(raw):
        raise ValueError('Ícone ICNS inválido.')
    pos = 8
    images = {}
    while pos < len(raw):
        size = int.from_bytes(raw[pos+4:pos+8], 'big')
        if size < 8 or pos + size > len(raw):
            raise ValueError('Entrada inválida no ícone ICNS.')
        data = raw[pos+8:pos+size]
        pos += size
        if data.startswith(b'\x89PNG\r\n\x1a\n'):
            width, height = struct.unpack_from('>II', data, 16)
            if width == height and 0 < width <= 256:
                images[width] = data
    if 256 not in images:
        raise ValueError('Falta o ícone de 256 píxeis.')
    offset = 6 + len(images) * 16
    with target.open('wb') as out:
        out.write(struct.pack('<HHH', 0, 1, len(images)))
        for size, data in sorted(images.items()):
            # O formato ICO representa 256 com o valor zero.
            out.write(struct.pack('<BBBBHHII', size % 256, size % 256, 0, 0, 1, 32, len(data), offset))
            offset += len(data)
        for size in sorted(images):
            out.write(images[size])


def licenses(target):
    target.mkdir(exist_ok=True)
    shutil.copyfile(ROOT / 'LICENSE.txt', target / 'Orchard-AI-LICENSE.txt')
    shutil.copyfile(ROOT / 'ui/markdown-it-LICENSE.txt', target / 'markdown-it.txt')
    for package in ('pypdf', 'certifi', 'PyInstaller','pillow','pillow-heif','pypdfium2','striprtf',
                    'PyNaCl','cryptography','cffi','pycparser', *(['Send2Trash','zstandard'] if sys.platform=='linux' else [])):
        dist = distribution(package)
        folder = target / f'{package}-{dist.version}'
        folder.mkdir(exist_ok=True)
        for f in dist.files:
            if ('licenses' in f.parts or f.name.lower().startswith(('license','copying','notice'))) and not f.name.endswith('.py'):
                out = folder.joinpath(*f.parts[1:])
                out.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(dist.locate_file(f),out)
        if not any(folder.iterdir()):
            raise RuntimeError(f'Falta a licença de {package}.')
    folders = [Path(sys.base_prefix), Path(sysconfig.get_path('stdlib'))]
    license_file = next(folder / 'LICENSE.txt' for folder in folders if (folder / 'LICENSE.txt').is_file())
    shutil.copyfile(license_file, target / 'Python.txt')


def package(bundle, windows):
    """Guardar a pasta completa. O executável depende do diretório _internal."""
    ARTIFACTS.mkdir(exist_ok=True)
    label = 'Windows-x64.zip' if windows else 'Linux-x64.tar.gz'
    path = ARTIFACTS / f'Orchard-AI-{VERSION}-{label}'
    if windows:
        with zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
            for file in sorted(bundle.rglob('*')):
                if file.is_file():
                    archive.write(file, file.relative_to(bundle.parent))
    else:
        binary = bundle / 'OrchardAI'
        binary.chmod(0o755)
        with tarfile.open(path, 'w:gz') as archive:
            archive.add(bundle, arcname=bundle.name)
    return path


def speech(windows, target):
    # Os dois ficheiros de distribuição são verificados antes da extração.
    def download(name,url,digest):
        dest = WORK / name
        if not dest.is_file():
            with urllib.request.urlopen(url,timeout=90) as r, dest.open('wb') as out:
                shutil.copyfileobj(r,out)
        if hashlib.sha256(dest.read_bytes()).hexdigest()!=digest:
            dest.unlink()
            raise ValueError(f'Falha de integridade em {name}.')
        return zipfile.ZipFile(dest)

    if windows:
        wheel = ('c0/4c/deb0861f7da9696f8a255f1731bb73e9412cca29c4b3888a3fcb2a930a59/vosk-0.3.45-py3-none-win_amd64.whl',
                 '6994ddc68556c7e5730c3b6f6bad13320e3519b13ce3ed2aa25a86724e7c10ac')
    else:
        wheel = ('fc/ca/83398cfcd557360a3d7b2d732aee1c5f6999f68618d1645f38d53e14c9ff/'
                 'vosk-0.3.45-py3-none-manylinux_2_12_x86_64.manylinux2010_x86_64.whl',
                 '25e025093c4399d7278f543568ed8cc5460ac3a4bf48c23673ace1e25d26619f')
    target.mkdir(exist_ok=True)
    with download('vosk.whl','https://files.pythonhosted.org/packages/'+wheel[0],wheel[1]) as archive:
        for name in archive.namelist():
            if name.endswith(('.dll','.so','LICENSE','COPYING')):
                (target / Path(name).name).write_bytes(archive.read(name))
    model = 'vosk-model-small-pt-0.3'
    with download('pt.zip','https://alphacephei.com/vosk/models/'+model+'.zip',
                  '6e1ce909032e1afa7a88e68a3d628ecafff302bdf195befab308826c395e93b7') as archive:
        archive.extractall(target)
    (target / model).rename(target / 'pt')
    english = 'vosk-model-small-en-us-0.15'
    with download('en.zip','https://alphacephei.com/vosk/models/'+english+'.zip',
                  '30f26242c4eb449f948e42cb302dd7a686cb29a3423a8367f99ff41780942498') as archive:
        archive.extractall(target)
    (target / english).rename(target / 'en')
    shutil.copyfile(ROOT / 'desktop/Apache-2.0.txt',target / 'Apache-2.0.txt')
    (target / 'NOTICE.txt').write_text('Vosk API 0.3.45, vosk-model-small-pt-0.3, vosk-model-small-en-us-0.15. Alpha Cephei. '
        'Apache License 2.0. https://alphacephei.com/vosk/models',encoding='utf-8')


def main():
    if (sys.platform not in ('win32', 'linux') or sys.version_info[:2] != (3, 12)
            or platform.machine().lower() not in ('amd64', 'x86_64') or struct.calcsize('P') != 8):
        raise SystemExit('Compila com Python 3.12 x64 no Windows ou Linux de destino.')
    windows = sys.platform == 'win32'
    WORK.mkdir(parents=True, exist_ok=True)
    args = [
        sys.executable, '-I', '-m', 'PyInstaller', '--name', 'OrchardService',
        '--onedir', '--console', '--noupx', '--noconfirm', '--clean',
        '--specpath', str(WORK), '--workpath', str(WORK / 'work'), '--distpath', str(WORK / 'service'),
        '--paths', str(ROOT), '--paths', str(ROOT / 'desktop'),
        '--collect-all','pypdfium2_raw','--collect-data','pypdfium2','--collect-all','pillow_heif',
        '--hidden-import','_pillow_heif','--hidden-import','_cffi_backend',
        '--hidden-import', 'certifi', '--collect-data', 'certifi',
    ]
    for file in ('phone.html','phone.css','phone.js'):
        args.extend(['--add-data',str(ROOT/'ui'/file)+os.pathsep+'ui'])
    for module in ('mlx', 'mlx_lm', 'numpy', 'AppKit', 'Foundation', 'objc'):
        args.extend(['--exclude-module', module])
    if windows:
        icon = WORK / 'OrchardAI.ico'
        windows_icon(ROOT / 'Orchard.icns', icon)
        args.extend(['--icon', str(icon)])
    subprocess.run([*args, str(ROOT / 'desktop/orchard.py')], cwd=ROOT, check=True)
    electron = ROOT / 'desktop/node_modules/electron/dist'
    if (electron / 'version').read_text().strip()!='45.8.2':
        raise ValueError('Verifica a instalação do Electron.')
    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(electron,DIST)
    ext = '.exe' if windows else ''
    exe = DIST / ('OrchardAI'+ext)
    (DIST / ('electron'+ext)).rename(exe)
    if windows:
        from PyInstaller.utils.win32.icon import CopyIcons
        from PyInstaller import config
        config.CONF['workpath'] = str(WORK)
        CopyIcons(str(exe), [str(icon)])
    resources = DIST / 'resources'
    (resources / 'default_app.asar').unlink(missing_ok=True)
    render(resources / 'app')
    backend = resources / 'backend'
    shutil.move(WORK / 'service/OrchardService',backend)
    if not (backend / '_internal/certifi/cacert.pem').is_file():
        raise RuntimeError('Falta a lista de certificados.')
    speech(windows, backend / '_internal/speech')
    for guide in ('README.md', 'README.pt.md'):
        shutil.copyfile(ROOT / 'desktop' / guide, DIST / guide)
    shutil.copyfile(ROOT / 'icon.svg', DIST / 'OrchardAI.svg')
    licenses(DIST / 'licenses')
    print(package(DIST, windows))


if __name__ == '__main__':
    main()
