"""Chat da edição para PC. Apenas o serviço local do Ollama, sem redirecionamentos."""
from contextlib import contextmanager
import http.client
import json
import re
import socket
import threading
import time

import citations
import engine


_NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9._/-]*(?::[A-Za-z0-9][A-Za-z0-9._-]*)?')
_MAX_JSON = 2 * 1024**2
_INVALID = 'O Ollama local devolveu uma resposta inválida. Verifica a versão instalada.'
_UNAVAILABLE = 'Abre o Ollama neste computador e atualiza os modelos no Orchard.'


def _local_name(name):
    return (isinstance(name, str) and len(name) <= 180 and _NAME.fullmatch(name)
            and '..' not in name and not name.lower().endswith((':cloud', '-cloud', ':local')))


def _remote(info):
    return info.get('remote_model') or info.get('remote_host')


def _decode(raw):
    try:
        if len(raw) > _MAX_JSON:
            raise ValueError()
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError()
    except (ValueError, RecursionError):
        raise ValueError(_INVALID) from None
    if data.get('error'):
        raise ValueError('O Ollama não concluiu o pedido. Verifica o modelo e a memória disponível.')
    return data


@contextmanager
def _response(path, body=None, stop=None):
    """O cancelamento deve interromper também a espera pelo primeiro token."""
    conn = None
    finished = threading.Event()
    try:
        conn = http.client.HTTPConnection('127.0.0.1', 11434, timeout=3)
        conn.connect()
        sock = conn.sock
        if path == '/api/chat':
            sock.settimeout(180)

        def watch():
            while not finished.wait(0.15):
                if stop.is_set():
                    try:
                        sock.shutdown(socket.SHUT_RDWR)
                    except OSError:
                        pass
                    return

        if stop is not None:
            if stop.is_set():
                raise ValueError('Pedido interrompido.')
            threading.Thread(target=watch, daemon=True).start()
        if body is None:
            conn.request('GET', path)
        else:
            conn.request('POST', path, json.dumps(body, ensure_ascii=False).encode(),
                         {'Content-Type': 'application/json'})
        with conn.getresponse() as response:
            if response.status != 200:
                if path == '/api/chat':
                    raise ValueError('O Ollama recusou a conversa. Encurta o pedido ou escolhe outro modelo local.')
                raise ValueError('Atualiza o Ollama e confirma que o modelo está instalado localmente.')
            yield response
    except TimeoutError:
        raise ValueError('O Ollama local demorou demasiado a responder.') from None
    except (OSError, http.client.HTTPException):
        raise ValueError(_UNAVAILABLE) from None
    finally:
        finished.set()
        if conn is not None:
            conn.close()


def discover():
    """Inventário leve. A identificação local é reconfirmada ao enviar o pedido."""
    result = {}
    try:
        with _response('/api/tags') as res:
            models = _decode(res.read(_MAX_JSON + 1)).get('models')
    except ValueError:
        return result
    if not isinstance(models, list):
        return result
    for item in models:
        if not isinstance(item, dict) or _remote(item):
            continue
        name = item.get('model') or item.get('name')
        size = item.get('size')
        capabilities = item.get('capabilities')
        if not _local_name(name) or type(size) is not int or size <= 0:
            continue
        if capabilities and (not isinstance(capabilities, list) or 'completion' not in capabilities):
            continue
        result[name] = dict(label=name, detail=f'Ollama local · {size/1e9:.2f} GB'.replace('.', ','))
    return result


def _context(info):
    meta = info.get('model_info') or {}
    if not isinstance(meta, dict):
        raise ValueError(_INVALID)
    # O limite do Orchard prevalece mesmo se o modelo admitir janelas maiores.
    architecture = meta.get('general.architecture')
    key = f'{architecture}.context_length'
    if key in meta:
        limits = [meta[key]]
    else:
        limits = [v for k, v in meta.items() if k.endswith('.context_length')]
    if any(type(n) is not int or n < 1024 for n in limits):
        raise ValueError('O modelo não indica um contexto suficiente para a conversa.')
    return min(16384, min(limits, default=4096))


def _prompt(request, limit, emit):
    """Sem o tokenizador MLX usamos bytes UTF-8 e uma margem para o modelo.
    O Ollama recebe também truncate=false para recusar um contexto excessivo.
    """
    messages = request['messages']
    if (len(messages) < 2 or messages[0]['role'] != 'system' or messages[-1]['role'] != 'user'
            or any(m['role'] not in ('user', 'assistant') for m in messages[1:])):
        raise ValueError('A conversa local precisa de uma pergunta.')
    budget = limit - min(2048, limit // 4) - 128
    refs = [] if request.get('web') else request.get('library') or []

    def prepare(m):
        return dict(role=m['role'], content=engine.plain(m['content']))

    def cost(m):
        return len(m['content'].encode()) + 48

    for count in range(len(refs), -1, -1):
        rows = [messages[0], messages[-1]]
        if count:
            rows = citations.enrich(rows, refs[:count])
        system, last = map(prepare, rows)
        remaining = budget - cost(system) - cost(last)
        if remaining >= 0:
            break
    else:
        raise ValueError('O pedido não cabe no modelo. Reduz os anexos ou as instruções ou encurta a pergunta.')
    if request.get('focused') and not count:
        raise ValueError('Não há espaço para este excerto. Encurta o pedido ou abre uma conversa nova.')
    if count < len(refs):
        emit(dict(type='notice', text='Alguns excertos da biblioteca ficaram de fora por falta de espaço.'))

    history = []
    for m in reversed(messages[1:-1]):
        row = prepare(m)
        remaining -= cost(row)
        if remaining < 0:
            break
        history.append(row)
    if history and history[-1]['role'] == 'assistant':
        history.pop()
    if len(history) < len(messages) - 2:
        emit(dict(type='notice', text='Usei apenas o histórico mais recente que coube no contexto.'))
    return [system, *reversed(history), last], count


def _consume(res, emit, stop):
    output = engine.Output()
    guard = engine.RepetitionGuard()
    start = None
    last_tick = -1
    while not stop.is_set():
        raw = res.readline(_MAX_JSON + 1)
        if stop.is_set():
            return
        if not raw:
            raise ValueError('A ligação ao Ollama terminou antes de concluir a resposta.')
        event = _decode(raw)
        msg = event.get('message', {})
        if _remote(event) or not isinstance(msg, dict) or msg.get('tool_calls'):
            raise ValueError('A resposta não corresponde a uma conversa de texto local.')
        text = msg.get('content', '')
        if not isinstance(text, str):
            raise ValueError(_INVALID)
        if msg.get('thinking'):
            if start is None:
                start = time.monotonic()
            elapsed = int(time.monotonic() - start)
            if elapsed > last_tick:
                emit(dict(type='thinking', seconds=elapsed))
                last_tick = elapsed
        done = event.get('done') is True
        if start is not None and (text or done):
            emit(dict(type='thought', seconds=round(time.monotonic() - start, 1)))
            start = None
        delta = output.feed(text)
        if output.call is not None:
            raise ValueError('O modelo pediu uma ferramenta. Não foi executada nenhuma operação.')
        if done:
            delta += output.finish()
        if delta:
            delta.encode('utf-8')
            emit(dict(type='delta', text=delta))
        if stop.is_set():
            return
        if delta and guard.add(delta):
            emit(dict(type='notice', text='Interrompi a resposta porque o modelo entrou num ciclo de repetição.'))
            emit(dict(type='done', tokens=0, tps=0))
            return
        if done:
            if event.get('done_reason') == 'length':
                if not output.visible:
                    raise ValueError('O contexto esgotou-se. Encurta o pedido ou desliga o raciocínio.')
                emit(dict(type='notice', text='O modelo atingiu o limite do contexto antes de concluir a resposta.'))
            tokens = event.get('eval_count', 0)
            nanos = event.get('eval_duration', 0)
            if any(type(n) is not int or not 0 <= n < 2**63 for n in (tokens, nanos)):
                raise ValueError(_INVALID)
            emit(dict(type='done', tokens=tokens, tps=round(tokens * 1e9 / nanos, 1) if nanos else 0))
            return


def stream(model, request, emit, stop):
    """Executar numa thread. Parar não emite done, o serviço conclui a interrupção."""
    if stop.is_set():
        return
    if not _local_name(model):
        raise ValueError('Escolhe um modelo local instalado.')
    if any(request.get(k) for k in ('agent', 'programmer', 'pictures', 'tools')):
        raise ValueError('Este modo só aceita mensagens de texto.')
    # O sufixo de origem é validado pelo próprio Ollama, inclusive para aliases.
    # Nunca repetir sem :local se um servidor antigo não reconhecer a sintaxe.
    local = model + ':local'
    try:
        with _response('/api/show', {'model': local}, stop) as res:
            info = _decode(res.read(_MAX_JSON + 1))
        if stop.is_set():
            return
        capabilities = info.get('capabilities')
        if _remote(info) or not isinstance(capabilities, list) or 'completion' not in capabilities:
            raise ValueError('O modelo escolhido não suporta conversas locais.')
        limit = _context(info)
        rows, count = _prompt(request, limit, emit)
        predict = -1 if engine.continuous_output(request['messages']) else (450 if request.get('web') else 2048)
        options = dict(num_ctx=limit, num_predict=predict,
                       temperature=0 if count or request.get('web') else 0.55)
        payload = dict(model=local, messages=rows, stream=True, options=options,
                       truncate=False, shift=False, keep_alive=0)
        thinking = request.get('thinking') is True
        if 'thinking' in capabilities:
            payload['think'] = thinking
        elif thinking:
            emit(dict(type='notice', text='Este modelo não anuncia suporte para raciocínio.'))
        with _response('/api/chat', payload, stop) as res:
            if count and not stop.is_set():
                emit(dict(type='library', count=count))
            _consume(res, emit, stop)
    except ValueError:
        if not stop.is_set():
            raise
