"""Serviço privado da aplicação. Transporte apenas pelas duas pipes da janela."""
from contextlib import contextmanager
import os
from pathlib import Path
import runpy
import sys

ROOT = Path(sys._MEIPASS) if getattr(sys,'frozen',False) else Path(__file__).resolve().parents[1]
if not getattr(sys,'frozen',False):
    sys.path.insert(0,str(ROOT))
    sys.path.insert(0,str(ROOT / "desktop"))

import backend
from orchard_language import tr

def data_folder():
    if os.name == 'nt':
        root = Path(os.environ.get('LOCALAPPDATA') or Path.home()/'AppData/Local')
        return root/'Orchard AI'
    root = Path(os.environ.get('XDG_DATA_HOME') or Path.home()/'.local/share')
    return (root if root.is_absolute() else Path.home()/'.local/share')/'orchard-ai'


@contextmanager
def session(base):
    base.mkdir(mode=0o700,parents=True,exist_ok=True)
    if base.is_symlink() or base.is_junction() or not base.is_dir():
        raise ValueError(tr('Pasta de dados inválida.', 'Invalid data folder.'))
    lock = base / '.session'
    if lock.is_symlink() or lock.is_junction() or (lock.exists() and (not lock.is_file() or lock.stat().st_nlink != 1)):
        raise ValueError(tr('Ficheiro de sessão inválido.', 'Invalid session file.'))
    with lock.open('a+b') as handle:
        try:
            if os.name == 'nt':
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(),fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise ValueError(tr('Já existe uma sessão do Orchard. Fecha-a antes de voltar a abrir.', 'An Orchard session is already running. Close it before reopening Orchard.')) from None
        yield


def main():
    os.umask(0o077)
    if getattr(sys,'frozen',False):
        import certifi
        os.environ.setdefault('SSL_CERT_FILE',certifi.where())
    try:
        # monitor.fetch usa o próprio executável com os argumentos de Python
        # isolado. No pacote só é permitido iniciar este módulo fixo.
        import monitor
        if getattr(sys,'frozen',False) and sys.argv[1:] == ['-I','-B',str(Path(monitor.__file__).resolve())]:
            runpy.run_module('monitor', run_name='__main__')
        elif sys.argv[1:] == ['--self-test']:
            from selftest import run
            run(sys.modules[__name__])
        else:
            sys.stdin.reconfigure(encoding='utf-8')
            sys.stdout.reconfigure(encoding='utf-8', line_buffering=True)
            base = data_folder()
            with session(base):
                backend.Desktop(base, backend.service.emit).run()
    except KeyboardInterrupt:
        return
    except Exception as exc:
        print(tr('Não foi possível iniciar o Orchard.', 'Could not start Orchard.'),exc,file=sys.stderr,flush=True)
        raise SystemExit(1)


if __name__ == '__main__':
    main()
