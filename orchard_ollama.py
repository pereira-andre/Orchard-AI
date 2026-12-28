"""Modelos de conversa do Ollama. A autorização fica no serviço, fora da janela."""
from concurrent.futures import ThreadPoolExecutor
import re
import time

try:
    import ollama_local as client
except ImportError:
    from desktop import ollama_local as client


# Tamanhos aproximados em bytes, segundo a biblioteca do Ollama. As etiquetas
# podem mudar e o motor pode reutilizar ficheiros de outras instalações.
SUGGESTIONS = [
    dict(name='gemma3:1b', label='Gemma 3 1B', detail='Leve · Perguntas curtas', size=806_000_000),
    dict(name='qwen3.5:0.8b', label='Qwen3.5 0.8B', detail='Leve · Tarefas rápidas', size=1_322_069_277),
    dict(name='llama3.2:3b', label='Llama 3.2 3B', detail='Conversa · Resumos', size=2_000_000_000),
    dict(name='phi4-mini:latest', label='Phi-4 Mini', detail='Análise · Matemática', size=2_500_000_000),
    dict(name='qwen3:4b', label='Qwen3 4B', detail='Conversa · Raciocínio', size=2_500_000_000),
    dict(name='qwen3.5:2b', label='Qwen3.5 2B', detail='Equilíbrio · Uso diário', size=2_683_396_812),
    dict(name='qwen3.5:4b', label='Qwen3.5 4B', detail='Equilíbrio · Texto e imagens', size=3_324_173_934),
    dict(name='gemma3:4b', label='Gemma 3 4B', detail='Visão · Texto e imagens', size=3_400_000_000),
    dict(name='mistral:7b', label='Mistral 7B', detail='Escrita · Texto longo', size=4_400_000_000),
    dict(name='qwen2.5-coder:7b', label='Qwen2.5 Coder 7B', detail='Código · Programação', size=4_700_000_000),
    dict(name='deepseek-r1:8b', label='DeepSeek R1 8B', detail='Raciocínio · Análise', size=5_200_000_000),
    dict(name='qwen3.5:9b', label='Qwen3.5 9B', detail='Análise · Texto e imagens', size=6_550_825_550),
]

# Só o catálogo oficial e os espaços de autores no mesmo registo. Sem URLs,
# outros servidores, seletores de origem, caminhos, parâmetros ou comandos.
_NAME = re.compile(r'(?:[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}/)?[a-zA-Z0-9][a-zA-Z0-9._-]{0,79}'
                   r'(?::[a-zA-Z0-9][a-zA-Z0-9._-]{0,79})?')
_CHANGED = 'O modelo mudou. Atualiza a lista e revê a operação.'
_INVALID = 'Indica um modelo local do Ollama, por exemplo gemma3:1b ou autor/modelo:versão.'
_CANCEL = 'Pedido interrompido. Atualiza a lista para confirmar o estado local.'
_CAPS = frozenset(('completion', 'tools', 'vision', 'thinking'))


def _name(value):
    if (not client._local_name(value) or not _NAME.fullmatch(value)
            or value.lower().partition(':')[0].endswith('-cloud')):
        raise ValueError(_INVALID)
    name = value if ':' in value else value + ':latest'
    if not client._local_name(name):
        raise ValueError(_INVALID)
    return name


def _key(value):
    """As grafias da mesma etiqueta, inclusive as devolvidas por versões antigas."""
    bare = value.casefold().removeprefix('registry.ollama.ai/').removeprefix('library/')
    return bare if ':' in bare else bare + ':latest'


def _index(*, strict=True):
    # As entradas omitidas do seletor (ex. embeddings) continuam a reservar o
    # nome. Não usar apenas os modelos compatíveis para verificar substituições.
    index = {}
    for item in client._tags(timeout=2):
        names = [item.get(k) for k in ('model', 'name') if item.get(k)] if isinstance(item, dict) else []
        if not names or any(not isinstance(n, str) or not n.strip() for n in names):
            if strict:
                raise ValueError('Não consegui verificar os nomes no Ollama local. Atualiza a lista.')
            continue
        keys = {_key(n) for n in names}
        for key in keys:
            # Duas identidades na mesma entrada ou duas entradas com o mesmo
            # nome impedem qualquer alteração dessa etiqueta.
            index[key] = None if len(keys) != 1 or key in index else item
    return index


def _size(n):
    return f'{n/1e9:.2f} GB'.replace('.', ',')


def _entry(item, deadline):
    if not item or client._remote(item):
        return None
    name = item.get('model') or item.get('name')
    size = item.get('size')
    if not client._local_name(name) or type(size) is not int or not 0 < size < 2**53:
        return None
    caps = item.get('capabilities')
    if caps is None:
        # /api/tags nem sempre indica as capacidades. A consulta /api/show
        # com :local exclui aliases remotos, sem carregar os pesos do modelo.
        timeout = min(1.5, deadline - time.monotonic())
        if timeout <= 0:
            return None
        try:
            caps = list(client._show(name, None, timeout=timeout)[0])
        except ValueError:
            return None
    if not isinstance(caps, list) or not all(isinstance(s, str) for s in caps) or 'completion' not in caps:
        return None
    details = item.get('details')
    def field(key):
        value = details.get(key) if isinstance(details, dict) else ''
        return value if isinstance(value, str) and value.isprintable() and len(value) <= 64 else ''
    digest = item.get('digest')
    if isinstance(digest, str) and re.fullmatch('(?:sha256:)?[a-fA-F0-9]{64}', digest):
        digest = digest.removeprefix('sha256:').lower()
    else:
        digest = ''
    try:
        _name(name)
        removable = bool(digest)
    except ValueError:
        removable = False
    return dict(label=name, detail='Ollama local · ' + _size(size), size=size, digest=digest,
                family=field('family'), parameters=field('parameter_size'),
                quantization=field('quantization_level'), capabilities=sorted(_CAPS.intersection(caps)),
                removable=removable)


def inventory():
    """Inventário verificado. Um servidor indisponível é diferente de uma lista vazia."""
    items = _index(strict=False)
    if not items:
        return {}
    deadline = time.monotonic() + 2.5
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = pool.map(lambda item: _entry(item, deadline), items.values())
        return {row['label']: row for row in rows if row}


def review(op, name):
    """Preparar uma proposta só com consultas locais. O serviço guarda o plano."""
    if op not in ('pull', 'delete'):
        raise ValueError('Operação de modelo desconhecida.')
    name = _name(name)
    key = _key(name)
    models = _index()
    if op == 'pull':
        if key in models:
            raise ValueError('Já existe um modelo com esse nome no Ollama. Escolhe outra etiqueta.')
        estimate = next((row['size'] for row in SUGGESTIONS if row['name'] == key), None)
        size = 'Cerca de ' + _size(estimate) if estimate else 'Tamanho desconhecido'
        origin = 'Catálogo do Ollama' if '/' not in key else 'Comunidade do Ollama · ' + key.split('/')[0]
        detail = (f'{name}\n{origin} · {size}\n\nO Ollama vai contactar o registo pela Internet e '
                  'guardar o modelo neste computador. O espaço necessário pode variar. '
                  'Confirma a origem e a licença. Outras aplicações locais também o poderão usar.')
        return dict(op=op, name=name, detail=detail, size=estimate)
    row = _entry(models.get(key), time.monotonic() + 2)
    if not row or not row['removable']:
        raise ValueError('Não consegui confirmar a versão local a remover. Atualiza os modelos.')
    detail = (f'{row["label"]}\nOllama local · {_size(row["size"])}\n\nEsta remoção afeta todas as '
              'aplicações que usam o mesmo Ollama. Os ficheiros partilhados podem continuar no disco. '
              'O Orchard mantém as conversas. Para voltares a usar o modelo terás de o instalar novamente.')
    return dict(op=op, name=name, detail=detail, size=row['size'], digest=row['digest'])


def _check(stop):
    if stop.is_set():
        raise ValueError(_CANCEL)


def _pull(plan, stop, progress):
    name = plan['name']
    progress(None, 'A pedir o modelo ao Ollama…')
    totals, counts = {}, {}
    last = -1
    with client._response('/api/pull', dict(model=name, stream=True), stop) as response:
        while True:
            _check(stop)
            raw = response.readline(65537)
            if not raw or len(raw) > 65536:
                raise ValueError('Transferência incompleta. Verifica o modelo e a ligação.')
            msg = client._decode(raw)
            status = msg.get('status')
            if status == 'success':
                return
            if status in ('verifying sha256 digest', 'writing manifest'):
                progress(None, 'A verificar os ficheiros…')
                continue
            digest, total, count = msg.get('digest'), msg.get('total'), msg.get('completed')
            if not isinstance(digest, str) or not 0 < len(digest) <= 128:
                continue
            if type(total) is int and 0 < total < 2**53:
                totals[digest] = total
            if type(count) is int and 0 <= count < 2**53:
                counts[digest] = count
            if len(totals) > 256 or len(counts) > 256:
                raise ValueError('O Ollama devolveu demasiados ficheiros para este modelo.')
            # O Ollama comunica cada camada em separado, sem total geral.
            received = sum(counts.values())
            estimate = max(plan['size'] or 0, sum(totals.values()))
            percent = min(99, received * 100 // estimate) if estimate else None
            if percent is not None and percent > last:
                progress(percent, 'A transferir · ' + _size(received))
                last = percent


def execute(plan, stop, progress):
    """Só após confirmação do plano no serviço. Nunca aceitar uma URL da interface."""
    _check(stop)
    if not isinstance(plan, dict) or review(plan.get('op'), plan.get('name')) != plan:
        raise ValueError(_CHANGED)
    _check(stop)
    name = plan['name']
    key = _key(name)
    try:
        if plan['op'] == 'delete':
            with client._response('/api/delete', dict(model=name), stop) as response:
                raw = response.read(65537)
                if raw.strip():
                    client._decode(raw)
        else:
            _pull(plan, stop, progress)
        _check(stop)
        result = _index()
    except ValueError:
        _check(stop)
        raise
    if plan['op'] == 'delete':
        if key in result:
            raise ValueError('O modelo continua no Ollama. Atualiza a lista e tenta novamente.')
        return name + ' removido do Ollama.'
    if not _entry(result.get(key), time.monotonic() + 2):
        raise ValueError('Transferência concluída. Não consegui confirmar suporte para conversa local. '
                         'O modelo pode continuar no disco. Verifica-o no Ollama.')
    progress(100, 'Modelo disponível.')
    return name + ' instalado no Ollama.'
