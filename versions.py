"""Atualização local do Orchard. O supervisor usa exclusivamente a biblioteca padrão.

A troca (RENAME_SWAP) conserva a aplicação anterior no mesmo volume. Cada ponto de
recuperação pertence ao diretório exato da app nova. Um arranque de teste, o serviço
da versão antiga e um supervisor atrasado não podem confirmar ou repor outra cópia.
"""
import ctypes
import hashlib
import json
import os
import plistlib
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path

# The standalone recovery supervisor cannot import the main app.
def english():
    return os.environ.get('ORCHARD_LANGUAGE') == 'en'


def tr(pt, en):
    return en if english() else pt


BASE = Path.home() / "Library/Application Support/Orchard AI"
TARGET = Path.home() / "Applications/Orchard AI.app"
BUNDLE = "local.orchardworks.orchard-ai"
EXECUTABLE = "Contents/MacOS/OrchardAI"
INFO = "Contents/Info.plist"
OLD = "Anterior.orchard"
TIMEOUT = 180
REQUIRED = {INFO, EXECUTABLE, "Contents/_CodeSignature/CodeResources",
            "Contents/Resources/service.py", "Contents/Resources/engine.py",
            "Contents/Resources/ui/index.html", "Contents/Resources/ui/app.js"}
DIRS = {"Contents", "Contents/MacOS", "Contents/_CodeSignature", "Contents/Resources",
        "Contents/Resources/ui"}
RESOURCE = re.compile(r"Contents/Resources/(?:Orchard\.icns|[a-zA-Z0-9_]+\.py|"
                      r"ui/(?:[\w-]+/)*[\w-][\w.-]*\.(?:html|css|js|mjs|svg|txt|png|jpg|webp|woff2|json))")


def _bad_package():
    return tr("O pacote do Orchard é inválido ou contém ficheiros inesperados.", 'The Orchard package is invalid or contains unexpected files.')


def _changed_app():
    return tr("A aplicação mudou. Volta a compilar e a rever a proposta.", 'The app changed. Build again and review the proposal.')


def _unavailable():
    return tr("A versão anterior não está disponível ou foi alterada.", 'The previous version is missing or has changed.')
MODULE = Path(__file__).absolute()
# Guardar a versão já carregada. Nunca executar o supervisor vindo da candidata.
SUPERVISOR = b"" if getattr(sys, "frozen", False) else MODULE.read_bytes()


def _check(ok, message=None):
    if not ok:
        raise ValueError(message or _bad_package())


def _identity(path):
    s = path.lstat()
    _check(stat.S_ISDIR(s.st_mode))
    return f"{s.st_dev:x}-{s.st_ino:x}-{int(s.st_birthtime * 1_000_000):x}"


RUNNING = _identity(TARGET) if MODULE == TARGET / "Contents/Resources/versions.py" else None


def digest(app):
    """Associa a aprovação a todos os nomes, tipos, permissões e bytes do pacote."""
    app = Path(app).absolute()
    _check(app.resolve(strict=True) == app and app.is_dir())
    h = hashlib.sha256()
    todo = [app]
    found = set()
    total = 0
    count = 0
    while todo:
        path = todo.pop()
        s = path.lstat()
        key = path.relative_to(app).as_posix()
        count += 1
        _check(count <= 1024 and not s.st_mode & 0o7022)
        h.update(os.fsencode(key) + b"\x00" + s.st_mode.to_bytes(4, "big"))
        if stat.S_ISDIR(s.st_mode):
            _check(path == app or key in DIRS or re.fullmatch(r"Contents/Resources/ui/(?:[\w-]+/)*[\w-]+", key))
            todo.extend(sorted(path.iterdir(), reverse=True))
            continue
        _check(stat.S_ISREG(s.st_mode) and s.st_nlink == 1)
        _check(key in REQUIRED or RESOURCE.fullmatch(key))
        _check(bool(s.st_mode & 0o111) == (key == EXECUTABLE))
        total += s.st_size
        _check(total <= 96 * 1024 * 1024)
        if key in REQUIRED:
            _check(s.st_size > 0)
            found.add(key)
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
            _check(os.path.samestat(s, os.fstat(stream.fileno())))
            h.update(s.st_size.to_bytes(8, "big"))
            for part in iter(lambda: stream.read(1024 * 1024), b""):
                h.update(part)
    _check(found == REQUIRED)
    return h.hexdigest()


def _info(app):
    info = plistlib.loads((app / INFO).read_bytes())
    _check(info.get("CFBundleIdentifier") == BUNDLE and info.get("CFBundleExecutable") == "OrchardAI"
           and info.get("CFBundlePackageType") == "APPL" and not info.get("LSEnvironment"))
    version = info.get("CFBundleShortVersionString", "")
    number = info.get("CFBundleVersion", "")
    _check(all(isinstance(v, str) and re.fullmatch(r"[0-9][0-9.]{0,30}", v) for v in (version, number)))
    return (f'Orchard AI {version} · build {number}' if english() else f"Orchard AI {version} · compilação {number}")


def validate(app):
    app = Path(app).absolute()
    digest(app)
    _info(app)
    for options in (["--verify", "--strict", "--all-architectures"], ["--display", "--verbose=2"]):
        result = subprocess.run(["/usr/bin/codesign", *options, str(app)], timeout=15,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        _check(result.returncode == 0, tr("A assinatura local da aplicação não é válida.", "The app's local signature is invalid."))
    lines = result.stdout.decode("utf-8", errors="replace").splitlines()
    _check("Identifier=" + BUNDLE in lines and "Signature=adhoc" in lines and
           any(line.startswith("Format=app bundle with Mach-O ") and "arm64" in line for line in lines),
           tr("O pacote não é uma compilação local do Orchard para Apple Silicon.", 'This package is not a local build of Orchard for Apple Silicon.'))


@contextmanager
def _locked(base):
    _check(base == BASE and base.resolve(strict=True) == base and TARGET.parent.resolve() == TARGET.parent,
           tr("A atualização só está disponível na instalação local do Orchard AI.", 'Only the installed local copy of Orchard AI can be updated.'))
    # O cofre bloqueia a pasta base enquanto o histórico está aberto. A instalação
    # e a recuperação precisam de um bloqueio independente, comum aos supervisores.
    import fcntl
    folder = base / "Versions"
    folder.mkdir(mode=0o700, exist_ok=True)
    fd = os.open(folder, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        _check(os.path.samestat(os.fstat(fd), folder.lstat()), _changed_app())
        yield
    finally:
        os.close(fd)


def _swap(a, b):
    # Os dois diretórios existem sempre, inclusive se o processo for interrompido.
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.renamex_np(os.fsencode(a), os.fsencode(b), 2) != 0:  # RENAME_SWAP
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code))


def _write(path, data, mode=0o600):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fchmod(stream.fileno(), mode)
            os.fsync(stream.fileno())
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)


def _record(base):
    folder = base / "Versions" / _identity(TARGET)
    state = folder / "estado.json"
    if not state.exists():
        return None
    _check(state.resolve(strict=True) == state and state.is_file(), _unavailable())
    return folder, json.loads(state.read_text(encoding="utf-8"))


def previous(base):
    if base != BASE or not (base / "Versions").is_dir():
        return ""
    try:
        with _locked(base):
            record = _record(base)
            if record and (record[0] / OLD).is_dir():
                return record[1]["label"]
    except (OSError, ValueError, KeyError):
        pass
    return ""


def _helper(base):
    script = base / "Versions/recuperar.py"
    _write(script, SUPERVISOR)
    # A recuperação manual também funciona se o ambiente MLX estiver indisponível.
    command = ("#!/bin/sh\nexport ORCHARD_LANGUAGE=" + tr("pt", "en") + "\npython=" + shlex.quote(sys.executable) +
               '\n[ -x "$python" ] || python=/usr/bin/python3\nexec "$python" ' +
               shlex.join(["-I", "-B", str(script), "--restore"]) + "\n")
    _write(base / "Repor Orchard.command", command.encode(), 0o700)
    return script


def _launch(script, revision, owner):
    proc = subprocess.Popen([sys.executable, "-I", "-B", str(script), "--watch", revision, str(owner)],
                            cwd=script.parent, start_new_session=True, stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
    threading.Thread(target=proc.wait, daemon=True).start()


def install(app, expected, base, *, watch=True):
    """Só após confirmação individual. O destino nunca vem do projeto ou do modelo."""
    with _locked(base):
        current = _identity(TARGET)
        previous_record = _record(base)
        _check(not previous_record or (previous_record[0] / "confirmada").exists(),
               tr("Fecha e volta a abrir o Orchard para concluir a última atualização.", 'Quit and reopen Orchard to finish the last update.'))
        _check(not watch or RUNNING == current, tr("Abre o Orchard instalado em Aplicações para atualizar.", 'Open the copy of Orchard installed in Applications to update it.'))
        validate(TARGET)
        before = digest(TARGET)
        _check(digest(app) == expected, _changed_app())
        versions = base / "Versions"
        versions.mkdir(mode=0o700, exist_ok=True)
        _check(versions.resolve(strict=True) == versions)
        script = _helper(base)
        with tempfile.TemporaryDirectory(dir=versions) as name:
            staged = Path(name) / OLD
            shutil.copytree(app, staged, symlinks=True)
            _check(digest(staged) == expected, _changed_app())
            validate(staged)
            _check((staged / "Contents/Resources/versions.py").is_file(), _bad_package())
            revision = _identity(staged)
            folder = versions / revision
            folder.mkdir(mode=0o700)
            backup = folder / OLD
            staged.rename(backup)
        owner = os.getppid()
        state = dict(label=_info(TARGET) + " · " + before[:8], old=before, new=expected, owner=owner)
        _write(folder / "estado.json", json.dumps(state).encode())
        _check(_identity(TARGET) == current and digest(TARGET) == before, _changed_app())
        _swap(TARGET, backup)
        try:
            _check(digest(TARGET) == expected and digest(backup) == before, _changed_app())
            validate(TARGET)
            if watch:
                _launch(script, revision, owner)
        except BaseException:
            _swap(TARGET, backup)
            raise
    if not watch:
        return tr("Versão instalada. Abre o Orchard para confirmar o arranque da nova versão.", 'Version installed. Open Orchard to confirm that the new version starts.')
    return (tr("Versão instalada. Fecha o Orchard com ⌘Q e volta a abri-lo. Tens três minutos após o fecho "
            "para o novo arranque ser confirmado. Se falhar, o Orchard repõe a app anterior.", 'Version installed. Quit Orchard with ⌘Q and reopen it within three minutes.'))


def healthy(base):
    """Chamado após a primeira apresentação da interface, nunca pela própria instalação."""
    if base != BASE or not RUNNING:
        return
    with _locked(base):
        record = _record(base)
        if not record or RUNNING != record[0].name or (record[0] / "confirmada").exists():
            return
        folder, state = record
        caller = os.getppid()
        name = ctypes.create_string_buffer(4096)
        ctypes.CDLL(None).proc_pidpath(caller, name, len(name))
        if (state["owner"] != caller and name.value == os.fsencode(TARGET / EXECUTABLE)
                and digest(TARGET) == state["new"]):
            _write(folder / "confirmada", b"ok\n")


def _restore(record):
    _check(record, _unavailable())
    folder, state = record
    backup = folder / OLD
    _check(digest(backup) == state["old"], _unavailable())
    validate(backup)
    _check(_identity(TARGET) == folder.name, _changed_app())
    _swap(TARGET, backup)
    try:
        _check(digest(TARGET) == state["old"], _unavailable())
        validate(TARGET)
    except BaseException:
        _swap(TARGET, backup)
        raise
    return tr("Reposta a aplicação anterior. Fecha o Orchard com ⌘Q e volta a abri-lo. O projeto não foi alterado.", 'Previous app restored. Quit Orchard with ⌘Q and reopen it. The project is unchanged.')


def restore(base):
    with _locked(base):
        return _restore(_record(base))


def _watch(base, revision, owner):
    deadline = None
    while True:
        with _locked(base):
            record = _record(base)
            if not record or record[0].name != revision or (record[0] / "confirmada").exists():
                return
            if deadline is None:
                try:
                    os.kill(owner, 0)
                except ProcessLookupError:
                    deadline = time.monotonic() + TIMEOUT
            if deadline is not None and time.monotonic() >= deadline:
                _restore(record)
                return
        time.sleep(2)


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--watch":
        _watch(BASE, sys.argv[2], int(sys.argv[3]))
    elif sys.argv[1:] == ["--restore"]:
        label = previous(BASE)
        if not label:
            sys.exit(_unavailable())
        print((f'Version to restore · {label}\nQuit Orchard AI first. Project files stay intact.' if english() else f"Versão a recuperar · {label}\nFecha primeiro o Orchard AI. Os ficheiros do projeto ficam intactos."))
        if input(tr("Escreve REPOR para continuar e carrega em Enter. ", 'Type RESTORE and press Enter to continue. ')).strip() in ("REPOR", "RESTORE"):
            print(restore(BASE))
