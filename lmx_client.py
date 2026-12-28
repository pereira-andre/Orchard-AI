"""Cliente local de texto do lmx-engine 0.3.0, protocolo 1 em stdin/stdout.

A descoberta e a autorização do executável pertencem ao gestor do Orchard.
Apenas load() cria um processo. A sessão admite um pedido de cada vez.
"""
from orchard_language import tr
from contextlib import contextmanager
import json
import os
import select
import struct
import subprocess
import threading
import time
import uuid


_MAX_FRAME = 16 * 1024**2
_MAX_ANSWER = 1024**2
_HELLO_TIMEOUT = 20
_LOAD_TIMEOUT = 300
_STREAM_TIMEOUT = 900
_IDLE_TIMEOUT = 180


def _msg_invalid():
    return tr('O LocalMaxxer enviou uma resposta inválida. Verifica a versão instalada.', 'LocalMaxxer sent an invalid response. Check the installed version.')


def _msg_stopped():
    return tr('Pedido ao LocalMaxxer interrompido.', 'LocalMaxxer request interrupted.')


def _msg_closed():
    return tr('O motor LocalMaxxer parou. Verifica o modelo e a memória disponível.', 'The LocalMaxxer engine stopped. Check the model and available memory.')


def _msg_timeout():
    return tr('O LocalMaxxer demorou demasiado a responder.', 'LocalMaxxer took too long to respond.')


def _msg_load_failed():
    return tr('O LocalMaxxer não carregou o modelo escolhido. Confirma os ficheiros e a memória disponível.', 'LocalMaxxer could not load your model. Check the files and available memory.')


def _msg_limit():
    return tr('O pedido excede os limites do LocalMaxxer. Encurta o texto e tenta novamente.', 'Your request exceeds the LocalMaxxer limits. Shorten it and try again.')


_LFM = 'lfm2.5-8b-a1b'
_QWEN = 'qwen4-35b-a3b'


def _frame(message):
    try:
        body = json.dumps(message, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()
    except (ValueError, TypeError, RecursionError):
        raise ValueError(tr('Usa mensagens de texto válidas.', 'Use valid text messages.')) from None
    if len(body) > _MAX_FRAME:
        raise ValueError(_msg_limit())
    return struct.pack('<I', len(body)) + body


def _messages(rows):
    if (not isinstance(rows, list) or not rows or
            any(not isinstance(m, dict) or set(m) != {'role', 'content'} or
                m['role'] not in ('user', 'system', 'assistant') or not isinstance(m['content'], str)
                for m in rows)):
        raise ValueError(tr('A integração com o LocalMaxxer aceita apenas mensagens de texto.', 'LocalMaxxer integration only accepts text.'))
    if sum(len(m['content']) for m in rows) > _MAX_FRAME:
        raise ValueError(_msg_limit())
    return [dict(role=m['role'], content=m['content']) for m in rows]


class Session:
    def __init__(self, exe, root, model, variant, context=8192):
        if not ((model == _LFM and variant == '') or
                (model == _QWEN and variant in ('q4_k_m', 'ud_iq2_xxs', 'ud_q5_k_m', 'q8_0'))):
            raise ValueError(tr('Este modelo ou variante do LocalMaxxer não é compatível com o Mac.', 'This LocalMaxxer model or variant is incompatible with Mac.'))
        if type(context) is not int or not 2048 <= context <= 128000:
            raise ValueError(tr('O contexto escolhido para o LocalMaxxer é inválido.', 'Invalid context selected for LocalMaxxer.'))
        self.exe, self.root = os.fspath(exe), os.fspath(root)
        self.model, self.variant, self.context = model, variant, context
        self._stop = threading.Event()
        self._operation = threading.Lock()
        self._child = None
        self._generating = None

    @contextmanager
    def _request(self):
        if not self._operation.acquire(blocking=False):
            raise ValueError(tr('O LocalMaxxer já está a responder a outro pedido.', 'LocalMaxxer is already answering another request.'))
        try:
            self._check()
            yield
        except (OSError, subprocess.SubprocessError):
            self._stop.set()
            raise ValueError(_msg_closed()) from None
        except BaseException:
            self._stop.set()
            raise
        finally:
            self._operation.release()
            if self._stop.is_set():
                self.close()

    def _check(self):
        if self._stop.is_set():
            raise ValueError(_msg_stopped())

    def _wait(self, stream, deadline, writing=False):
        # O serviço pode cancelar mesmo durante a leitura de um cabeçalho incompleto.
        while True:
            self._check()
            wait = deadline - time.monotonic()
            if wait <= 0:
                raise ValueError(_msg_timeout())
            r, w, _ = select.select([] if writing else [stream], [stream] if writing else [],
                                    [], min(.05, wait))
            if r or w:
                return

    def _send(self, data, deadline):
        stream = self._child.stdin
        rest = memoryview(_frame(data))
        while rest:
            self._wait(stream, deadline, writing=True)
            sent = stream.write(rest)
            if sent:
                rest = rest[sent:]

    def _read(self, size, deadline):
        stream = self._child.stdout
        data = bytearray()
        while len(data) < size:
            self._wait(stream, deadline)
            part = stream.read(min(size - len(data), 64 * 1024))
            if part == b'':
                raise ValueError(_msg_closed())
            if part:
                data.extend(part)
        return data

    def _receive(self, deadline):
        n, = struct.unpack('<I', self._read(4, deadline))
        if not 0 < n <= _MAX_FRAME:
            raise ValueError(_msg_invalid())
        raw = self._read(n, deadline)
        try:
            reply = json.loads(raw.decode('utf-8'))
        except (ValueError, RecursionError):
            raise ValueError(_msg_invalid()) from None
        self._check()
        if not isinstance(reply, dict) or not isinstance(reply.get('type'), str):
            raise ValueError(_msg_invalid())
        return reply

    def _reply(self, deadline):
        # No Mac, uma thread do motor envia progresso sem id durante o
        # aquecimento. Pode chegar antes de model_state ou durante a geração.
        # Preservar o prazo original e exigir id para todas as respostas.
        while True:
            msg = self._receive(deadline)
            if msg['type'] != 'warm_progress':
                return msg
            if (msg.get('id') is not None or type(msg.get('finished')) is not bool
                    or any(type(msg.get(k)) is not int or msg[k] < 0 for k in ('done', 'total'))):
                raise ValueError(_msg_invalid())

    def load(self):
        with self._request():
            if self._child is not None:
                if self._child.poll() is not None:
                    raise ValueError(_msg_closed())
                return
            if (not os.path.isabs(self.exe) or not os.path.isfile(self.exe)
                    or not os.path.isabs(self.root) or not os.path.isdir(self.root)):
                raise ValueError(tr('Atualiza a deteção do LocalMaxxer e dos seus modelos.', 'Refresh LocalMaxxer and its models.'))
            env = {k: os.environ[k] for k in ('HOME', 'TMPDIR', 'LANG') if k in os.environ}
            # Só os pesos revistos. Impedir que o motor procure outro modelo em turbo/.
            env.update(PATH='/usr/bin:/bin:/usr/sbin:/sbin', LMX_MODELS=self.root,
                       LMX_NOPIPE='1', LMX_NOTURBO='1')
            self._child = subprocess.Popen(
                [self.exe, 'serve', '--parent-pid', str(os.getpid())], cwd=os.path.dirname(self.exe),
                env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                bufsize=0, close_fds=True, start_new_session=True)
            os.set_blocking(self._child.stdin.fileno(), False)
            os.set_blocking(self._child.stdout.fileno(), False)
            hello = self._receive(time.monotonic() + _HELLO_TIMEOUT)
            if (hello.get('type') != 'hello' or hello.get('engine') != 'lmx-engine'
                    or type(hello.get('protocol')) is not int or hello['protocol'] != 1
                    or hello.get('inference') is not True):
                raise ValueError(tr('O motor não suporta o protocolo 1 de inferência do LocalMaxxer.', 'This engine does not support LocalMaxxer inference protocol 1.'))
            rid = uuid.uuid4().hex
            deadline = time.monotonic() + _LOAD_TIMEOUT
            # A aplicação usa o nome da pasta do LFM. O catálogo Rust devolve null.
            self._send(dict(type='load', id=rid, model=self.model, context=self.context,
                            variant=self.variant or 'LiquidAI-Q4_K_M', turbo=True), deadline)
            state = self._reply(deadline)
            if (state.get('type') != 'model_state' or state.get('id') != rid
                    or state.get('loaded') is not True or state.get('model') != self.model
                    or state.get('variant') != (self.variant or None)
                    or state.get('context') != self.context):
                raise ValueError(_msg_load_failed())

    def stream(self, messages, emit, *, max_tokens=2048, thinking=False):
        if type(max_tokens) is not int or not 1 <= max_tokens <= self.context:
            raise ValueError(_msg_limit())
        rows = _messages(messages)
        with self._request():
            if not self._child:
                raise ValueError(tr('Carrega primeiro o modelo do LocalMaxxer.', 'Load the LocalMaxxer model first.'))
            rid = uuid.uuid4().hex
            deadline = time.monotonic() + _STREAM_TIMEOUT
            # Evitar a chave agent, mesmo com valor false. No protocolo 1 a
            # presença dessa chave pode ativar as ferramentas externas do motor.
            self._send(dict(type='generate', id=rid, model=self.model, messages=rows,
                            max_tokens=max_tokens, effort='low' if thinking else 'off',
                            think_limit=max(1, max_tokens//2) if thinking else 0), deadline)
            self._generating = rid
            size = 0
            for _ in range(16 * max_tokens + 4096):
                reply = self._reply(min(deadline, time.monotonic() + _IDLE_TIMEOUT))
                if reply.get('id') != rid:
                    raise ValueError(_msg_invalid())
                kind = reply['type']
                if kind in ('gen_start', 'gen_progress'):
                    continue
                if kind == 'error':
                    raise ValueError(tr('O LocalMaxxer não conseguiu responder. Encurta o pedido ou escolhe outro modelo.', 'LocalMaxxer could not respond. Shorten your request or choose another model.'))
                if kind == 'done':
                    if type(reply.get('cancelled', False)) is not bool:
                        raise ValueError(_msg_invalid())
                    if reply.get('cancelled') is True:
                        raise ValueError(_msg_stopped())
                    stats = reply.get('stats')
                    if not isinstance(stats, dict):
                        raise ValueError(_msg_invalid())
                    count, tps = stats.get('tokens'), stats.get('tok_s')
                    if (type(count) is not int or not 0 <= count <= 2**31
                            or type(tps) not in (int, float) or not 0 <= tps <= 1e9):
                        raise ValueError(_msg_invalid())
                    if not size:
                        raise ValueError(tr('O LocalMaxxer não devolveu texto. Tenta novamente sem raciocínio.', 'LocalMaxxer returned no text. Try again with reasoning turned off.'))
                    self._generating = None
                    final = dict(type='done', tokens=count, tps=float(tps))
                    break
                if kind != 'tokens' or type(reply.get('think')) is not bool:
                    raise ValueError(_msg_invalid())
                if reply['think']:
                    continue
                text, redo = reply.get('text'), reply.get('redo', False)
                if not isinstance(text, str) or type(redo) is not bool:
                    raise ValueError(_msg_invalid())
                size = len(text) + (0 if redo else size)
                if size > _MAX_ANSWER:
                    raise ValueError(tr('A resposta do LocalMaxxer excedeu o tamanho máximo.', 'The LocalMaxxer response exceeded the size limit.'))
                try:
                    text.encode('utf-8')
                except UnicodeError:
                    raise ValueError(_msg_invalid()) from None
                if text or redo:
                    emit(dict(type='replace' if redo else 'delta', text=text))
            else:
                raise ValueError(_msg_invalid())
        # O próximo agente pode reutilizar o processo assim que receber done.
        self._check()
        emit(final)

    def close(self):
        """Cancelar na fila do serviço. Se houver E/S, a thread do pedido fecha os canais."""
        self._stop.set()
        if not self._operation.acquire(blocking=False):
            return
        try:
            child, self._child = self._child, None
            if child is None:
                return
            try:
                if child.poll() is None:
                    if self._generating:
                        child.stdin.write(_frame(dict(type='cancel', id=self._generating)))
                    child.stdin.write(_frame(dict(type='shutdown')))
            except OSError:
                pass
            finally:
                child.stdin.close()
                child.stdout.close()
            try:
                child.wait(timeout=.25)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        finally:
            self._operation.release()
