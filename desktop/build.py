"""Empacotar o Orchard AI localmente no Windows x64 ou no Linux x64."""
from importlib.metadata import distribution
from pathlib import Path
import platform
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
VERSION = '2.2.1'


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
    shutil.copyfile(ROOT / 'ui/markdown-it-LICENSE.txt', target / 'markdown-it.txt')
    for package in ('pypdf', 'certifi', 'PyInstaller'):
        dist = distribution(package)
        license_file = next(f for f in dist.files if f.name in ('LICENSE', 'COPYING.txt'))
        shutil.copyfile(dist.locate_file(license_file), target / f'{package}-{dist.version}.txt')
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


def main():
    if (sys.platform not in ('win32', 'linux') or sys.version_info[:2] != (3, 12)
            or platform.machine().lower() not in ('amd64', 'x86_64') or struct.calcsize('P') != 8):
        raise SystemExit('Compila com Python 3.12 x64 no Windows ou Linux de destino.')
    windows = sys.platform == 'win32'
    WORK.mkdir(parents=True, exist_ok=True)
    args = [
        sys.executable, '-I', '-m', 'PyInstaller', '--name', DIST.name,
        '--onedir', '--console', '--noupx', '--noconfirm', '--clean',
        '--specpath', str(WORK), '--workpath', str(WORK / 'work'), '--distpath', str(DIST.parent),
        '--paths', str(ROOT), '--paths', str(ROOT / 'desktop'),
        '--add-data', f'{ROOT / "ui"}:ui',
        '--add-data', f'{ROOT / "desktop/bridge.js"}:desktop',
        '--add-data', f'{ROOT / "desktop/desktop.css"}:desktop',
        '--hidden-import', 'certifi', '--collect-data', 'certifi',
    ]
    for module in ('mlx', 'mlx_lm', 'numpy', 'AppKit', 'Foundation', 'objc'):
        args.extend(['--exclude-module', module])
    if windows:
        icon = WORK / 'OrchardAI.ico'
        windows_icon(ROOT / 'Orchard.icns', icon)
        args.extend(['--icon', str(icon)])
    subprocess.run([*args, str(ROOT / 'desktop/orchard.py')], cwd=ROOT, check=True)
    binary = DIST / ('OrchardAI.exe' if windows else 'OrchardAI')
    resources = DIST / '_internal'
    if not binary.is_file() or not (resources / 'certifi/cacert.pem').is_file():
        raise RuntimeError('Falta o executável ou a lista de certificados.')
    for file in [*ROOT.joinpath('ui').glob('*'), ROOT / 'desktop/bridge.js', ROOT / 'desktop/desktop.css']:
        if file.is_file() and (resources / file.relative_to(ROOT)).read_bytes() != file.read_bytes():
            raise RuntimeError(f'Recurso incorreto no pacote: {file.name}')
    shutil.copyfile(ROOT / 'desktop/README.md', DIST / 'README.md')
    shutil.copyfile(ROOT / 'icon.svg', DIST / 'OrchardAI.svg')
    licenses(DIST / 'licenses')
    print(package(DIST, windows))


if __name__ == '__main__':
    main()
