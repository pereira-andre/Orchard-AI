"""Ligação opcional do Orchard ao motor de texto do LocalMaxxer para Mac."""
from orchard_language import tr
import re
import threading
import time

import lmx_catalog
import lmx_client
import orchard_ollama

CONTEXT = 16384
# No LFM as instruções iniciais do motor são em inglês. Relembrar o idioma
# depois da pergunta, apenas na cópia enviada em Conversa sem ferramentas.
LANGUAGE_HINT = ('\n\nResponde em português de Portugal, exceto quando eu pedir outra língua. '
                 'Usa texto simples, sem blocos de código, salvo se forem necessários.')


def text_only():
    return (tr('O LocalMaxxer está disponível para texto na Conversa e na Mesa. '
             'Escolhe um modelo com ferramentas para este pedido.',
                'LocalMaxxer supports text in Chat and Agent Canvas. Choose a model with tools for this request.'))


def review():
    return tr('O LocalMaxxer ou os modelos mudaram. Atualiza a lista em Gerir modelos e revê a autorização.', 'LocalMaxxer or its models changed. Refresh the list under Manage models and review permissions.')


def session(fingerprint, model_key):
    """Só o inventário local decide os caminhos e a variante. Verificar de novo no arranque."""
    scan = lmx_catalog.scan()
    item = scan['items'].get(model_key)
    if not fingerprint or scan['fingerprint'] != fingerprint or not item:
        raise ValueError(review())
    return lmx_client.Session(scan['exe'], scan['root'], item['model'], item['variant'], context=CONTEXT)


class Connection(threading.Event):
    """As respostas são sempre consumidas na fila do serviço, incluindo cancelamentos."""
    def __init__(self, app, model):
        super().__init__()
        self.inbox = app.inbox
        self.fingerprint = app.manager.catalog.lmx_enabled
        self.model = model
        self.client = None

    def set(self):
        super().set()
        if self.client is not None:
            self.client.close()

    def emit(self, event):
        if not self.is_set():
            self.inbox.put(('engine', self, event))

    def load(self):
        try:
            self.client = session(self.fingerprint, self.model)
            if self.is_set():
                self.client.close()
                return
            self.client.load()
            self.emit(dict(type='ready'))
        except ValueError as exc:
            self.emit(dict(type='error', error=str(exc)))
        except Exception:
            self.emit(dict(type='error', error=tr('Não consegui iniciar o LocalMaxxer. Atualiza os modelos.', 'Could not start LocalMaxxer. Refresh your models.')))

    def generate(self, request):
        def event(row):
            self.emit(dict(row, id=request['id']))
        try:
            if any(request.get(k) for k in ('pictures','agent','programmer','tools','web')):
                raise ValueError(text_only())
            # O orçamento de texto e as referências são os mesmos usados com o Ollama.
            # Este passo é local. Não abre ligação a nenhum servidor.
            messages, count = orchard_ollama.client._prompt(request, CONTEXT, event)
            if any(m.get('tool_calls') or m['role']=='tool' for m in messages):
                raise ValueError(text_only())
            if count:
                event(dict(type='library', count=count))
            if not self.is_set():
                self.client.stream(messages, event, max_tokens=2048, thinking=bool(request.get('thinking')))
        except ValueError as exc:
            event(dict(type='error', error=str(exc)))
        except Exception:
            event(dict(type='error', error=tr('O LocalMaxxer parou. Verifica a memória e a versão do motor.', 'LocalMaxxer stopped. Check available memory and the engine version.')))


def start(app, model, preload=False):
    catalog = app.manager.catalog
    if not catalog.lmx_enabled or not catalog.installed(model):
        raise ValueError(review())
    if (app.model == model and isinstance(app.proc, Connection) and not app.proc.is_set()
            and app.proc.fingerprint == catalog.lmx_enabled):
        if not preload:
            if app.ready:
                app.submit()
            else:
                app.active['awaitingModel'] = True
        return
    app.release()
    app.proc = Connection(app, model)
    app.model, app.ready = model, False
    app.last = time.monotonic()
    if not preload:
        app.status(tr('A carregar o modelo no LocalMaxxer…', 'Loading the model in LocalMaxxer…'))
    threading.Thread(target=app.proc.load, daemon=True).start()


def mesa_text(text):
    """O LFM pode embrulhar até uma palavra numa caixa de texto simples."""
    plain = re.fullmatch(r"```(?:text|plaintext)\r?\n(.*?)\r?\n```", text, re.S)
    return plain.group(1) if plain and '```' not in plain.group(1) else text


def _adapt(active, preferences, request):
    rows = request['messages']
    last = rows[-1]
    if last['role'] != 'user' or not isinstance(last.get('content'), str):
        return request
    content = last['content']
    if active.get('mesaRole'):
        content = (tr('Tarefa: ', 'Task: ') + active['mesaRole'] +
                   tr('\nUsa apenas o texto seguinte. Se faltar algum dado, indica que não consta.'
                   '\n\nTexto de entrada:\n',
                      '\nUse only the following text. If information is missing, say it is not provided.\n\nInput text:\n') + content)
    elif not active.get('mesa') and not active.get('team') and not preferences.get('instructions'):
        content += tr(LANGUAGE_HINT, '\n\nReply in English unless I ask for another language. Use plain text, with code blocks only when necessary.')
    return dict(request, messages=[*rows[:-1], dict(last, content=content)])


def stream(app, request):
    app.last = time.monotonic()
    if app.model == 'lmx:lfm2.5-8b-a1b':
        request = _adapt(app.active, app.prefs, request)
    threading.Thread(target=app.proc.generate, args=(request,), daemon=True).start()
