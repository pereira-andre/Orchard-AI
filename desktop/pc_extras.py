"""Componentes opcionais do primeiro arranque.

O inventário nunca inicia programas. O serviço chama install apenas após a
aprovação do plano. A interface indica IDs, nunca executáveis ou argumentos.
"""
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
            method = 'Detetado neste computador.'
        elif manager and key in ('ocr', 'voice', 'sandbox'):
            packages = ', '.join(_packages(manager, key))
            method = f'{manager} · {packages} e dependências dos repositórios do sistema. Requer autorização do administrador.'
            available = True
        elif winget and key == 'ocr':
            method = (f'WinGet · {_WINGET_ID} {_WINGET_VERSION} do projeto Tesseract no GitHub, '
                      'com português e inglês. O Windows pode pedir autorização de administrador.')
            available = True
        else:
            method = manual
        rows.append(dict(id=key, title=title, description=description, installed=bool(installed),
                         available=available, method=method))

    ocr = pc_media._tesseract()
    if ocr and not _ocr_data(ocr):
        # O binário personalizado teria prioridade sobre uma segunda instalação.
        rows.append(dict(id='ocr', title='Tesseract OCR', description='Reconhecer texto em imagens e digitalizações.',
                         installed=False, available=False,
                         method='Tesseract detetado. Adiciona por.traineddata ou eng.traineddata à pasta tessdata.'))
    else:
        add('ocr', 'Tesseract OCR', 'Reconhecer texto em imagens e digitalizações.', bool(ocr),
            'Instala o Tesseract com português ou inglês. ' +
            ('Para a instalação automática, atualiza o Instalador de Aplicações da Microsoft.' if windows else
             'Para instalar aqui precisas de polkit e de APT, DNF ou pacman.'))
    if not windows:
        add('voice', 'Leitura em voz alta', 'Ouvir as respostas em português.',
            os.access('/usr/bin/espeak-ng', os.X_OK), 'Instala espeak-ng com o gestor de pacotes da distribuição.')
        add('sandbox', 'Terminal isolado', 'Executar Bash e testes em cópias de trabalho isoladas.',
            os.access('/usr/bin/bwrap', os.X_OK) and os.access('/bin/bash', os.X_OK),
            'Instala bubblewrap e Bash e confirma que o sistema permite espaços de nomes de utilizador.')
    docker = (Path(os.environ.get('ProgramFiles', r'C:\Program Files')) / 'Docker/Docker/resources/bin/docker.exe'
              if windows else Path('/usr/bin/docker'))
    add('docker', 'Docker', 'Para Bash e testes isolados. Requer imagens locais de Python ou Node.',
        docker.is_absolute() and docker.is_file(),
        'Instala o Docker com contentores Linux e prepara as imagens como indicado no guia do Orchard.')
    add('art', 'Criação de imagens', 'Gerar imagens locais com Stable Diffusion.', bool(pc_media._art_paths()),
        'Instala sd-cli e um modelo SD 1.5 na pasta Art, conforme o guia do Orchard.')
    return rows, winget, manager


def inventory():
    if sys.platform not in ('win32', 'linux'):
        return []
    return _options()[0]


def install(ids, cancel, progress):
    if (type(ids) is not list or any(type(key) is not str for key in ids) or
            len(set(ids)) != len(ids) or sys.platform not in ('win32', 'linux')):
        raise ValueError('Seleção de componentes inválida.')
    if cancel.is_set():
        raise ValueError('Instalação cancelada.')
    rows, winget, manager = _options()
    items = {row['id']: row for row in rows}
    if any(key not in items or not items[key]['available'] and not items[key]['installed'] for key in ids):
        raise ValueError('Componente indisponível. Volta a verificar a configuração.')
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
        raise ValueError('Não encontrei o instalador do sistema.')
    progress('A instalar ' + ', '.join(items[key]['title'] for key in pending) +
             '. Confirma o pedido do sistema. A transação em curso tem de terminar.')
    if cancel.is_set():
        raise ValueError('Instalação cancelada.')
    try:
        # Interromper um gestor de pacotes durante a escrita pode danificar a instalação.
        result = subprocess.run(args, cwd=cwd, env=env, shell=False, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except OSError:
        raise ValueError('Não consegui iniciar o instalador do sistema. Verifica as permissões.') from None
    if result.returncode:
        if manager and result.returncode in (126, 127):
            raise ValueError('Autorização recusada ou agente gráfico do polkit indisponível.')
        raise ValueError('O instalador do sistema não concluiu a operação. Verifica a ligação e as permissões.')
    installed = {row['id'] for row in inventory() if row['installed']}
    if not installed.issuperset(pending):
        raise ValueError('Não consegui confirmar os componentes instalados. Volta a verificar a configuração.')
    if cancel.is_set():
        raise ValueError('A instalação dos componentes do sistema terminou antes do cancelamento.')
