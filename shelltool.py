"""Execução local com autorização individual gerida por service.py."""
from orchard_language import tr
import codecs
import hashlib
import os
from pathlib import Path
import re
import selectors
import signal
import stat
import subprocess
import tempfile
import time
import unicodedata

SHELL = "/bin/zsh"
SANDBOX = "/usr/bin/sandbox-exec"
TIME_LIMIT = 90
OUTPUT_LIMIT = 32 * 1024
RAW_LIMIT = 16 * 1024 * 1024

# Os parâmetros são passados como dados por -D, sem interpolação no perfil.
# O acesso a metadados é necessário para a resolução de caminhos do macOS.
# A política por omissão nega também a rede e os serviços de automação.
PROFILE = r"""
(version 1)
(deny default)
(allow process-fork sysctl-read file-read-metadata)
(allow process-exec (subpath (param "PROJECT")) (subpath (param "TMP")) (subpath "/bin") (subpath "/usr/bin") (subpath "/usr/libexec") (subpath "/Library/Developer/CommandLineTools") (subpath "/opt/homebrew/Cellar") (subpath "/opt/homebrew/bin"))
(allow signal (target self))
(allow file-read*
    (literal "/")
    (subpath (param "PROJECT")) (subpath (param "TMP"))
    (subpath "/System/Library") (subpath "/System/Cryptexes") (subpath "/System/Volumes/Preboot/Cryptexes") (subpath "/bin") (subpath "/usr/bin")
    (subpath "/usr/lib") (subpath "/usr/share") (subpath "/usr/libexec")
    (subpath "/Library/Developer/CommandLineTools") (subpath "/Library/Apple")
    (subpath "/opt/homebrew/Cellar") (subpath "/opt/homebrew/bin") (subpath "/opt/homebrew/lib")
    (subpath "/opt/homebrew/opt") (subpath "/opt/homebrew/share")
    (subpath "/var/db/timezone") (subpath "/private/var/db/timezone")
    (literal "/private/etc/localtime") (literal "/private/etc/zshenv")
    (literal "/dev/urandom") (literal "/dev/random") (literal "/dev/null"))
(allow file-write* (subpath (param "PROJECT")) (subpath (param "TMP")) (literal "/dev/null"))
(deny process-exec (literal "/usr/bin/security") (literal "/usr/bin/sudo") (literal "/usr/bin/su") (literal "/usr/bin/osascript") (literal "/usr/bin/open") (literal "/bin/launchctl") (subpath "/sbin") (subpath "/usr/sbin"))
(deny file-read* file-write*
    (regex #"/([.]env([.][^/]*)?|[.]ssh|[.]aws|[.]gnupg|[.]netrc|[.]npmrc|[.]git-credentials|id_(rsa|ed25519)|[^/]+[.](key|pem|p12))(/|$)"))
(deny file-write-unlink (literal (param "PROJECT")) (literal (param "TMP")))
"""

# A validação dá um erro legível nos casos mais comuns. É o perfil nativo,
# aplicado também aos subprocessos, que restringe efetivamente os acessos.
ADMIN = re.compile(r"(?:^|[;&|(\x60]) *(?:[\w./-]+/)?(?:sudo|doas|su|osascript|launchctl|visudo|dscl|diskutil|shutdown|reboot|chroot|csrutil|systemsetup|security)(?![\w.-])")
INVISIBLE = re.compile(r"[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u2800\u3164\uffa0\ufe00-\ufe0f\U000e0100-\U000e01ef]")


def _changed_message():
    return tr('A pasta ou o comando mudou. Revê uma nova proposta.',
              'The folder or command changed. Review a new proposal.')


def __getattr__(name):
    """Keep existing callers in sync with live language changes."""
    if name == 'CHANGED':
        return _changed_message()
    raise AttributeError(name)


def _forbidden(ch):
    return unicodedata.category(ch) in {"Cf", "Cc", "Zl", "Zp", "Cs"} or INVISIBLE.search(ch)


def prepare_command(root: str, command: str) -> dict:
    """Devolve a proposta para validação no servidor. Nenhum comando é iniciado aqui."""
    if os.geteuid() == 0:
        raise ValueError(tr("O terminal não pode ser executado como root.", "The terminal cannot run as root."))
    if not os.access(SANDBOX, os.X_OK) or not os.access(SHELL, os.X_OK):
        raise ValueError(tr("O macOS não disponibiliza o terminal isolado neste sistema.", "The macOS isolated terminal is unavailable on this system."))
    if not isinstance(command, str) or not command.strip() or len(command) > 4096:
        raise ValueError(tr("Indica um comando de 1 a 4096 caracteres.", "Enter a command of 1 to 4,096 characters."))
    if any(_forbidden(ch) or (ch.isspace() and ch != ' ') for ch in command):
        raise ValueError(tr("Usa uma só linha, sem tabulações nem caracteres invisíveis.", "Use one line without tabs or invisible characters."))
    if ADMIN.search(command):
        raise ValueError(tr("O terminal do Orchard AI não permite comandos administrativos.", "The Orchard AI terminal does not allow administrator commands."))
    if not isinstance(root, str) or not os.path.isabs(root) or any(_forbidden(ch) for ch in root):
        raise ValueError(tr("Escolhe uma pasta de projeto válida.", "Choose a valid project folder."))
    try:
        path = Path(root).resolve(strict=True)
        s = path.stat(follow_symlinks=False)
        home = Path.home().resolve()
        orchard = home / "Library/Application Support/Orchard AI"
        if (str(path) != root or not stat.S_ISDIR(s.st_mode)
                or path in (home, home/"Library", orchard)
                or path in home.parents or orchard in path.parents):
            raise ValueError(tr("Escolhe uma pasta de trabalho específica e sem atalhos.", "Choose a specific working folder without shortcuts."))
    except OSError:
        raise ValueError(tr("Não consigo abrir a pasta do projeto.", "Unable to open the project folder.")) from None
    return {"command": command, "cwd": root, "identity": (s.st_dev, s.st_ino, s.st_birthtime),
            "digest": hashlib.sha256(command.encode()).hexdigest()}


class TerminalText:
    """Filtra sequências ANSI, mesmo divididas entre blocos de dados."""
    def __init__(self):
        self.decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        self.state = ""
        self.cr = False

    def feed(self, chunk, final=False):
        result = []
        for c in self.decoder.decode(chunk, final=final):
            if c == '\n' and self.cr:
                self.cr = False
                continue
            self.cr = c == '\r'
            if self.state == "str":
                if c in ('\x07', '\x9c'):
                    self.state = ""
                elif c == '\x1b':
                    self.state = "end"
            elif self.state == "end":
                self.state = "" if c == '\\' else "str"
            elif c == '\x1b':
                self.state = "esc"
            elif c == '\x9b':
                self.state = "csi"
            elif c in "\x90\x98\x9d\x9e\x9f":
                self.state = "str"
            elif self.state == "esc":
                if c == '[':
                    self.state = "csi"
                elif c in "]PX^_":
                    self.state = "str"
                elif not (' ' <= c <= '/'):
                    self.state = ""
            elif self.state == "csi":
                if '@' <= c <= '~':
                    self.state = ""
            elif c in '\n\r\t':
                result.append('\n' if self.cr else c)
            elif not _forbidden(c):
                result.append(c)
        return ''.join(result)


def _stop_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    if proc.poll() is None:
        proc.kill()
    proc.wait()


def _capture(proc, cancel, on_output, timeout=None):
    clean = TerminalText()
    blocks = []
    limit = time.monotonic() + (TIME_LIMIT if timeout is None else timeout)
    remaining = OUTPUT_LIMIT
    total = 0
    timedout = cancelled = truncated = False

    def append(block):
        nonlocal remaining, truncated
        if not block:
            return
        raw = block.encode("utf-8")
        if len(raw) > remaining:
            block = raw[:remaining].decode("utf-8", "ignore")
            truncated = True
            remaining = 0
        else:
            remaining -= len(raw)
        if block:
            blocks.append(block)
            if on_output is not None:
                on_output(block)

    with selectors.DefaultSelector() as sel:
        pipe = proc.stdout.fileno()
        os.set_blocking(pipe, False)
        sel.register(pipe, selectors.EVENT_READ)
        eof = False
        while True:
            if cancel.is_set():
                cancelled = True
                break
            if time.monotonic() >= limit:
                timedout = True
                break
            # Uma vez terminada a shell, não se espera por trabalhos em segundo plano.
            if eof or not sel.select(0.06):
                if proc.poll() is not None:
                    break
                if eof:
                    cancel.wait(0.05)
                continue
            try:
                data = os.read(pipe, 16384)
            except BlockingIOError:
                continue
            if not data:
                eof = True
                continue
            total += len(data)
            if total > RAW_LIMIT:
                truncated = True
                break
            if remaining:
                append(clean.feed(data))
            else:
                truncated = True
        if remaining:
            append(clean.feed(b"", final=True))
    _stop_group(proc)
    return dict(output="".join(blocks), code=proc.returncode, timeout=timedout,
                cancelled=cancelled, truncated=truncated)


def run_command(proposal: dict, cancel, on_output=None, *, timeout=None, write_scope="project") -> dict:
    """Só recebe a proposta do serviço, depois da aprovação da pessoa."""
    if not isinstance(proposal, dict):
        raise ValueError(_changed_message())
    if timeout is not None and (not isinstance(timeout, int) or not 1 <= timeout <= 240):
        raise ValueError(tr("Tempo limite inválido.", "Invalid timeout."))
    # O Programador pode reduzir o âmbito de escrita. Isto nunca alarga o perfil
    # normal nem usa valores escolhidos pelo modelo como expressões do perfil.
    if write_scope not in ("project", "readonly", "build"):
        raise ValueError(tr("Âmbito de escrita inválido.", "Invalid write scope."))
    if cancel.is_set():
        return dict(output="", code=-1, timeout=False, cancelled=True, truncated=False)
    with tempfile.TemporaryDirectory(prefix="orchard-shell-") as temp:
        scratch = str(Path(temp).resolve())
        env = dict(PATH="/opt/homebrew/bin:/usr/bin:/bin", HOME=scratch,
                   TMPDIR=scratch+"/", TMP=scratch, TEMP=scratch, TERM="dumb",
                   LANG="en_US.UTF-8", LC_ALL="en_US.UTF-8", NO_COLOR="1",
                   GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0",
                   OPENSSL_CONF="/dev/null", PYTHONUNBUFFERED="1", PYTHONDONTWRITEBYTECODE="1")
        approved = prepare_command(proposal.get("cwd"), proposal.get("command"))
        if approved != proposal:
            raise ValueError(_changed_message())
        args = [SANDBOX, "-D", "PROJECT="+approved["cwd"], "-D", "TMP="+scratch]
        profile = PROFILE
        if write_scope == "readonly":
            profile += '(deny file-write* (subpath (param "PROJECT")))'
        if write_scope == "build":
            args.extend(["-D", "BUILD="+approved["cwd"]+"/build"])
            profile += ('(deny file-write* (require-all (subpath (param "PROJECT")) '
                        '(require-not (subpath (param "BUILD")))))')
        args.extend(["-p", profile, SHELL, "-f", "-c", approved["command"]])
        if cancel.is_set():
            return dict(output="", code=-1, timeout=False, cancelled=True, truncated=False)
        proc = subprocess.Popen(args, cwd=approved["cwd"], env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0,
                                close_fds=True, start_new_session=True)
        try:
            return _capture(proc, cancel, on_output, timeout)
        except BaseException:
            _stop_group(proc)
            raise
        finally:
            proc.stdout.close()
