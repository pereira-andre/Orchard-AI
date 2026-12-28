"""Componentes opcionais do primeiro arranque.

O inventário nunca inicia programas. O serviço chama install apenas após a
aprovação do plano. A interface indica IDs, nunca executáveis ou argumentos.
"""
from orchard_language import tr
import ctypes
import os
from pathlib import Path
import stat
import subprocess
import sys

import pc_media


_PKEXEC = '/usr/bin/pkexec'
_WINGET_ID = 'tesseract-ocr.tesseract'
_WINGET_VERSION = '5.5.6'
_FAMILY = 'Microsoft.DesktopAppInstaller_8wekyb3d8bbwe'
_MANAGERS = {
    'APT': ('/usr/bin/apt-get', '-y', '--no-remove', '--no-upgrade', '--no-install-recommends', 'install'),
    'DNF': ('/usr/bin/dnf', '-y', 'install'),
    'pacman': ('/usr/bin/pacman', '-S', '--needed', '--noconfirm'),
}
_OCR_PACKAGES = {
    'APT': ('tesseract-ocr', 'tesseract-ocr-por', 'tesseract-ocr-eng'),
    'DNF': ('tesseract', 'tesseract-langpack-por', 'tesseract-langpack-eng'),
    'pacman': ('tesseract', 'tesseract-data-por', 'tesseract-data-eng'),
}
_PACKAGES = {'voice': ('espeak-ng',), 'sandbox': ('bubblewrap', 'bash')}


def _winget():
    """Localizar o pacote da Microsoft registado para esta conta, sem procurar no PATH."""
    if sys.platform != 'win32':
        return None
    try:
        # GetPackagesByPackageFamily inclui também pacotes de recursos.
        kernel = ctypes.WinDLL('kernel32')
        family = kernel.GetPackagesByPackageFamily
        location = kernel.GetPackagePathByFullName
        uint, string = ctypes.c_uint32, ctypes.c_wchar_p
        family.argtypes = [string, ctypes.POINTER(uint), ctypes.POINTER(string),
                           ctypes.POINTER(uint), string]
        location.argtypes = [string, ctypes.POINTER(uint), string]
        count, length = uint(), uint()
        insufficient = 122  # ERROR_INSUFFICIENT_BUFFER
        if family(_FAMILY, count, None, length, None) != insufficient:
            return None
        names = (string * count.value)()
        buf = ctypes.create_unicode_buffer(length.value)
        if family(_FAMILY, count, names, length, buf) != 0:
            return None
        for name in names:
            if not name or not name.endswith('_x64__8wekyb3d8bbwe'):
                continue
            size = uint()
            if location(name, size, None) != insufficient:
                continue
            folder = ctypes.create_unicode_buffer(size.value)
            if location(name, size, folder) == 0:
                root = Path(folder.value)
                exe = root / 'winget.exe'
                if root.is_absolute() and root.name == name and exe.is_file() and not exe.is_symlink():
                    return str(exe)
    except (OSError, AttributeError, ValueError):
        pass
    return None


def _trusted(program):
    """Recusar binários do sistema graváveis por outros utilizadores."""
    try:
        file = Path(program).resolve(strict=True)
        for part in (file, *file.parents):
            st = part.stat()
            if st.st_uid != 0 or st.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
                return False
        return file.is_file() and os.access(file, os.X_OK)
    except (OSError, RuntimeError):
        return False


def _linux_manager():
    if sys.platform != 'linux' or os.geteuid() == 0 or not _trusted(_PKEXEC):
        return None
    return next((name for name, args in _MANAGERS.items() if _trusted(args[0])), None)


def _packages(manager, key):
    return _OCR_PACKAGES[manager] if key == 'ocr' else _PACKAGES[key]


def _ocr_data(exe):
    folders = [exe.parent / 'tessdata']
    if sys.platform == 'linux' and not folders[0].is_dir():
        folders += [Path('/usr/share') / rel for rel in (
            'tessdata', 'tesseract/tessdata', 'tesseract-ocr/5/tessdata',
            'tesseract-ocr/4.00/tessdata', 'tesseract-ocr/tessdata')]
    return any((folder / f'{lang}.traineddata').is_file()
               for folder in folders for lang in ('por', 'eng'))


def _options():
    windows = sys.platform == 'win32'
    winget = _winget() if windows else None
    manager = _linux_manager() if not windows else None
    rows = []

    def add(key, title, description, installed, manual):
        available = False
        if installed:
            method = tr('Detetado neste computador.', 'Detected on this computer.')
        elif manager and key in ('ocr', 'voice', 'sandbox'):
            packages = ', '.join(_packages(manager, key))
            method = tr(f'{manager} · {packages} e dependências dos repositórios do sistema. Requer autorização do administrador.', f'{manager} · {packages} and dependencies from the system repositories. Administrator approval required.')
            available = True
        elif winget and key == 'ocr':
            method = (tr(f'WinGet · {_WINGET_ID} {_WINGET_VERSION} do projeto Tesseract no GitHub, '
                      'com português e inglês. O Windows pode pedir autorização de administrador.',
                         f'WinGet · {_WINGET_ID} {_WINGET_VERSION} from the Tesseract project on GitHub, with English and Portuguese. Windows may request administrator approval.'))
            available = True
        else:
            method = manual
        rows.append(dict(id=key, title=title, description=description, installed=bool(installed),
                         available=available, method=method))

    ocr = pc_media._tesseract()
    if ocr and not _ocr_data(ocr):
        # O binário personalizado teria prioridade sobre uma segunda instalação.
        rows.append(dict(id='ocr', title='Tesseract OCR', description=tr('Reconhecer texto em imagens e digitalizações.', 'Recognize text in images and scans.'),
                         installed=False, available=False,
                         method=tr('Tesseract detetado. Adiciona por.traineddata ou eng.traineddata à pasta tessdata.', 'Tesseract detected. Add eng.traineddata or por.traineddata to the tessdata folder.')))
    else:
        add('ocr', 'Tesseract OCR', tr('Reconhecer texto em imagens e digitalizações.', 'Recognize text in images and scans.'), bool(ocr),
            tr('Instala o Tesseract com português ou inglês. ', 'Install Tesseract with English or Portuguese language data. ') +
            (tr('Para a instalação automática, atualiza o Instalador de Aplicações da Microsoft.', 'For automatic installation, update Microsoft App Installer.') if windows else
             tr('Para instalar aqui precisas de polkit e de APT, DNF ou pacman.', 'Installation requires polkit and APT, DNF or pacman.')))
    if not windows:
        add('voice', tr('Leitura em voz alta', 'Read aloud'), tr('Ouvir as respostas em português.', 'Listen to responses in English.'),
            os.access('/usr/bin/espeak-ng', os.X_OK), tr('Instala espeak-ng com o gestor de pacotes da distribuição.', 'Install espeak-ng using your distribution’s package manager.'))
        add('sandbox', tr('Terminal isolado', 'Isolated terminal'), tr('Executar Bash e testes em cópias de trabalho isoladas.', 'Run Bash and tests in isolated working copies.'),
            os.access('/usr/bin/bwrap', os.X_OK) and os.access('/bin/bash', os.X_OK),
            tr('Instala bubblewrap e Bash e confirma que o sistema permite espaços de nomes de utilizador.', 'Install bubblewrap and Bash and check that your system allows user namespaces.'))
    docker = (Path(os.environ.get('ProgramFiles', r'C:\Program Files')) / 'Docker/Docker/resources/bin/docker.exe'
              if windows else Path('/usr/bin/docker'))
    add('docker', 'Docker', tr('Para Bash e testes isolados. Requer imagens locais de Python ou Node.', 'For Bash and isolated tests. Requires local Python or Node images.'),
        docker.is_absolute() and docker.is_file(),
        tr('Instala o Docker com contentores Linux e prepara as imagens como indicado no guia do Orchard.', 'Install Docker with Linux containers and prepare the images as described in the Orchard guide.'))
    add('art', tr('Criação de imagens', 'Image creation'), tr('Gerar imagens locais com Stable Diffusion.', 'Generate images locally with Stable Diffusion.'), bool(pc_media._art_paths()),
        tr('Instala sd-cli e um modelo SD 1.5 na pasta Art, conforme o guia do Orchard.', 'Install sd-cli and an SD 1.5 model in the Art folder as described in the Orchard guide.'))
    return rows, winget, manager


def inventory():
    if sys.platform not in ('win32', 'linux'):
        return []
    return _options()[0]


def install(ids, cancel, progress):
    if (type(ids) is not list or any(type(key) is not str for key in ids) or
            len(set(ids)) != len(ids) or sys.platform not in ('win32', 'linux')):
        raise ValueError(tr('Seleção de componentes inválida.', 'Invalid component selection.'))
    if cancel.is_set():
        raise ValueError(tr('Instalação cancelada.', 'Installation canceled.'))
    rows, winget, manager = _options()
    items = {row['id']: row for row in rows}
    if any(key not in items or not items[key]['available'] and not items[key]['installed'] for key in ids):
        raise ValueError(tr('Componente indisponível. Volta a verificar a configuração.', 'Component unavailable. Check your setup again.'))
    pending = [row['id'] for row in rows if row['id'] in ids and not row['installed']]
    if not pending:
        return
    if sys.platform == 'win32' and winget and pending == ['ocr']:
        args = [winget, 'install', '--source', 'winget', '--exact', '--id', _WINGET_ID,
                '--version', _WINGET_VERSION, '--silent', '--no-upgrade', '--disable-interactivity',
                '--custom', '/LANGUAGES=por']
        env = os.environ.copy()
        env['PATH'] = str(Path(env.get('SystemRoot', r'C:\Windows')) / 'System32')
        cwd = str(Path(winget).parent)
    elif sys.platform == 'linux' and manager in _MANAGERS:
        args = [_PKEXEC, '--disable-internal-agent', *_MANAGERS[manager]]
        for key in pending:
            args.extend(_packages(manager, key))
        # Não propagar LD_LIBRARY_PATH do PyInstaller nem configurações de pacotes.
        env = {'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'LANG': 'C.UTF-8'}
        cwd = '/'
    else:
        raise ValueError(tr('Não encontrei o instalador do sistema.', 'System installer not found.'))
    progress(tr('A instalar ', 'Installing ') + ', '.join(items[key]['title'] for key in pending) +
             tr('. Confirma o pedido do sistema. A transação em curso tem de terminar.', '. Confirm the system prompt. The current transaction must finish.'))
    if cancel.is_set():
        raise ValueError(tr('Instalação cancelada.', 'Installation canceled.'))
    try:
        # Interromper um gestor de pacotes durante a escrita pode danificar a instalação.
        result = subprocess.run(args, cwd=cwd, env=env, shell=False, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except OSError:
        raise ValueError(tr('Não consegui iniciar o instalador do sistema. Verifica as permissões.', 'Could not start the system installer. Check permissions.')) from None
    if result.returncode:
        if manager and result.returncode in (126, 127):
            raise ValueError(tr('Autorização recusada ou agente gráfico do polkit indisponível.', 'Authorization denied or the graphical polkit agent is unavailable.'))
        raise ValueError(tr('O instalador do sistema não concluiu a operação. Verifica a ligação e as permissões.', 'The system installer could not finish. Check your connection and permissions.'))
    installed = {row['id'] for row in inventory() if row['installed']}
    if not installed.issuperset(pending):
        raise ValueError(tr('Não consegui confirmar os componentes instalados. Volta a verificar a configuração.', 'Could not confirm the installed components. Check your setup again.'))
    if cancel.is_set():
        raise ValueError(tr('A instalação dos componentes do sistema terminou antes do cancelamento.', 'Installation of system components finished before cancellation.'))
