"""Modelos de conversa do Ollama. A autorização fica no serviço, fora da janela."""
from orchard_language import tr
from concurrent.futures import ThreadPoolExecutor
import re
import time

try:
    import ollama_local as client
except ImportError:
    from desktop import ollama_local as client


# Tamanhos aproximados em bytes, segundo a biblioteca do Ollama. As etiquetas
# podem mudar e o motor pode reutilizar ficheiros de outras instalações.
def suggestions():
    return [
        dict(name='gemma3:1b', label='Gemma 3 1B', detail=tr('Leve · Perguntas curtas', 'Lightweight · Short questions'), size=806_000_000),
        dict(name='qwen3.5:0.8b', label='Qwen3.5 0.8B', detail=tr('Leve · Tarefas rápidas', 'Lightweight · Quick tasks'), size=1_322_069_277),
        dict(name='llama3.2:3b', label='Llama 3.2 3B', detail=tr('Conversa · Resumos', 'Chat · Summaries'), size=2_000_000_000),
        dict(name='phi4-mini:latest', label='Phi-4 Mini', detail=tr('Análise · Matemática', 'Analysis · Math'), size=2_500_000_000),
        dict(name='qwen3:4b', label='Qwen3 4B', detail=tr('Conversa · Raciocínio', 'Chat · Reasoning'), size=2_500_000_000),
        dict(name='qwen3.5:2b', label='Qwen3.5 2B', detail=tr('Equilíbrio · Uso diário', 'Balanced · Everyday use'), size=2_683_396_812),
        dict(name='qwen3.5:4b', label='Qwen3.5 4B', detail=tr('Equilíbrio · Texto e imagens', 'Balanced · Text and images'), size=3_324_173_934),
        dict(name='gemma3:4b', label='Gemma 3 4B', detail=tr('Visão · Texto e imagens', 'Vision · Text and images'), size=3_400_000_000),
        dict(name='mistral:7b', label='Mistral 7B', detail=tr('Escrita · Texto longo', 'Writing · Long text'), size=4_400_000_000),
        dict(name='qwen2.5-coder:7b', label='Qwen2.5 Coder 7B', detail=tr('Código · Programação', 'Code · Programming'), size=4_700_000_000),
        dict(name='deepseek-r1:8b', label='DeepSeek R1 8B', detail=tr('Raciocínio · Análise', 'Reasoning · Analysis'), size=5_200_000_000),
        dict(name='qwen3.5:9b', label='Qwen3.5 9B', detail=tr('Análise · Texto e imagens', 'Analysis · Text and images'), size=6_550_825_550),
    ]


SUGGESTIONS = suggestions()

# Só o catálogo oficial e os espaços de autores no mesmo registo. Sem URLs,
# outros servidores, seletores de origem, caminhos, parâmetros ou comandos.
_NAME = re.compile(r'(?:[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}/)?[a-zA-Z0-9][a-zA-Z0-9._-]{0,79}'
                   r'(?::[a-zA-Z0-9][a-zA-Z0-9._-]{0,79})?')


def _msg_changed():
    return tr('O modelo mudou. Atualiza a lista e revê a operação.', 'The model changed. Refresh the list and review the action.')


def _msg_invalid():
    return tr('Indica um modelo local do Ollama, por exemplo gemma3:1b ou autor/modelo:versão.', 'Enter a local Ollama model, such as gemma3:1b or author/model:version.')


def _msg_cancel():
    return tr('Pedido interrompido. Atualiza a lista para confirmar o estado local.', 'Request interrupted. Refresh the list to check local status.')
_CAPS = frozenset(('completion', 'tools', 'vision', 'thinking'))


def _name(value):
    if (not client._local_name(value) or not _NAME.fullmatch(value)
            or value.lower().partition(':')[0].endswith('-cloud')):
        raise ValueError(_msg_invalid())
    name = value if ':' in value else value + ':latest'
    if not client._local_name(name):
        raise ValueError(_msg_invalid())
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
                raise ValueError(tr('Não consegui verificar os nomes no Ollama local. Atualiza a lista.', 'Could not verify model names in local Ollama. Refresh your list.'))
            continue
        keys = {_key(n) for n in names}
        for key in keys:
            # Duas identidades na mesma entrada ou duas entradas com o mesmo
            # nome impedem qualquer alteração dessa etiqueta.
            index[key] = None if len(keys) != 1 or key in index else item
    return index


def _size(n):
    return f'{n/1e9:.2f} GB'.replace('.', tr(',', '.'))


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
    return dict(label=name, detail=tr('Ollama local · ', 'Local Ollama · ') + _size(size), size=size, digest=digest,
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
        raise ValueError(tr('Operação de modelo desconhecida.', 'Unknown model action.'))
    name = _name(name)
    key = _key(name)
    models = _index()
    if op == 'pull':
        if key in models:
            raise ValueError(tr('Já existe um modelo com esse nome no Ollama. Escolhe outra etiqueta.', 'Ollama already has a model with this name. Choose another tag.'))
        estimate = next((row['size'] for row in SUGGESTIONS if row['name'] == key), None)
        size = tr('Cerca de ', 'About ') + _size(estimate) if estimate else tr('Tamanho desconhecido', 'Unknown size')
        origin = tr('Catálogo do Ollama', 'Ollama catalog') if '/' not in key else tr('Comunidade do Ollama · ', 'Ollama community · ') + key.split('/')[0]
        detail = (tr(f'{name}\n{origin} · {size}\n\nO Ollama vai contactar o registo pela Internet e '
                  'guardar o modelo neste computador. O espaço necessário pode variar. '
                  'Confirma a origem e a licença. Outras aplicações locais também o poderão usar.',
                     f'{name}\n{origin} · {size}\n\nOllama will contact the registry over the internet and store the model on this computer. The space required may vary. Check the source and license. Other local apps may also use this model.'))
        return dict(op=op, name=name, detail=detail, size=estimate)
    row = _entry(models.get(key), time.monotonic() + 2)
    if not row or not row['removable']:
        raise ValueError(tr('Não consegui confirmar a versão local a remover. Atualiza os modelos.', 'Could not confirm which local version to remove. Refresh your models.'))
    detail = (tr(f'{row["label"]}\nOllama local · {_size(row["size"])}\n\nEsta remoção afeta todas as '
              'aplicações que usam o mesmo Ollama. Os ficheiros partilhados podem continuar no disco. '
              'O Orchard mantém as conversas. Para voltares a usar o modelo terás de o instalar novamente.',
                 f'{row["label"]}\nLocal Ollama · {_size(row["size"])}\n\nRemoval affects every app using the same Ollama instance. Shared files may remain on disk. Orchard keeps your chats. To use the model again, reinstall it.'))
    return dict(op=op, name=name, detail=detail, size=row['size'], digest=row['digest'])


def _check(stop):
    if stop.is_set():
        raise ValueError(_msg_cancel())


def _pull(plan, stop, progress):
    name = plan['name']
    progress(None, tr('A pedir o modelo ao Ollama…', 'Requesting the model from Ollama…'))
    totals, counts = {}, {}
    last = -1
    with client._response('/api/pull', dict(model=name, stream=True), stop) as response:
        while True:
            _check(stop)
            raw = response.readline(65537)
            if not raw or len(raw) > 65536:
                raise ValueError(tr('Transferência incompleta. Verifica o modelo e a ligação.', 'Incomplete download. Check the model and your connection.'))
            msg = client._decode(raw)
            status = msg.get('status')
            if status == 'success':
                return
            if status in ('verifying sha256 digest', 'writing manifest'):
                progress(None, tr('A verificar os ficheiros…', 'Verifying files…'))
                continue
            digest, total, count = msg.get('digest'), msg.get('total'), msg.get('completed')
            if not isinstance(digest, str) or not 0 < len(digest) <= 128:
                continue
            if type(total) is int and 0 < total < 2**53:
                totals[digest] = total
            if type(count) is int and 0 <= count < 2**53:
                counts[digest] = count
            if len(totals) > 256 or len(counts) > 256:
                raise ValueError(tr('O Ollama devolveu demasiados ficheiros para este modelo.', 'Ollama returned too many files for this model.'))
            # O Ollama comunica cada camada em separado, sem total geral.
            received = sum(counts.values())
            estimate = max(plan['size'] or 0, sum(totals.values()))
            percent = min(99, received * 100 // estimate) if estimate else None
            if percent is not None and percent > last:
                progress(percent, tr('A transferir · ', 'Downloading · ') + _size(received))
                last = percent


def execute(plan, stop, progress):
    """Só após confirmação do plano no serviço. Nunca aceitar uma URL da interface."""
    _check(stop)
    if not isinstance(plan, dict) or review(plan.get('op'), plan.get('name')) != plan:
        raise ValueError(_msg_changed())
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
            raise ValueError(tr('O modelo continua no Ollama. Atualiza a lista e tenta novamente.', 'The model is still in Ollama. Refresh your list and try again.'))
        return name + tr(' removido do Ollama.', ' removed from Ollama.')
    if not _entry(result.get(key), time.monotonic() + 2):
        raise ValueError(tr('Transferência concluída. Não consegui confirmar suporte para conversa local. '
                         'O modelo pode continuar no disco. Verifica-o no Ollama.',
                            'Download complete. Could not confirm support for local chat. The model may still be on disk. Check Ollama.'))
    progress(100, tr('Modelo disponível.', 'Model available.'))
    return name + tr(' instalado no Ollama.', ' installed in Ollama.')
