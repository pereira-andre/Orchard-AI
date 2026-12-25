"""Sugestões locais e determinísticas para o primeiro arranque do Orchard."""
import ctypes as c
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import uuid

_GIB = 1024**3

# Configuração e camadas GGUF dos manifestos oficiais em 25-12-2026.
# https://registry.ollama.ai/v2/library/qwen3.5/manifests/{tag}
# Uma tag pode mudar e o Ollama pode reutilizar camadas já guardadas.
MODELS = {
    'qwen3.5:0.8b': 1_322_069_277,
    'qwen3.5:2b': 2_683_396_812,
    'qwen3.5:4b': 3_324_173_934,
    'qwen3.5:9b': 6_550_825_550,
    'qwen3.5:27b': 17_478_556_591,
}

# Margens do Orchard para o sistema, o motor e um contexto até 16 mil tokens.
# Estimativas de RAM utilizável em GiB, sem presumir suporte do driver ou somar
# VRAM. A memória necessária também depende dos anexos e das outras aplicações.
_RAM_GIB = dict(zip(MODELS, (3.5, 6, 7.25, 13, 27), strict=True))


def _ram():
    if os.name == 'nt':
        class Status(c.Structure):
            _fields_ = [('length', c.c_uint32), ('load', c.c_uint32),
                        ('physical', c.c_uint64), ('remaining', c.c_uint64 * 6)]

        status = Status()
        status.length = c.sizeof(status)
        return status.physical if c.windll.kernel32.GlobalMemoryStatusEx(c.byref(status)) else 0
    pages, size = os.sysconf('SC_PHYS_PAGES'), os.sysconf('SC_PAGE_SIZE')
    return max(0, pages) * max(0, size)


def _windows_gpus():
    """DXGI 1.1. Só DedicatedVideoMemory de adaptadores físicos, sem memória partilhada."""
    class Adapter(c.Structure):
        _fields_ = [('name', c.c_wchar * 128), ('ids', c.c_uint * 4),
                    ('vram', c.c_size_t), ('system', c.c_size_t * 2),
                    ('luid', c.c_uint32 * 2), ('flags', c.c_uint)]

    # Índices dos métodos em dxgi.h. A primeira entrada é sempre o próprio objeto.
    ptr = c.c_void_p

    def call(obj, slot, *args):
        table = c.cast(obj, c.POINTER(c.POINTER(ptr)))[0]
        signature = c.WINFUNCTYPE(c.c_int32, ptr, *(type(arg) for arg in args))
        return signature(table[slot])(obj, *args)

    factory = ptr()
    dxgi = c.WinDLL('dxgi.dll', winmode=0x800)  # LOAD_LIBRARY_SEARCH_SYSTEM32
    iid = uuid.UUID('770aae78-f26f-4dba-a829-253c83d1b387').bytes_le
    if dxgi.CreateDXGIFactory1(iid, c.byref(factory)) != 0:
        return
    try:
        for index in range(32):
            adapter = ptr()
            if call(factory, 12, c.c_uint(index), c.pointer(adapter)) != 0:  # EnumAdapters1
                break
            try:
                desc = Adapter()
                if call(adapter, 10, c.pointer(desc)) == 0 and not desc.flags & 3:  # GetDesc1
                    yield desc.vram, desc.name
            finally:
                call(adapter, 2)  # Release
    finally:
        call(factory, 2)


def _nvidia():
    """Consulta sem shell nem pesquisa de executáveis ou bibliotecas do utilizador."""
    try:
        tool = Path('/usr/bin/nvidia-smi').resolve(strict=True)
        for part in (tool, *tool.parents):
            info = part.stat()
            if info.st_uid or info.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
                return
        if not tool.is_file():
            return
        output = subprocess.run(
            [str(tool), '--query-gpu=name,memory.total', '--format=csv,noheader,nounits'],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env={'LANG': 'C', 'PATH': '/usr/bin:/bin'}, cwd='/', timeout=1.5, check=True,
        ).stdout.decode('utf-8', errors='replace')
    except (OSError, RuntimeError, subprocess.SubprocessError):
        return
    for line in output.splitlines():
        name, _, size = line.rpartition(',')
        if name.strip() and size.strip().isdecimal() and len(size) <= 12:
            yield int(size) * 1024**2, name.strip()


def _linux_gpus():
    yield from _nvidia()
    for dev in Path('/sys/class/drm').glob('card[0-9]*/device'):
        try:
            if (dev / 'vendor').read_text().strip() != '0x1002':
                continue
            size = int((dev / 'mem_info_vram_total').read_text())
            yield size, 'AMD Radeon'
        except (OSError, ValueError):
            continue


def _gpu():
    if sys.platform == 'win32':
        adapters = _windows_gpus()
    elif sys.platform == 'linux':
        adapters = _linux_gpus()
    else:
        return 0, ''
    # Uma só placa. Nem todos os motores conseguem dividir o trabalho entre GPUs.
    return max(((size, ' '.join(name.split())[:128]) for size, name in adapters
                if 0 <= size <= 2**50 and name.strip()), default=(0, ''))


def hardware(folder: Path) -> dict:
    """Leitura local, sem criar pastas. Zero indica que a medição falhou."""
    ram = free = vram = 0
    gpu = ''
    try:
        ram = _ram()
    except (OSError, ValueError, AttributeError):
        pass
    try:
        folder = Path(folder).absolute()
        while not folder.exists() and folder.parent != folder:
            folder = folder.parent
        free = shutil.disk_usage(folder).free
    except OSError:
        pass
    threads = os.cpu_count() or 1
    if hasattr(os, 'sched_getaffinity'):
        try:
            threads = len(os.sched_getaffinity(0)) or threads
        except OSError:
            pass
    try:
        vram, gpu = _gpu()
    except (OSError, ValueError, AttributeError, c.ArgumentError):
        pass
    return dict(ramBytes=ram, freeBytes=free, threads=threads, gpu=gpu, vramBytes=vram)


def recommend(hw: dict, installed: list[str]) -> list[dict]:
    """Três perfis por estimativa, sem executar, instalar ou escolher pelo utilizador."""
    ram, free = hw.get('ramBytes', 0), hw.get('freeBytes', 0)
    vram, threads = hw.get('vramBytes', 0), hw.get('threads', 1)
    local = set(installed)
    memory = [tag for tag in MODELS if ram >= _RAM_GIB[tag] * _GIB]
    usable = [tag for tag in memory if tag in local or free >= MODELS[tag] + _GIB]
    candidates = usable or memory or [next(iter(MODELS))]
    # A opção intermédia deixa margem para o modelo de qualidade. Sem aceleração
    # provável e com pouco paralelismo, preferir uma alternativa mais leve.
    ceiling = 3 if threads >= 8 or vram >= 10 * _GIB else 2 if threads >= 4 or vram >= 6 * _GIB else 1
    balanced = max(0, min(len(candidates) - 2, ceiling))
    profiles = [
        ('fast', candidates[max(0, balanced - 1)], 'Menos espera em perguntas curtas e tarefas simples.'),
        ('balanced', candidates[balanced], 'Compromisso entre rapidez e qualidade para o dia a dia.'),
        ('quality', candidates[-1], 'Mais capacidade para código e análise. Pode demorar mais.'),
    ]
    rows = []
    for mode, tag, reason in profiles:
        if not memory:
            reason = 'Não consegui medir a RAM.' if not ram else 'Pouca RAM para recomendar um modelo local.'
        elif not usable:
            reason = 'Não consegui confirmar espaço livre suficiente para este modelo.'
        elif len(usable) == 1 or (mode == 'balanced' and balanced == 0):
            if len(memory) == 1:
                reason = 'A RAM limita a escolha a este modelo. Usa perguntas curtas.'
            elif len(usable) == 1:
                reason = 'O espaço livre limita a escolha a este modelo.'
            else:
                reason = 'Com os recursos disponíveis, o perfil rápido também é o mais equilibrado.'
        rows.append(dict(mode=mode, model=tag, bytes=MODELS[tag], installed=tag in local,
                         fits=tag in usable, reason=reason))
    return rows
