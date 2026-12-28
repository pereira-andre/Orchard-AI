"""Escolha local, por mensagem, entre os tamanhos Qwen3.5 conhecidos pelo Orchard."""
from orchard_language import tr
import ctypes as c
import os
from pathlib import Path
import re
import shutil
import sys

_MIB = 1024**2
# Por ordem de capacidade. A estimativa do tamanho em MiB só é usada na falta
# de uma leitura local. Não inferir famílias nem capacidades de nomes livres.
_MLX = {'4': 2950, '9': 5750}
_OLLAMA = {'qwen3.5:0.8b': 1300, 'qwen3.5:2b': 2600, 'qwen3.5:4b': 3200,
           'qwen3.5:9b': 6300, 'qwen3.5:27b': 16700}
_COMPLEX = re.compile(
    r'```|\b(?:programa(?:r|ção)?|implementa\w*|código|algoritmo|refatora\w*|python|'
    r'javascript|script|sql|debug\w*|analisa\w*|análise|compara\w*|racioc\w*|resolve\w*|'
    r'passo a passo|em detalhe|code|coding|program(?:ming)?|implement\w*|algorithms?|refactor\w*|'
    r'analy[sz]\w*|compar\w*|reasoning|solve|in detail|step by step|step-by-step)\b', re.IGNORECASE)


def _windows_ram():
    class Status(c.Structure):
        _fields_ = [('length', c.c_uint32), ('load', c.c_uint32),
                    ('physical', c.c_uint64), ('available', c.c_uint64),
                    ('remaining', c.c_uint64 * 5)]

    status = Status()
    status.length = c.sizeof(status)
    if c.windll.kernel32.GlobalMemoryStatusEx(c.byref(status)):
        return status.physical, status.available
    return None, None


def _mac_available(page_size):
    # HOST_VM_INFO64. Estimativa com as páginas livres e inativas.
    system = c.CDLL(None)
    task = c.c_uint32.in_dll(system, 'mach_task_self_').value
    host = system.mach_host_self()
    try:
        words = (c.c_uint32 * 64)()
        count = c.c_uint32(len(words))
        if system.host_statistics64(host, 4, words, c.byref(count)) == 0 and count.value >= 3:
            return page_size * (words[0] + words[2])
    finally:
        system.mach_port_deallocate(task, host)


def _linux_ram(total):
    available = None
    try:
        for line in Path('/proc/meminfo').read_text().splitlines():
            if line.startswith('MemAvailable:'):
                available = int(line.split()[1]) * 1024
                break
    except (OSError, ValueError, IndexError):
        pass
    # Respeitar o limite de memória quando o processo está num contentor.
    for prefix, cap, usage in (('', 'memory.max', 'memory.current'),
                               ('memory/', 'memory.limit_in_bytes', 'memory.usage_in_bytes')):
        directory = Path('/sys/fs/cgroup') / prefix
        try:
            limit = int((directory / cap).read_text())
            if 0 < limit <= total:
                total = limit
                remaining = max(0, limit - int((directory / usage).read_text()))
                available = min(remaining, available) if available is not None else remaining
        except (OSError, ValueError):
            continue
    return total, min(total, available) if available is not None else None


def _ram():
    if sys.platform == 'win32':
        return _windows_ram()
    page = os.sysconf('SC_PAGE_SIZE')
    total = os.sysconf('SC_PHYS_PAGES') * page
    if sys.platform == 'linux':
        return _linux_ram(total)
    return total, _mac_available(page) if sys.platform == 'darwin' else None


def _size(catalog, model):
    if hasattr(catalog, 'PATHS') and not model.startswith(('ollama:', 'lmx:')):
        # Os modelos MLX têm todos os pesos e metadados na raiz da pasta.
        with os.scandir(catalog.PATHS[model]) as entries:
            size = sum(item.stat().st_size for item in entries if item.is_file())
    else:
        size = catalog.CATALOG[model].get('size')
    if type(size) is int and 0 < size < 2**63:
        return (size + _MIB - 1) // _MIB


def resources(catalog, base):
    """Leitura local em MiB. Um campo indisponível não impede os restantes."""
    stats = dict(ramMiB=None, availableMiB=None, freeMiB=None, sizes={})
    try:
        total, available = _ram()
        if total and total > 0:
            stats['ramMiB'] = total // _MIB
            if available is not None and 0 <= available <= total:
                stats['availableMiB'] = available // _MIB
    except (OSError, AttributeError, ValueError, c.ArgumentError):
        pass
    try:
        stats['freeMiB'] = shutil.disk_usage(base).free // _MIB
    except OSError:
        pass
    for model in catalog.available():
        try:
            stats['sizes'][model] = _size(catalog, model)
        except (OSError, KeyError):
            stats['sizes'][model] = None
    return stats


def candidates(catalog):
    names = _MLX if hasattr(catalog, 'PATHS') else _OLLAMA
    installed = set(catalog.available())
    return [model for model in names if model in installed]


def _number(value):
    return value if type(value) in (int, float) and 0 < value < 2**53 else 0


def _fast(models, performance, loaded, preferred):
    # Estimar o tempo de uma resposta curta, sem favorecer um modelo grande só
    # porque é o único medido. Evitar trocas por diferenças inferiores a 10%.
    times = {}
    for model in models:
        row = performance.get(model) or {}
        speed, first = _number(row.get('tps')), _number(row.get('firstMs'))
        if speed and first:
            times[model] = first + 64_000 / speed
    if len(times) < 2 or models[0] not in times:
        return models, False
    order = sorted(models, key=lambda model: times.get(model, float('inf')))
    for current in (loaded, preferred):
        if current in times and times[current] <= times[order[0]] * 1.1:
            order.remove(current)
            order.insert(0, current)
            break
    return order, True


def choose(catalog, preferred, text, *, stats, performance, agent=False, programmer=False,
           pictures=False, thinking=False, capabilities=None):
    """Usa os modelos instalados. A consulta de capacidades recebe apenas o identificador."""
    models = candidates(catalog)
    if not models:
        raise ValueError(tr('Sem Qwen3.5 original disponível. Seleciona um modelo manualmente.', 'No original Qwen3.5 model available. Choose a model manually.'))
    mac = hasattr(catalog, 'PATHS')
    estimates = _MLX if mac else _OLLAMA
    sizes = stats.get('sizes') or {}
    # O Ollama já recebeu keep_alive=0. Só o MLX mantém o modelo entre pedidos.
    loaded = stats.get('loaded') if mac else None
    total, available = stats.get('ramMiB'), stats.get('availableMiB')
    if available is not None:
        # Antes de mudar de modelo, o serviço liberta os pesos já residentes.
        available += _number(sizes.get(loaded))
    needs = {}
    for model in models:
        weights = _number(sizes.get(model)) or estimates[model]
        observed = _number((performance.get(model) or {}).get('memoryMiB'))
        needs[model] = max(weights, observed) + 768
    # Reservar margem para o sistema e para as variações de contexto. A RAM
    # disponível é uma estimativa momentânea e favorece modelos leves sob pressão.
    safe = [m for m in models if not total or needs[m] <= total * .70]
    if not safe:
        raise ValueError(tr('Pouca RAM para a escolha automática. Seleciona um modelo manualmente.', 'Too little RAM for automatic selection. Choose a model manually.'))
    fitting = [m for m in safe if available is None or needs[m] <= available]
    quality = programmer or agent or thinking or len(text) > 800 or _COMPLEX.search(text)
    if not fitting or not total:
        order = sorted(safe, key=needs.get)
        reason = tr('Modelo mais leve para limitar o uso de memória.', 'Lighter model to limit memory use.')
    elif len(models) == 1:
        order = fitting
        reason = tr('Único modelo disponível para a escolha automática.', 'Only one model available for automatic selection.')
    elif quality:
        order = fitting[::-1]
        if order[0] != models[-1]:
            reason = tr('Modelo mais leve para deixar margem na memória.', 'Lighter model to leave some memory free.')
        elif programmer or agent:
            reason = tr('Mais capacidade para trabalhar com ferramentas.', 'More capacity for using tools.')
        elif thinking:
            reason = tr('Mais capacidade para raciocínio.', 'More capacity for reasoning.')
        else:
            reason = tr('Mais capacidade para código e análise.', 'More capacity for coding and analysis.')
    else:
        order, measured = _fast(fitting, performance, loaded, preferred)
        reason = (tr('Rapidez estimada pelos testes locais.', 'Speed estimated from local tests.') if measured
                  else tr('Modelo leve para um pedido curto.', 'Lightweight model for a short request.'))
    required = {'completion'}
    if agent or programmer:
        required.add('tools')
    if pictures:
        required.add('vision')
    if thinking:
        required.add('thinking')
    for model in order:
        # Ambos os originais MLX incluem visão, ferramentas e raciocínio.
        if mac or (capabilities and required <= capabilities(model)):
            if model != order[0]:
                reason = tr('Modelo com as capacidades necessárias para este pedido.', 'Model with the capabilities this request needs.')
            return model, reason
    raise ValueError(tr('Sem modelo compatível com este pedido no modo automático. Revê o modelo e as ferramentas.', 'No compatible model for this request in automatic mode. Review your model and tools.'))
