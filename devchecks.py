"""Verificações fixas do Programador sobre uma cópia temporária autorizada.

As fontes ficam só de leitura durante a validação. O compilador pode ainda
escrever em build/. Até a análise sintática decorre sem rede na sandbox.
"""
from orchard_language import tr, english
import os
from pathlib import Path
import re
import shlex
import stat

import files
import shelltool


MAX_OUTPUT = 3600
PYTHON = "python3.12" if os.access("/opt/homebrew/bin/python3.12", os.X_OK) else "python3"


def plan(root: Path, orchard: bool) -> list[str]:
    """O âmbito é estável antes e depois de criar e editar a cópia."""
    commands = [tr("Ler as alterações em UTF-8 e verificar a sintaxe de Python, JSON, plist, JS, TS, Swift e shell.", "Read changes as UTF-8 and check syntax for Python, JSON, plist, JS, TS, Swift and shell.")]
    if orchard:
        commands += [
            tr("Executar testes locais do Orchard com unittest (seleção compatível com o isolamento).", "Run local Orchard tests with unittest (the subset compatible with isolation)."),
            tr("Compilar e assinar localmente com ./build.sh (até 240 s).", "Build and sign locally with ./build.sh (up to 240 seconds)."),
            tr("Verificar o arranque do serviço compilado com dados temporários.", "Check startup of the compiled service with temporary data."),
        ]
    else:
        commands += [
            tr("Se houver testes Python, executar unittest discover na raiz, em tests/ e em test/.", "If Python tests exist, run unittest discover in the root, tests/ and test/."),
            tr("Se houver testes de Node.js, executar node --test.", "If Node.js tests exist, run node --test."),
        ]
    return commands


# São programas constantes executados dentro da sandbox. Os caminhos chegam
# como argumentos separados. Nenhuma instrução enviada pelo modelo é um comando.
_SYNTAX = """
from pathlib import Path
import json, plistlib, subprocess, sys
def invalid(value):
    raise ValueError(f'Invalid JSON value: {value}' if en else f'Valor JSON inválido: {value}')
for name in sys.argv[1:]:
    path = Path(name)
    text = path.read_text(encoding='utf-8-sig')
    ext = path.suffix.lower()
    if ext in ('.py', '.pyi'):
        compile(text, name, 'exec')
    elif ext in ('.json', '.jsonl', '.ndjson'):
        try:
            rows = [text] if ext == '.json' else text.splitlines()
            for row in rows:
                json.loads(row, parse_constant=invalid)
        except ValueError as exc:
            sys.exit(f'{name} — {exc}')
    elif ext == '.plist':
        plistlib.loads(text.encode('utf-8'))
    else:
        if ext in ('.js','.mjs','.cjs','.ts','.mts','.cts'):
            cmd = ['node', '--check']
        elif ext in ('.sh','.bash','.zsh'):
            cmd = ['/bin/zsh' if ext == '.zsh' or 'zsh' in text.partition(chr(10))[0] else '/bin/bash', '-n']
        elif ext == '.swift':
            cmd = ['xcrun', 'swiftc', '-frontend', '-parse']
        else:
            print(f'{name} — UTF-8 read check only, no dedicated checker.' if en else f'{name} — apenas leitura UTF-8, sem verificador específico.')
            continue
        if subprocess.run(cmd + [name]).returncode:
            sys.exit(f'Check failed for {name}.' if en else f'Falhou a verificação de {name}.')
    print(f'{name} — syntax checked.' if en else f'{name} — sintaxe verificada.')
"""

# O perfil nega a criação de .env, mesmo nos testes, e não permite servidores
# locais, acesso a pesos MLX nem outra sandbox dentro desta.
_ORCHARD_TESTS = """
import sys, unittest
sys.path[:0] = ['tests', '.']
import test_files, test_recycle
skip = unittest.skip('Profile blocks .env files' if en else 'O perfil bloqueia ficheiros .env')
test_files.Files.test_private_paths = skip(test_files.Files.test_private_paths)
test_recycle.Manage.test_private_or_outside = skip(test_recycle.Manage.test_private_or_outside)
suite = unittest.defaultTestLoader.loadTestsFromNames([
    'test_engine', 'test_files', 'test_recycle', 'test_websearch',
    'test_continuous', 'test_sdd', 'test_art_engine', 'test_formats', 'test_generation',
    'test_library', 'test_media', 'test_automation.TestN8n.test_destinations',
    'test_monitor', 'test_routines', 'test_routine_details', 'test_routine_draft',
    'test_vault', 'test_bookshelf', 'test_citations',
    'test_model_choice', 'test_model_service', 'test_benchmark_local',
    'test_smart', 'test_guardian', 'test_continuity', 'test_flows', 'test_workbench',
    'test_mlx_catalog', 'test_orchard_ollama', 'test_model_manager'
] + sys.argv[1:])
result = unittest.TextTestRunner().run(suite)
sys.exit(0 if result.wasSuccessful() and result.testsRun > len(result.skipped) else 1)
"""

_SMOKE = """
import sys
from pathlib import Path
sys.path.insert(0, 'build/Orchard AI.app/Contents/Resources')
import service
if Path(service.__file__).resolve() != Path(sys.path[0], 'service.py').resolve():
    sys.exit('Service is outside the compiled app.' if en else 'O serviço não pertence à aplicação compilada.')
app = service.Orchard(Path.home() / 'Arranque')
try:
    state = app.action({'action': 'init', 'newWindow': True})
    if not state['projects'] or 'prefs' not in state:
        sys.exit('The service did not return its initial settings.' if en else 'O serviço não devolveu a configuração inicial.')
    print('The compiled app service responded at startup.' if en else 'O serviço da aplicação compilada respondeu ao pedido de arranque.')
finally:
    app.db.close()
"""


def _python(program, *args):
    # Uma só linha zsh, sem interpolação de texto na fonte Python.
    program = f"en = {english()}\n" + program
    return shlex.join([PYTHON, "-I", "-B", "-c", f"exec({program!r})", *args])


def _extra_tests(changed):
    """Incluir os testes acrescentados pela tarefa e verificações específicas."""
    paths = set(changed)
    if paths & {"versions.py", "tests/test_versions.py"}:
        yield "test_versions"
    if paths & {"devchecks.py", "tests/test_devchecks.py"}:
        for case in ("test_paths_and_cancel", "test_orchard_commands", "test_output_limits"):
            yield "test_devchecks.DevChecks." + case
    # Já incluídos acima ou dependentes de rede, MLX ou outra sandbox.
    # O ensaio HTTPS de loopback corre na validação nativa fora da sandbox sem rede.
    known = {"engine", "files", "recycle", "websearch", "continuous", "automation",
              "service", "actions", "shelltool", "versions", "devchecks", "programmer", "sdd",
              "art_engine", "formats", "generation", "library", "media", "monitor", "routines", "routine_details", "routine_draft",
              "vault", "bookshelf", "citations",
              "model_choice", "model_service", "benchmark_local",
              "smart", "guardian", "continuity", "flows", "workbench", "phone",
              "mlx_catalog", "orchard_ollama", "model_manager"}
    for path in sorted(paths):
        test = Path(path)
        if (test.parent in (Path("."), Path("tests")) and test.suffix == ".py"
                and test.stem.isidentifier() and test.stem.removeprefix("test_") not in known
                and (test.stem.startswith("test_") or test.stem.endswith("_test"))):
            yield test.stem


def _syntax_commands(root, changed):
    if not changed:
        return
    initial = _python(_SYNTAX)
    cmd = initial
    for name in changed:
        relative = "/".join(files._parts(name))
        path = root / relative
        if path.resolve(strict=True) != path:
            raise ValueError(tr("Não é possível verificar um atalho.", "A shortcut cannot be verified."))
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > files.MAX_WRITE:
            raise ValueError(tr("A revisão contém um ficheiro não suportado.", "This review includes an unsupported file."))
        arg = " " + shlex.quote("./" + relative)
        if len(cmd + arg) > 4096:
            if cmd == initial:
                raise ValueError(tr("O caminho é demasiado longo para verificar.", "The path is too long to check."))
            yield cmd
            cmd = initial
        cmd += arg
    yield cmd


_NODE_TEST = re.compile(r"(?:test|test-.+|.+[._-]test)\.[cm]?[jt]s$")


def _project_tests(root):
    for folder in (".", "tests", "test"):
        path = root / folder
        if path.is_symlink() or not path.is_dir():
            continue
        for pattern in ("test*.py", "*_test.py"):
            if any(f.is_file() and not f.is_symlink() for f in path.glob(pattern)):
                yield (tr("Testes Python · ", "Python tests · ") + folder,
                       f"{PYTHON} -B -m unittest discover -s {folder} -p '{pattern}'")
    for parent, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("node_modules", "vendor")]
        if any(_NODE_TEST.fullmatch(n) or
               ("test" in Path(parent).relative_to(root).parts and re.search(r"\.[cm]?[jt]s$", n))
               for n in names):
            yield (tr("Testes de Node.js", "Node.js tests"), "node --test")
            break


def _steps(root, orchard, changed):
    for cmd in _syntax_commands(root, changed):
        yield tr("Leitura e sintaxe", "Reading and syntax"), cmd, 60, "readonly"
    if orchard:
        if (root / "build").is_symlink() or ((root / "build").exists() and any((root / "build").iterdir())):
            raise ValueError(tr("A compilação precisa de uma pasta build vazia na cópia de trabalho.", "The build requires an empty build folder in the working copy."))
        yield tr("Testes locais do Orchard", "Local Orchard tests"), _python(_ORCHARD_TESTS, *_extra_tests(changed)), 90, "readonly"
        yield tr("Compilação e assinatura", "Build and signature"), "./build.sh", 240, "build"
        yield tr("Arranque do serviço", "Service startup"), _python(_SMOKE), 60, "readonly"
    else:
        for name, cmd in _project_tests(root):
            yield name, cmd, 90, "readonly"


def _report(result, root, timeout):
    message = result["output"].replace(str(root) + "/", "").strip()
    if result["cancelled"]:
        return False, tr("Verificação interrompida.", "Check stopped.")
    if result["timeout"]:
        return False, tr(f"A verificação ultrapassou {timeout} segundos.", f"The check exceeded {timeout} seconds.")
    if files.CREDENTIAL.search(message):
        message = tr("A saída foi omitida porque pode conter credenciais.", "Output was omitted because it may contain credentials.")
    if len(message) > MAX_OUTPUT - 100:
        message = message[:700] + "\n[…]\n" + message[-(MAX_OUTPUT - 850):]
    if result["truncated"]:
        message += tr("\n[Saída parcial]", "\n[Partial output]")
    if result["code"] != 0:
        return False, tr(f"Código de saída {result['code']}.\n{message}", f"Exit code {result['code']}.\n{message}").strip()
    return True, message or tr("Execução concluída.", "Run completed.")


def run(root: Path, orchard: bool, changed: list[str], cancel, status) -> list[dict]:
    """Interromper à primeira falha para o modelo corrigir e repetir a validação."""
    checks = []
    name = tr("Preparação das verificações", "Preparing checks")
    try:
        # Validar todo o plano antes da primeira execução de código do projeto.
        steps = list(_steps(root, orchard, changed))
        if not steps:
            raise ValueError(tr("Não há alterações nem testes de unittest ou Node.js para executar.", "No changes or unittest or Node.js tests to run."))
        for name, cmd, timeout, scope in steps:
            if cancel.is_set():
                checks.append(dict(name=name, ok=False, output=tr("Verificação interrompida.", "Check stopped.")))
                break
            status(name + "…")
            proposal = shelltool.prepare_command(str(root), cmd)
            result = shelltool.run_command(proposal, cancel, timeout=timeout, write_scope=scope)
            ok, output = _report(result, root, timeout)
            if ok and cmd.startswith(f"{PYTHON} -B -m unittest discover ") and re.search(r"^Ran 0 tests? in ", output, re.M):
                ok = False
                output = tr("O unittest não encontrou casos de teste executáveis.\n", "unittest found no runnable tests.\n") + output
            checks.append(dict(name=name, ok=ok, output=output))
            if not ok:
                break
        if not orchard and checks and checks[-1]["ok"] and not any(
                cmd == "node --test" or cmd.startswith(f"{PYTHON} -B -m unittest discover ")
                for _, cmd, *_ in steps):
            checks[-1]["output"] = checks[-1]["output"][:MAX_OUTPUT - 100] + tr("\nNão foram encontrados testes de unittest ou Node.js.", "\nNo unittest or Node.js tests were found.")
    except (ValueError, OSError) as exc:
        checks.append(dict(name=name, ok=False, output=str(exc).replace(str(root) + "/", "")[:500]))
    return checks
