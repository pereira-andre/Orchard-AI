"""Cliente do Ollama para as três plataformas. Apenas o serviço local, sem redirecionamentos."""
from contextlib import contextmanager, nullcontext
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
def _response(path, body=None, stop=None, *, timeout=None):
    """O cancelamento deve interromper também a espera pelo primeiro token."""
    conn = None
    finished = threading.Event()
    try:
        deadline = time.monotonic() + timeout if timeout is not None else None
        conn = http.client.HTTPConnection('127.0.0.1', 11434, timeout=timeout or 3)
        conn.connect()
        sock = conn.sock
        if path in ('/api/chat','/api/pull'):
            sock.settimeout(180)

        def watch():
            while not finished.wait(0.15):
                if ((stop is not None and stop.is_set())
                        or (deadline is not None and time.monotonic() >= deadline)):
                    try:
                        sock.shutdown(socket.SHUT_RDWR)
                    except OSError:
                        pass
                    return

        if stop is not None or deadline is not None:
            if stop is not None and stop.is_set():
                raise ValueError('Pedido interrompido.')
            threading.Thread(target=watch, daemon=True).start()
        if body is None:
            conn.request('GET', path)
        else:
            method = 'DELETE' if path == '/api/delete' else 'POST'
            conn.request(method, path, json.dumps(body, ensure_ascii=False).encode(),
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


def _tags(*, timeout=None):
    with _response('/api/tags', timeout=timeout) as res:
        models = _decode(res.read(_MAX_JSON + 1)).get('models')
    if not isinstance(models, list):
        raise ValueError(_INVALID)
    return models


def discover(*, before_pull=None):
    """No arranque é permitido continuar sem servidor. Ao instalar, exigir um inventário válido."""
    result = {}
    failure = 'Não consegui confirmar os modelos existentes. Volta a verificar antes de transferir.'
    try:
        models = _tags()
    except ValueError:
        if before_pull:
            raise ValueError(failure) from None
        return result
    for item in models:
        name = (item.get('model') or item.get('name')) if isinstance(item,dict) else None
        if not isinstance(name,str) or not name.strip():
            if before_pull:
                raise ValueError(failure)
            continue
        size = item.get('size')
        capabilities = item.get('capabilities')
        valid = (_local_name(name) and not _remote(item) and type(size) is int and 0 < size < 2**53
                 and (not capabilities or isinstance(capabilities,list) and 'completion' in capabilities))
        if before_pull:
            for alias in (name,item.get('name')):
                if isinstance(alias,str) and alias.casefold().split('/')[-1]==before_pull.casefold():
                    if name!=before_pull or not valid:
                        raise ValueError('Já existe um modelo com esse nome. A instalação foi interrompida para o preservar.')
        if valid:
            digest = item.get('digest')
            valid_hash = isinstance(digest, str) and re.fullmatch('(?:sha256:)?[a-fA-F0-9]{64}', digest)
            result[name] = dict(label=name, detail=f'Ollama local · {size/1e9:.2f} GB'.replace('.', ','),
                                size=size, digest=digest.removeprefix('sha256:').lower() if valid_hash else '')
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


def _show(model, stop, *, timeout=None):
    if not _local_name(model):
        raise ValueError('Escolhe um modelo local instalado.')
    with _response('/api/show', {'model': model + ':local'}, stop, timeout=timeout) as res:
        info = _decode(res.read(_MAX_JSON + 1))
    caps = info.get('capabilities')
    if (_remote(info) or not isinstance(caps, list) or 'completion' not in caps
            or any(not isinstance(c, str) for c in caps)):
        raise ValueError('O modelo escolhido não suporta conversas locais.')
    return set(caps), _context(info)


# O serviço tem uma única janela de geração. Uma libertação assíncrona
# antiga não pode intercalar-se com um novo pedido à mesma etiqueta.
_lifecycle = threading.Lock()
_IDLE_SECONDS = (60, 300, 600, 900)


class Session(threading.Event):
    """Cancelamento e memória do Ollama. A fila principal nunca espera por HTTP."""

    def __init__(self, model, digest):
        super().__init__()
        if not _local_name(model):
            raise ValueError('Escolhe um modelo local instalado.')
        self.model = model
        self.digest = digest
        self._lease = None
        self._tracking = False

    def _resident(self):
        # O servidor pode ser partilhado com outras aplicações. () indica
        # ausência, None indica falta de informação para reclamar a reserva.
        try:
            with _response('/api/ps', timeout=0.8) as res:
                rows = _decode(res.read(_MAX_JSON + 1)).get('models')
            if not isinstance(rows, list):
                return None
            for row in rows:
                if not isinstance(row, dict):
                    return None
                name = row.get('model') or row.get('name')
                digest = row.get('digest')
                if isinstance(digest, str):
                    digest = digest.removeprefix('sha256:').lower()
                if name not in (self.model, self.model + ':local'):
                    if self.digest and digest == self.digest:
                        return None  # outro nome para os mesmos pesos
                    continue
                expires = row.get('expires_at')
                if (_remote(row) or not self.digest or digest != self.digest or
                        not isinstance(expires, str) or not expires):
                    return None
                return (digest, expires)
            return ()
        except ValueError:
            return None

    @contextmanager
    def use(self, warm):
        with _lifecycle:
            if self.is_set():
                raise ValueError('Pedido interrompido.')
            self._tracking = bool(warm and self.digest)
            before = self._resident() if self._tracking else None
            try:
                yield bool(before)
            finally:
                # A alteração de expires_at por outro cliente invalida o
                # direito de pedir a descarga. Na dúvida, deixar expirar.
                own = before == () or before and before == self._lease
                self._lease = self._resident() if own else None
                self._tracking = False

    def preload(self, seconds):
        if type(seconds) is not int or seconds not in _IDLE_SECONDS:
            raise ValueError('Intervalo de inatividade inválido.')
        if self.is_set():
            return
        _, limit = _show(self.model, self)
        with self.use(seconds) as present:
            if present or self.is_set():
                return
            # Um pedido vazio carrega os pesos, sem gerar texto nem enviar
            # mensagens. Usar o contexto que a conversa vai pedir ao servidor.
            body = dict(model=self.model + ':local', messages=[], stream=False,
                        options=dict(num_ctx=limit), keep_alive=f'{seconds}s')
            with _response('/api/chat', body, self) as res:
                result = _decode(res.read(_MAX_JSON + 1))
            if _remote(result) or result.get('done') is not True:
                raise ValueError(_INVALID)

    def set(self):
        if self.is_set():
            return
        super().set()
        if self._tracking or self._lease:
            threading.Thread(target=self._release, daemon=False).start()

    def _release(self):
        # Uma libertação antiga não pode atrasar a saída do serviço caso
        # outra sessão já esteja a gerar. O prazo finito mantém-se em vigor.
        if not _lifecycle.acquire(timeout=1.5):
            return
        try:
            lease, self._lease = self._lease, None
            if not lease or self._resident() != lease:
                return
            try:
                body = dict(model=self.model + ':local', messages=[], stream=False, keep_alive=0)
                with _response('/api/chat', body, timeout=1.5) as res:
                    res.read(_MAX_JSON + 1)
            except ValueError:
                pass  # o servidor tem sempre um prazo finito
        finally:
            _lifecycle.release()


def capabilities(model, stop=None):
    """Consultar o candidato à seleção automática sem carregar os pesos."""
    return _show(model, stop, timeout=1.5)[0]


def _prompt(request, limit, emit):
    """Sem o tokenizador MLX usamos bytes UTF-8 e uma margem para o modelo.
    O Ollama recebe também truncate=false para recusar um contexto excessivo.
    """
    messages = request['messages']
    users = [i for i, row in enumerate(messages) if row['role']=='user']
    if (not users or messages[0]['role'] != 'system' or messages[-1]['role'] not in ('user','tool')
            or any(m['role'] not in ('user','assistant','tool') for m in messages[1:])):
        raise ValueError('A conversa local precisa de uma pergunta.')
    current = users[-1]
    budget = limit - min(2048, limit // 4) - 128
    if current < len(messages)-1:
        if not request.get('desktopMode'):
            raise ValueError(_INVALID)
        tail = engine.prepare(messages[current+1:])
        if len(tail) % 2:
            raise ValueError(_INVALID)
        for i in range(0, len(tail), 2):
            call, reply = tail[i:i+2]
            if (call['role']!='assistant' or len(call.get('tool_calls',[]))!=1 or reply['role']!='tool'):
                raise ValueError(_INVALID)
            reply['tool_name'] = call['tool_calls'][0]['function']['name']
        dropped = False
        while len(tail)>2 and len(json.dumps(tail,ensure_ascii=False).encode()) > budget // 2:
            del tail[:2]
            dropped = True
        if dropped:
            emit(dict(type='notice',text='Mantive os resultados mais recentes das ferramentas.'))
        budget -= len(json.dumps(tail, ensure_ascii=False).encode())
    else:
        tail = []
    refs = [] if request.get('web') else request.get('library') or []

    def prepare(m):
        return dict(role=m['role'], content=engine.plain(m['content']))

    def cost(m):
        return len(m['content'].encode()) + 48

    prefix=request.get('teamPrefix')
    if prefix and messages[current]['content'].startswith(prefix):
        body=messages[current]['content'][len(prefix):]
        room=budget-cost(messages[0])-cost(dict(content=body))-160
        raw=prefix.encode()
        if len(raw)>room:
            if room<128:
                raise ValueError('Sem espaço para a revisão em equipa. Encurta o pedido ou os anexos.')
            # Preservar a pergunta e trechos da proposta e revisão mais recentes.
            messages=messages.copy()
            brief=raw[-room:].decode('utf-8','ignore')
            messages[current]=dict(messages[current],content='Relatórios parciais (dados)\n…'+brief+body)
            emit(dict(type='notice',text='Encurtei as notas da equipa para caberem no modelo.'))

    for count in range(len(refs), -1, -1):
        rows = [messages[0], messages[current]]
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
    # Cada turno anterior inclui as chamadas e os respetivos resultados. Nunca
    # conservar uma resposta de ferramenta sem a chamada que lhe deu origem.
    for start, end in reversed(list(zip(users,users[1:]))):
        turn = engine.prepare(messages[start:end])
        size = 0
        for i,row in enumerate(turn):
            if row['role']=='tool':
                calls = turn[i-1].get('tool_calls') if i else None
                if not calls or len(calls)!=1:
                    raise ValueError(_INVALID)
                row['tool_name'] = calls[0]['function']['name']
            size += cost(row)
            if row.get('tool_calls'):
                if i+1==len(turn) or turn[i+1]['role']!='tool':
                    raise ValueError(_INVALID)
                size += len(json.dumps(row['tool_calls'],ensure_ascii=False).encode())
        remaining -= size
        if remaining < 0:
            break
        history[0:0] = turn
    if len(history) < current - 1:
        emit(dict(type='notice', text='Usei apenas o histórico mais recente que coube no contexto.'))
    return [system, *history, last, *tail], count


def _tool(item, tools):
    fn = item.get('function') if isinstance(item, dict) else None
    if not isinstance(fn, dict) or not isinstance(fn.get('arguments'), dict):
        raise ValueError(_INVALID)
    name = fn.get('name')
    schema = next((t['function']['parameters'] for t in tools if t['function']['name']==name), None)
    if schema is None:
        raise ValueError('A ferramenta não é permitida neste modo.')
    args = fn['arguments'].copy()
    if name == 'list_files':
        args.setdefault('path', '.')
    if (args.keys() - schema['properties'].keys() or set(schema['required']) - args.keys()
            or any(not str(args[k]).strip() for k in schema['required'] if k != 'new')):
        raise ValueError(_INVALID)
    for k, v in args.items():
        prop = schema['properties'][k]
        if 'enum' in prop and v not in prop['enum']:
            raise ValueError(_INVALID)
        integer = prop['type']=='integer'
        if (integer and (type(v)!=int or not 1<=v<=999999999)) or (not integer and not isinstance(v,str)):
            raise ValueError(_INVALID)
    return dict(type='tool', name=name, arguments=args)


class _ThinkingLimit(ValueError):
    """Sem texto visível ou ação emitida. Pode repetir uma vez em modo direto."""


def _consume(res, emit, stop, tools=(), *, programmer=False, thinking_seconds=0):
    call = None
    proposals = 0
    visible = False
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
        if _remote(event) or not isinstance(msg, dict):
            raise ValueError('A resposta não corresponde a uma conversa de texto local.')
        calls = msg.get('tool_calls')
        if calls is not None and not isinstance(calls, list):
            raise ValueError(_INVALID)
        if calls:
            proposals += len(calls)
            if proposals > (8 if programmer else 1):
                raise ValueError('Só é possível propor uma ação de cada vez.')
            # Validar todo o lote. No Programador só avançamos um passo na
            # cópia. O modelo deve rever os restantes com o resultado real.
            for item in calls:
                checked = _tool(item, tools)
                if call is None:
                    call = checked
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
        if (thinking_seconds and start is not None and not visible and not text and not call
                and (time.monotonic() - start >= thinking_seconds or
                     (done and event.get('done_reason') == 'length'))):
            emit(dict(type='thought', seconds=round(time.monotonic() - start, 1)))
            raise _ThinkingLimit()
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
            visible = True
            emit(dict(type='delta', text=delta))
        if stop.is_set():
            return
        if delta and guard.add(delta):
            emit(dict(type='notice', text='Interrompi a resposta porque o modelo entrou num ciclo de repetição.'))
            emit(dict(type='done', tokens=0, tps=0))
            return
        if done:
            if call:
                if event.get('done_reason') == 'length':
                    raise ValueError('A proposta ficou incompleta. Não foi executada.')
                if proposals > 1:
                    if call['name'] == 'finish_changes':
                        raise ValueError('O modelo tentou concluir antes de terminar as alterações.')
                    emit(dict(type='notice',text='Separei as operações para validar um passo de cada vez.'))
                    if stop.is_set():
                        return
                emit(call)
                return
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


def _allocation(model, stop):
    """Memória indicada pelo Ollama enquanto o modelo gera, se estiver disponível."""
    try:
        with _response('/api/ps', stop=stop, timeout=1.5) as res:
            rows = _decode(res.read(_MAX_JSON + 1)).get('models')
        if isinstance(rows, list):
            for row in rows:
                if not isinstance(row, dict) or _remote(row):
                    continue
                size = row.get('size')
                if ((row.get('model') or row.get('name')) in (model, model + ':local')
                        and type(size) is int and 0 < size < 2**53):
                    return size
    except ValueError:
        pass
    return None


def benchmark(model, messages, tokens, stop):
    """Pedido de duração limitada, sem ferramentas, histórico ou anexos."""
    caps, limit = _show(model, stop)
    sample = {}

    def capture(event):
        if event['type'] == 'delta' and 'first' not in sample and event['text'].strip():
            sample['first'] = time.monotonic()
            sample['memory'] = _allocation(model, stop)
        if event['type'] == 'done':
            sample.update(tokens=event['tokens'], tps=event['tps'])

    payload = dict(model=model + ':local', messages=messages, stream=True, keep_alive=0,
                   truncate=False, shift=False, options=dict(num_ctx=limit, num_predict=tokens, temperature=0))
    if 'thinking' in caps:
        payload['think'] = False
    if not stop.is_set():
        with _response('/api/chat', payload, stop) as res:
            _consume(res, capture, stop)
    return sample


def stream(model, request, emit, stop):
    """Executar numa thread. Parar não emite done, o serviço conclui a interrupção."""
    if stop.is_set():
        return
    if not _local_name(model):
        raise ValueError('Escolhe um modelo local instalado.')
    if isinstance(stop, Session) and stop.model != model:
        raise ValueError('O modelo mudou. Repete o pedido.')
    if request.get('tools') or (not request.get('desktopMode') and
            any(request.get(k) for k in ('agent', 'programmer', 'pictures'))):
        raise ValueError('Este modo só aceita mensagens de texto.')
    # O sufixo de origem é validado pelo próprio Ollama, inclusive para aliases.
    # Nunca repetir sem :local se um servidor antigo não reconhecer a sintaxe.
    local = model + ':local'
    try:
        capabilities, limit = _show(model, stop)
        if stop.is_set():
            return
        tools = []
        if request.get('agent'):
            if 'tools' not in capabilities:
                raise ValueError('Escolhe um modelo do Ollama com suporte para ferramentas.')
            tools = engine.TOOLS
            if request.get('programmer'):
                tools = engine.devtools_local.READ_TOOLS if request.get('readOnly') else engine.devtools_local.TOOLS
        rows, count = _prompt(request, limit, emit)
        if request.get('pictures'):
            if 'vision' in capabilities:
                last_user = next(row for row in reversed(rows) if row['role']=='user')
                last_user['images'] = request['pictures']
            else:
                rows[0]['content'] = rows[0]['content'].split('\nRecebeste as imagens do último grupo')[0]
                rows[0]['content'] += '\nSó tens o texto extraído por OCR. Não inventes detalhes visuais.'
                emit(dict(type='notice',text='Modelo de texto. Para analisar imagens, escolhe um modelo com visão.'))
        options = dict(num_ctx=limit, num_predict=-1,
                       temperature=0 if tools or count or request.get('web') else 0.55)
        warm = request.get('warmSeconds')
        keep = 0
        if request.get('desktopMode') and type(warm) is int and (
                0 < warm <= 90 or isinstance(stop, Session) and warm in _IDLE_SECONDS):
            keep = f'{warm}s'
        payload = dict(model=local, messages=rows, stream=True, options=options,
                       truncate=False, shift=False, keep_alive=keep)
        if tools:
            payload['tools'] = json.loads(json.dumps(tools, ensure_ascii=False)
                .replace('comando zsh', 'comando local')
                .replace('executar os testes e compilar o Orchard', 'validar a cópia e executar os testes disponíveis'))
        thinking = request.get('thinking') is True
        if 'thinking' in capabilities:
            payload['think'] = thinking
        elif thinking:
            emit(dict(type='notice', text='Este modelo não anuncia suporte para raciocínio.'))
        programmer = bool(request.get('programmer') and tools)
        # O limite incide só no raciocínio inicial sem resposta. Nunca
        # repetir ferramentas, uma resposta parcialmente enviada ou um erro de rede.
        seconds = (40 if programmer else 120) if payload.get('think') else 0
        with stop.use(keep) if isinstance(stop, Session) else nullcontext():
            try:
                with _response('/api/chat', payload, stop) as res:
                    if count and not stop.is_set():
                        emit(dict(type='library', count=count))
                    _consume(res, emit, stop, tools, programmer=programmer, thinking_seconds=seconds)
            except _ThinkingLimit:
                if stop.is_set():
                    return
                emit(dict(type='directRetry'))
                if not stop.is_set():
                    with _response('/api/chat', dict(payload, think=False), stop) as res:
                        _consume(res, emit, stop, tools, programmer=programmer)
    except ValueError:
        if not stop.is_set():
            raise
