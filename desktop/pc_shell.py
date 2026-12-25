"""Terminal e verificações para PC. O projeto nunca é o diretório de um processo.

O subconjunto de comandos locais trabalha através das mesmas funções de ficheiros
do Agente. Qualquer outra execução exige isolamento do sistema e uma cópia
filtrada, só de leitura, montada em /workspace. Não há recurso à shell do PC.
"""
import hashlib
import json
import os
from pathlib import Path
import plistlib
import queue
import re
import shlex
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
import uuid

import devchecks
import files
import operations
import recycle
import shelltool
import worktree


_PROPOSAL = operations.proposal
_IMAGES = {'python': 'python:3.12-slim', 'node': 'node:24-slim', 'orchard': 'orchard-dev-local:3.12'}
_ALIASES = {'get-location': 'pwd', 'get-childitem': 'ls', 'dir': 'ls',
            'type': 'cat', 'get-content': 'cat', 'write-output': 'echo',
            'copy': 'cp', 'copy-item': 'cp', 'move': 'mv', 'move-item': 'mv', 'md': 'mkdir'}
_MANAGE = {'cp': 'copy', 'mv': 'move', 'mkdir': 'mkdir'}
_LOCAL = {'pwd', 'ls', 'echo', 'cat', 'head', 'tail', 'wc', 'grep', 'help'} | _MANAGE.keys()
_HELP = ('Comandos locais sem rede\n'
         'pwd · ls [-lh] [pasta] · cat ficheiro · echo texto\n'
         'head ou tail [-n 10] ficheiro · wc [-lwc] ficheiro · grep [-Fin] texto ficheiro\n'
         'mkdir pasta · cp origem destino · mv origem destino (sem substituir)\n'
         'Também podes usar Get-Location, Get-ChildItem, Get-Content, Write-Output, Copy-Item e Move-Item.\n'
         'Usa caminhos relativos e aspas para espaços. A pesquisa é literal.\n'
         'Outros comandos exigem Bash isolado e recebem uma cópia só de leitura.\n')


def _local(command):
    """Exclusivamente argumentos literais. Operadores e expansões exigem Bash."""
    if any(c in command for c in '|&;<>()`$*?[]{}~'):
        return None
    if '\\' in command and sys.platform != 'win32':
        return None
    lexer = shlex.shlex(command, posix=True)
    lexer.whitespace_split = True
    lexer.commenters = ''
    # No Windows a barra invertida separa pastas e é literal em Write-Output.
    lexer.escape = ''
    try:
        parts = list(lexer)
    except ValueError:
        raise ValueError('Verifica as aspas do comando.') from None
    name = parts[0].lower()
    name = _ALIASES.get(name, name)
    if name in _LOCAL:
        return name, parts[1:]
    return None


def _identity(root):
    if not isinstance(root, str) or not os.path.isabs(root) or any(map(shelltool._forbidden, root)):
        raise ValueError('Escolhe uma pasta de projeto válida.')
    path = Path(root)
    home = Path.home()
    if path == home or path in home.parents or path == path.parent:
        raise ValueError('Escolhe uma pasta de projeto específica.')
    with files._directory(root, []) as (fd, chain):
        info = files.os.fstat(fd)
        return chain, getattr(info, 'st_birthtime_ns', info.st_ctime_ns)


def _dependency(kind):
    if kind == 'orchard':
        return ('Para testar o Orchard, inicia o Docker local com a imagem orchard-dev-local:3.12 '
                'preparada com desktop/requirements-build.txt. Consulta o guia para PC.')
    return ('Para executar código sem rede, instala bubblewrap no Linux e permite espaços de nomes '
            'de utilizador ou inicia o Docker local com contentores Linux. '
            f'No Docker, prepara primeiro a imagem com docker pull {_IMAGES[kind]}. '
            'Usa help para ver os comandos locais.')


def _runner(kind):
    if sys.platform == 'linux':
        if os.geteuid() == 0:
            raise ValueError('Abre o Orchard sem privilégios de root para executar código.')
        if (kind != 'orchard' and os.environ.get('ORCHARD_SANDBOX') != 'docker'
                and os.access('/usr/bin/bwrap', os.X_OK) and os.access('/bin/bash', os.X_OK)):
            return {'engine': 'Bash · bubblewrap', 'exe': '/usr/bin/bwrap'}
        docker = Path('/usr/bin/docker')
        user = Path(f'/run/user/{os.getuid()}/docker.sock')
        endpoint = 'unix://' + str(user if user.is_socket() else '/var/run/docker.sock')
    elif sys.platform == 'win32':
        docker = Path(os.environ.get('ProgramFiles', r'C:\Program Files')) / 'Docker/Docker/resources/bin/docker.exe'
        endpoint = 'npipe:////./pipe/docker_engine'
    else:
        raise ValueError(_dependency(kind))
    if not docker.is_absolute() or not docker.is_file():
        raise ValueError(_dependency(kind))
    return {'engine': 'Bash · Docker · ' + _IMAGES[kind], 'exe': str(docker),
            'endpoint': endpoint, 'image': _IMAGES[kind]}


def prepare_command(root, command):
    """Sem processos nem escrita. A proposta privada fica no serviço até à decisão."""
    if not isinstance(command, str) or not command.strip() or len(command) > 4096:
        raise ValueError('Indica um comando de 1 a 4096 caracteres.')
    if any(shelltool._forbidden(c) or c.isspace() and c != ' ' for c in command):
        raise ValueError('Usa uma só linha, sem tabulações nem caracteres invisíveis.')
    if shelltool.ADMIN.search(command) or re.match(r'(?i)^\s*(runas|sudo|su)(?:\s|$)', command):
        raise ValueError('O terminal do Orchard não permite comandos administrativos.')
    if files.CREDENTIAL.search(command):
        raise ValueError('Não incluas credenciais na linha de comando.')
    detail = dict(cwd=root, identity=_identity(root), command=command,
                  digest=hashlib.sha256(command.encode()).hexdigest())
    local = _local(command)
    if not local:
        kind = 'node' if re.match(r'^\s*(node|npm|npx)\b', command) else 'python'
        detail.update(_runner(kind), warning='Sem rede. Apenas uma cópia filtrada do projeto em '
                      '/workspace, só de leitura. As escritas em /tmp são descartadas. Limite de 90 s.')
    else:
        name, args = local
        detail.update(engine='Comando local', warning='Sem rede e sem alterações. Só ficheiros permitidos '
                      'do projeto. Argumentos literais, sem expansão de variáveis.')
        if name in _MANAGE:
            if len(args) != (1 if name == 'mkdir' else 2) or any(a.startswith('-') for a in args):
                raise ValueError('Usa mkdir pasta, cp origem destino ou mv origem destino.')
            change = recycle.prepare_manage(root, _MANAGE[name], *args)
            warning = operations.ACTIONS[change['operation']] + ' no projeto original · ' + change['absolute']
            if change['destination']:
                warning += ' → ' + change['target']
            detail.update(change=change, warning=warning + '. Sem rede e sem substituir ficheiros.')
    return detail


def _proposal(root, name, args):
    p = _PROPOSAL(root, name, args)
    if name == operations.RUN:
        p['view'].update(engine=p['private']['engine'], warning=p['private']['warning'])
    return p


def _text(root, path, *, counts=False):
    parts = files._parts(path)
    kind = files._kind(parts[-1])
    if kind not in files.TEXT | files.readers.READ_TEXT:
        raise ValueError('Escolhe um ficheiro de texto ou de código.')
    with files._directory(root, parts[:-1]) as (fd, _):
        data, _ = files._file(fd, parts[-1], 2 * 1024**2)
    if data is None:
        raise ValueError('Não encontrei o ficheiro no projeto.')
    if counts:
        # Contar os bytes originais, incluindo BOM e quebras CRLF do Windows.
        text = files._decode(data)
        if files.CONTROL.search(text) or files.CREDENTIAL.search(text):
            raise ValueError('Escolhe texto legível e sem credenciais.')
        return text, len(data)
    if not data or data.isspace():
        return data.decode('ascii')
    return files._extract(data, kind)


def _builtin(p):
    root = p['cwd']
    name, args = _local(p['command'])
    if 'change' in p:
        return 0, recycle.apply_manage(p['change']) + '\n'
    if name == 'echo':
        return 0, ' '.join(args) + '\n'
    if name == 'pwd' and not args:
        return 0, root + '\n'
    if name == 'help' and not args:
        return 0, _HELP
    if name == 'ls':
        flags = ''
        while args and re.fullmatch('-[lahA1]+', args[0]):
            flags += args.pop(0)
        if len(args) <= 1:
            parts = files._parts(args[0] if args else '.', folder=True)
            with files._directory(root, parts) as (fd, _):
                rows = files._listing(fd).splitlines()
                if 'l' in flags:
                    for i, item in enumerate(rows):
                        if not item.endswith('/') and files._permitted(item):
                            try:
                                n = files.os.stat(item, dir_fd=fd, follow_symlinks=False).st_size
                            except OSError:
                                continue
                            size = f'{n/1024:.1f} KiB' if 'h' in flags and n >= 1024 else f'{n} B'
                            rows[i] = f'{size:>12}  {item}'
                return 0, '\n'.join(rows) + '\n'
    if name == 'cat' and len(args) == 1:
        return 0, _text(root, args[0])
    if name in ('head', 'tail'):
        count = 10
        if len(args) == 3 and args[0] == '-n' and re.fullmatch(r'\d{1,6}', args[1]):
            count = int(args[1])
            args = args[2:]
        if len(args) == 1:
            lines = _text(root, args[0]).splitlines(keepends=True)
            return 0, ''.join(lines[-count:] if name == 'tail' and count else lines[:count])
    if name == 'wc' and (len(args) == 1 or len(args) == 2 and re.fullmatch('-[lwcm]+', args[0])):
        text, size = _text(root, args[-1], counts=True)
        values = {'l': text.count('\n'), 'w': len(text.split()), 'm': len(text), 'c': size}
        flags = args[0] if len(args) == 2 else '-lwc'
        return 0, ' '.join(str(v) for f, v in values.items() if f in flags) + ' ' + args[-1] + '\n'
    if name == 'grep':
        flags = ''
        while len(args) > 2 and re.fullmatch('-[Fin]+', args[0]):
            flags += args.pop(0)
        if len(args) == 2:
            needle, path = args
            if 'i' in flags:
                needle = needle.casefold()
            rows = []
            for n, line in enumerate(_text(root, path).splitlines(), 1):
                if needle in (line.casefold() if 'i' in flags else line):
                    rows.append((str(n) + ':' if 'n' in flags else '') + line + '\n')
            return (0 if rows else 1), ''.join(rows)
    raise ValueError('Argumentos inválidos. Usa help para consultar os comandos locais.')


def _result(output='', code=-1, *, cancelled=False, timeout=False, truncated=False):
    return dict(output=output, code=code, cancelled=cancelled, timeout=timeout, truncated=truncated)


def _capture(process, cancel, on_output, timeout):
    """Um pipe anónimo no Windows não suporta selectors. Limitar também a fila."""
    blocks = queue.Queue(maxsize=8)
    done = threading.Event()

    def pump():
        try:
            while not done.is_set():
                data = process.stdout.read(16384)
                while not done.is_set():
                    try:
                        blocks.put(data, timeout=.1)
                        break
                    except queue.Full:
                        continue
                if not data:
                    return
        except (ValueError, OSError):
            pass  # o processo foi interrompido

    thread = threading.Thread(target=pump, daemon=True)
    thread.start()
    result = _result()
    clean = shelltool.TerminalText()
    total = used = 0
    limit = time.monotonic() + timeout
    eof = False
    try:
        while not eof or process.poll() is None:
            if cancel.is_set():
                result['cancelled'] = True
                break
            if time.monotonic() >= limit:
                result['timeout'] = True
                break
            try:
                raw = blocks.get(timeout=.05)
            except queue.Empty:
                if not thread.is_alive() and not eof:
                    raise ValueError('Falhou a leitura da saída do terminal.')
                continue
            eof = not raw
            total += len(raw)
            if total > shelltool.RAW_LIMIT:
                result['truncated'] = True
                break
            if used >= shelltool.OUTPUT_LIMIT:
                result['truncated'] |= bool(raw)
                continue
            data = clean.feed(raw, final=eof).encode()
            remaining = shelltool.OUTPUT_LIMIT - used
            result['truncated'] |= len(data) > remaining
            data = data[:remaining]
            used += len(data)
            text = data.decode('utf-8', 'ignore')
            if text:
                result['output'] += text
                if on_output:
                    on_output(text)
        if eof and process.poll() is not None:
            result['code'] = process.returncode
        return result
    finally:
        done.set()
        if process.poll() is None:
            if os.name == 'nt':
                process.kill()
            else:
                shelltool._stop_group(process)
        process.wait()
        thread.join(timeout=1)
        process.stdout.close()


def _isolation(runner, stage, tmp, argv, timeout):
    """argv chega como argumentos separados, mesmo com espaços e aspas no nome."""
    env = dict(HOME='/tmp', PATH='/usr/local/bin:/usr/bin:/bin', TMPDIR='/tmp',
               TERM='dumb', LANG='C.UTF-8', NO_COLOR='1', PYTHONUNBUFFERED='1',
               PYTHONDONTWRITEBYTECODE='1', GIT_TERMINAL_PROMPT='0')
    if 'image' not in runner:
        args = [runner['exe'], '--unshare-all', '--unshare-user', '--disable-userns',
                '--new-session', '--die-with-parent', '--cap-drop', 'ALL', '--clearenv']
        for folder in ('/bin', '/lib', '/lib64', '/usr/bin', '/usr/lib', '/usr/lib64',
                       '/usr/share/nodejs', '/usr/share/zoneinfo'):
            if os.path.isdir(folder):
                args += ['--ro-bind', folder, folder]
        for key, value in env.items():
            args += ['--setenv', key, value]
        args += ['--proc', '/proc', '--dev', '/dev', '--size', str(256 * 1024**2),
                 '--tmpfs', '/tmp', '--ro-bind', str(stage), '/workspace',
                 '--remount-ro', '/', '--chdir', '/workspace', '--',
                 '/bin/bash', '--noprofile', '--norc', '-c',
                 'ulimit -c 0 -f 65536 -u 1024 -n 256 -t 90 && exec "$@"', 'orchard']
        return args + argv, None
    if any(c in str(stage) for c in ',"\n\r'):
        raise ValueError('O caminho temporário não é compatível com o Docker.')
    name = 'orchard-' + uuid.uuid4().hex
    cli = [runner['exe'], '--host', runner['endpoint'], '--config', tmp]
    uid = '65534:65534'
    if os.name != 'nt':
        # No Docker rootless, o proprietário da cópia corresponde ao UID 0 interno.
        uid = '0:0' if runner['endpoint'].startswith('unix:///run/user/') else f'{os.getuid()}:{os.getgid()}'
    args = cli + ['run', '--pull=never', '--rm', '--name', name, '--network=none',
                  '--cap-drop=ALL', '--security-opt=no-new-privileges', '--read-only',
                  '--user', uid, '--pids-limit=96', '--memory=1g', '--log-driver=none',
                  '--tmpfs', '/tmp:rw,nosuid,nodev,size=256m,mode=1777',
                  '--mount', f'type=bind,src={stage},dst=/workspace,readonly',
                  '--workdir', '/workspace']
    for key, value in env.items():
        args += ['--env', key + '=' + value]
    args += ['--entrypoint', '/usr/bin/timeout', runner['image'], '-k', '2', str(timeout + 2)]
    return args + argv, cli + ['rm', '-f', name]


def _execute(runner, stage, argv, cancel, on_output=None, timeout=shelltool.TIME_LIMIT):
    """O chamador já obteve aprovação e materializou a cópia filtrada."""
    if cancel.is_set():
        return _result(cancelled=True)
    with tempfile.TemporaryDirectory(prefix='orchard-cli-') as tmp:
        args, cleanup = _isolation(runner, stage, tmp, argv, timeout)
        env = dict(HOME=tmp, PATH='/usr/bin:/bin', TMPDIR=tmp)
        kwargs = {'start_new_session': True}
        if os.name == 'nt':
            system = os.environ['SystemRoot']
            env.update(SystemRoot=system, PATH=system + r'\System32', USERPROFILE=tmp, TEMP=tmp, TMP=tmp)
            kwargs = {'creationflags': subprocess.CREATE_NO_WINDOW}
        kwargs.update(cwd=tmp, env=env, stdin=subprocess.DEVNULL, stderr=subprocess.STDOUT,
                      close_fds=True)
        if cancel.is_set():
            return _result(cancelled=True)
        proc = subprocess.Popen(args, stdout=subprocess.PIPE, bufsize=0, **kwargs)
        result = None
        try:
            result = _capture(proc, cancel, on_output, timeout)
        finally:
            if cleanup and (not result or result['code'] < 0):
                try:
                    subprocess.run(cleanup, stdout=subprocess.DEVNULL, timeout=5, **kwargs)
                except (OSError, subprocess.TimeoutExpired):
                    pass
        if result['code'] > 0 and not result['cancelled'] and not result['timeout']:
            out = result['output'].strip()
            if out.startswith('bwrap:'):
                result['output'] = ('Confirma que o bubblewrap suporta --disable-userns e que o '
                                    'sistema permite espaços de nomes de utilizador.\n' + out)
            elif result['code'] == 125 and cleanup:
                result['output'] = (f'Confirma o Docker local e a imagem {runner["image"]}. '
                                    'O Orchard não descarrega imagens.\n' + out)
        return result


def run_command(proposal, cancel, on_output=None, *, timeout=None, write_scope='project'):
    if not isinstance(proposal, dict):
        raise ValueError(shelltool.CHANGED)
    if timeout is not None and (type(timeout) is not int or not 1 <= timeout <= 240):
        raise ValueError('Tempo limite inválido.')
    if write_scope not in ('project', 'readonly', 'build'):
        raise ValueError('Âmbito de escrita inválido.')
    if cancel.is_set():
        return _result(cancelled=True)
    p = prepare_command(proposal.get('cwd'), proposal.get('command'))
    if p != proposal:
        raise ValueError(shelltool.CHANGED)
    if 'exe' not in p:
        if 'change' in p and write_scope != 'project':
            raise ValueError('Esta execução não permite alterações ao projeto.')
        if cancel.is_set():
            return _result(cancelled=True)
        code, text = _builtin(p)
        raw = shelltool.TerminalText().feed(text.encode(), final=True).encode()
        out = raw[:shelltool.OUTPUT_LIMIT].decode('utf-8', 'ignore')
        if out and on_output:
            on_output(out)
        return _result(out, code, truncated=len(raw) > shelltool.OUTPUT_LIMIT)
    copy = worktree.Worktree(p['cwd'])
    try:
        copy.load(cancel)
        if _identity(p['cwd']) != p['identity']:
            raise ValueError(shelltool.CHANGED)
        stage = copy.materialize()
        argv = ['/bin/bash', '--noprofile', '--norc', '-c', p['command']]
        return _execute(p, stage, argv, cancel, on_output, timeout or shelltool.TIME_LIMIT)
    except InterruptedError:
        if cancel.is_set():
            return _result(cancelled=True)
        raise
    finally:
        copy.close()


def plan(root, orchard):
    return [
        'Verificar o texto alterado. Compilar Python em memória e validar JSON, plist e TOML.',
        'Verificar a sintaxe de JS, TS e shell. Procurar testes unittest e node --test. '
        'No código do Orchard, executar a bateria de testes de desktop/.',
        'Executar código apenas com bubblewrap ou Docker local, sem rede e com a cópia só de leitura. '
        'Sem instalação nem criação de pacotes nativos.',
    ]


def _invalid_constant(value):
    raise ValueError(f'Valor JSON inválido ({value}).')


def _syntax(root, path):
    """O compilador recebe Unicode. Nunca importa o módulo nem executa o bytecode."""
    parts = files._parts(path)
    with files._directory(root, parts[:-1]) as (fd, _):
        data, _ = files._file(fd, parts[-1], 2 * 1024**2)
    if data is None:
        raise ValueError('Falta o ficheiro na cópia.')
    text = data.decode('utf-8-sig')
    kind = files._kind(path)
    if kind in ('py', 'pyi'):
        compile(text, path, 'exec', dont_inherit=True)
    elif kind in ('json', 'jsonl', 'ndjson'):
        for row in ([text] if kind == 'json' else text.splitlines()):
            json.loads(row, parse_constant=_invalid_constant)
    elif kind == 'plist':
        plistlib.loads(text.encode('utf-8'))
    elif kind == 'toml':
        tomllib.loads(text)
    elif kind in ('js', 'mjs', 'cjs', 'ts', 'mts', 'cts'):
        return 'node', ['node', '--check', './' + path]
    elif kind in ('sh', 'bash', 'zsh'):
        shell = 'zsh' if kind == 'zsh' or 'zsh' in text.partition('\n')[0] else 'bash'
        return 'python', [shell, '-n', './' + path]
    else:
        return 'texto', None
    return 'sintaxe', None


def _project_tests(root):
    # Os testes do Mac requerem dependências e serviços exclusivos do macOS.
    # A imagem de desenvolvimento é local e contém os requisitos da edição PC.
    if all((root / p).is_file() for p in ('desktop/build.py', 'desktop/orchard.py',
                                           'desktop/requirements-build.txt', 'service.py')):
        yield ('Testes do Orchard · PC', 'orchard',
               ['python3', '-B', '-m', 'unittest', 'discover', '-s', 'desktop'])
        return
    for name, command in devchecks._project_tests(root):
        args = shlex.split(command)
        if args[0] == devchecks.PYTHON:
            args[0] = 'python3'
            yield name, 'python', args
        elif args == ['node', '--test']:
            yield name, 'node', args
        else:
            raise ValueError('Comando de testes desconhecido.')


def _paths(root, changed, tests):
    if changed:
        return ['/'.join(files._parts(path)) for path in changed]
    # /testar também é útil num projeto ainda sem testes automatizados.
    known = {'py', 'pyi', 'json', 'jsonl', 'ndjson', 'plist', 'toml'}
    if not tests:
        known.update({'js', 'mjs', 'cjs', 'ts', 'mts', 'cts', 'sh', 'bash', 'zsh'})
    return sorted(p.relative_to(root).as_posix() for p in root.rglob('*')
                  if files._kind(p.name) in known and p.is_file())


def run(root, orchard, changed, cancel, status):
    """Recebe a cópia temporária do Programador, depois da aprovação inicial."""
    checks = []
    name = 'Preparação das verificações'
    try:
        _identity(str(root))
        tests = list(_project_tests(root))
        paths = _paths(root, changed, tests)
        pending = []
        verified = []
        if not paths and not tests:
            raise ValueError('Não há alterações, ficheiros para validar ou testes de unittest ou Node.js.')
        if paths:
            status('A verificar os ficheiros da cópia…')
        for path in paths:
            name = 'Verificação · ' + path
            if cancel.is_set():
                raise ValueError('Verificação interrompida.')
            kind, argv = _syntax(root, path)
            if argv:
                pending.append(('Sintaxe · ' + path, kind, argv))
            else:
                verified.append(path + (' — apenas texto UTF-8' if kind == 'texto' else ' — sintaxe verificada'))
        if verified:
            output = f'{len(verified)} ficheiro(s) verificado(s).\n' + '\n'.join(verified)
            checks.append(dict(name='Leitura e sintaxe', ok=True, output=output[:devchecks.MAX_OUTPUT]))
        deadline = time.monotonic() + 240
        for name, kind, argv in pending + tests:
            if cancel.is_set():
                raise ValueError('Verificação interrompida.')
            status(name + '…')
            limit = min(int(deadline - time.monotonic()), shelltool.TIME_LIMIT)
            if limit < 1:
                raise ValueError('As verificações ultrapassaram o limite de tempo.')
            result = _execute(_runner(kind), root, argv, cancel, timeout=limit)
            ok, output = devchecks._report(result, root, limit)
            if ok and (name.startswith('Testes') and re.search(r'^Ran 0 tests? in ', output, re.M)):
                ok, output = False, 'O unittest não encontrou casos de teste executáveis.\n' + output
            checks.append(dict(name=name, ok=ok, output=output))
            if not ok:
                return checks
        if checks and not tests:
            checks[-1]['output'] = checks[-1]['output'][:devchecks.MAX_OUTPUT - 100] + (
                '\nNão foram encontrados testes de unittest ou Node.js.')
    except Exception as exc:
        output = str(exc).replace(str(root) + os.sep, '')[:500] or 'A verificação falhou.'
        if files.CREDENTIAL.search(output):
            output = 'A saída foi omitida porque pode conter credenciais.'
        checks.append(dict(name=name, ok=False, output=output))
    return checks


def install():
    shelltool.prepare_command = prepare_command
    shelltool.run_command = run_command
    devchecks.plan = plan
    devchecks.run = run
    operations.proposal = _proposal
