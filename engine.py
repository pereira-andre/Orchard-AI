"""Orchard AI. Motor MLX local. Um pedido JSON por linha, sem servidor HTTP."""
import copy
from collections import deque
import json
import os
from pathlib import Path
import re
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import devtools_local
from orchard_language import english, tr
import citations
import vision_local
import mlx_catalog
from model_catalog import BASE, PATHS, installed
INPUT_LIMIT = 8192
# A cache de atenção conserva o pedido e os tokens recentes da resposta.
# O tamanho desta janela não limita a quantidade de texto produzido.
RECENT_TOKENS = 16384
THINK_LIMIT = 1024


def tool(name, description, required, **properties):
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": properties, "required": required},
    }}


def tools():
    PATH = {"type": "string", "description": tr("Caminho relativo à pasta do projeto.", 'Path relative to the project folder.')}
    return [
        tool("list_files", tr("Lista uma pasta do projeto. Usa . para a raiz.", 'List a project folder. Use . for its root.'),
             ["path"], path=PATH),
        tool("read_file", tr("Lê um ficheiro do projeto. A primeira linha é a 1.", 'Read a project file. Line numbers start at 1.'),
             ["path"], path=PATH, start_line={"type": "integer", "minimum": 1}),
        tool("write_file", tr("Abre uma pré-visualização para criar ou substituir um ficheiro. Não grava. Chama diretamente para apresentar a proposta ao utilizador.", 'Preview a new or replacement file. This does not save it. Call directly to present a proposal to the user.'),
             ["path", "content"], path=PATH,
             content={"type": "string", "description": tr("Texto completo, sem delimitadores de código.", 'Complete content without code fences.')}),
        tool("web_search", tr("Propõe uma pesquisa na Internet para responder com informação atual. Envia só termos públicos e sem dados privados.", 'Propose a web search for up-to-date information. Send public terms only. Exclude private information.'),
             ["query"], query={"type":"string","description":tr("Termos da pesquisa.", 'Search terms.')}),
        tool("run_command", tr("Propõe um comando zsh na pasta do projeto. Usa para terminal e testes. Para apagar, usa trash_file.", 'Propose a terminal command in the project folder for local commands and tests. Use trash_file to delete.'),
             ["command"], command={"type":"string","description":tr("Comando local exato, uma só linha, sem rede e sem sudo.", 'Exact local command on one line. No network or sudo.')}),
        tool("trash_file", tr("Propõe mover um ficheiro da pasta do projeto para o Lixo, incluindo ficheiros ZIP.", 'Propose moving a file, including ZIP files, from the project folder to the Trash.'),
             ["path"], path=PATH),
        tool("manage_file", tr("Cria uma pasta (mkdir), copia um ficheiro (copy) ou move/muda o nome de um ficheiro (move).", 'Create a folder (mkdir), copy a file (copy), or move or rename a file (move).'),
             ["operation","path"], operation={"type":"string","enum":["mkdir","copy","move"]},path=PATH,
             destination={"type":"string","description":tr("Caminho relativo completo do destino. Omite para mkdir.", 'Full relative destination path. Omit it for mkdir.')}),
    ]


TOOLS = tools()
NAMES = {t["function"]["name"] for t in TOOLS + devtools_local.TOOLS}


class RequestError(Exception):
    pass


def send(kind, **fields):
    print(json.dumps({"type": kind, **fields}, ensure_ascii=False, allow_nan=False), flush=True)


def plain(text):
    # Os separadores de mensagens não podem ser introduzidos por um anexo.
    return re.sub(r"<(?=\||/?tool_response>|/?tool_call>|/?think>)", "<\u200b", text)


def prepare(messages):
    result = []
    for msg in messages:
        role = msg["role"]
        content = msg.get("content") or ""
        if isinstance(content, list):
            content = "\n".join(part["text"] for part in content if part.get("type") == "text")
        item = {"role": role, "content": plain(content)}
        if role == "assistant" and msg.get("tool_calls"):
            item["tool_calls"] = []
            for call in msg["tool_calls"]:
                fn = call.get("function", call)
                args = fn["arguments"]
                if isinstance(args, str):
                    args = json.loads(args)
                if fn["name"] not in NAMES or not isinstance(args, dict):
                    raise RequestError(tr("Não foi possível interpretar o histórico de ações.", 'Could not read the action history.'))
                args = {k: plain(v) if isinstance(v, str) else v for k, v in args.items()}
                item["tool_calls"].append({"function": {"name": fn["name"], "arguments": args}})
        result.append(item)
    return result


def _chat_parts(parts, fold_system):
    # Alguns templates de conversa só admitem user/assistant. Manter as regras
    # separadas até aqui para não as perder ao encurtar o histórico.
    if (fold_system and len(parts) >= 2 and parts[0]["role"] == "system"
            and parts[1]["role"] == "user"):
        first = dict(parts[1], content=parts[0]["content"] + "\n\n" + parts[1]["content"])
        return [first, *parts[2:]]
    return parts


def prompt_for(tokenizer, messages, agent, limit=INPUT_LIMIT, *, thinking=False, programmer=False, read_only=False, fold_system=False):
    """Preserva as instruções, o pedido e os pares de ferramenta e resultado."""
    rows = prepare(messages)
    first = int(bool(rows and rows[0]["role"] == "system"))
    users = [i for i, row in enumerate(rows) if row["role"] == "user"]
    if not users:
        raise RequestError(tr("Escreve uma mensagem para iniciar a conversa.", 'Type a message to start the chat.'))

    def render(parts):
        return tokenizer.apply_chat_template(
            _chat_parts(parts, fold_system), add_generation_prompt=True, enable_thinking=thinking, tokenize=True,
            tools=(devtools_local.READ_TOOLS if read_only else devtools_local.TOOLS) if programmer else TOOLS if agent else None,
        )

    tokens = render(rows)
    if len(tokens) <= limit:
        return tokens, False
    if len(users) > 1:
        # Pesquisa binária por turnos completos, sem separar chamadas e resultados.
        left, right = 1, len(users) - 1
        while left < right:
            index = (left + right) // 2
            if len(render(rows[:first] + rows[users[index]:])) <= limit:
                right = index
            else:
                left = index + 1
        rows = rows[:first] + rows[users[left]:]
        tokens = render(rows)

    while len(tokens) > limit:
        calls = [i for i, row in enumerate(rows) if row.get("tool_calls")]
        if len(calls) < 2:
            break
        del rows[calls[0]:calls[1]]
        tokens = render(rows)

    # Um anexo ou o último resultado pode, sozinho, ultrapassar o orçamento.
    # Preserva o início e o fim, onde costuma estar a pergunta da pessoa.
    while len(tokens) > limit:
        row = max(rows[first:] if programmer else rows, key=lambda x: len(x["content"]))
        ids = tokenizer.encode(row["content"], add_special_tokens=False)
        if len(ids) < 128:
            raise RequestError(tr("O pedido é demasiado longo. Envia um excerto mais curto.", 'The request is too long. Send a shorter excerpt.'))
        keep = max(48, len(ids) - (len(tokens) - limit) - 40)
        split = keep * 2 // 3
        row["content"] = (tokenizer.decode(ids[:split]) + tr("\n[… excerto omitido …]\n", '\n[… excerpt omitted …]\n')
                          + tokenizer.decode(ids[split - keep:]))
        tokens = render(rows)
    return tokens, True


def reference_budget(tokenizer, messages, refs, limit, thinking, *, fold_system=False):
    """Reservar a pergunta e as instruções antes de admitir excertos completos."""
    for count in range(len(refs), 0, -1):
        rows = citations.enrich(messages, refs[:count])
        minimum = prepare([rows[0],rows[-1]])
        tokens = tokenizer.apply_chat_template(_chat_parts(minimum, fold_system), add_generation_prompt=True,
                    enable_thinking=thinking, tokenize=True, tools=None)
        if len(tokens) <= limit:
            return rows, count
    return messages, 0


def parse_call(raw, programmer=False):
    """Aceita só uma chamada Qwen completa. Um ficheiro cortado nunca é proposto."""
    invalid = RequestError(tr("A ação ficou incompleta. Tenta um pedido mais curto ou específico.", 'The action is incomplete. Try a shorter or more specific request.'))
    fn = re.fullmatch(r"\s*<function=([a-z_]+)>(.*?)</function>\s*", raw, re.S)
    if not fn or fn[1] not in NAMES:
        raise invalid
    name = fn[1]
    args = {}
    params = fn[2].strip()
    while params:
        p = re.match(r"<parameter=([a-z_]+)>(.*?)</parameter>", params, re.S)
        if not p or p[1] in args:
            raise invalid
        # Remover apenas os dois separadores introduzidos pelo template.
        args[p[1]] = p[2].removeprefix("\n").removesuffix("\n")
        params = params[p.end():].lstrip()
    if name == "list_files":
        args.setdefault("path", ".")
    if name == "read_file" and "start_line" in args:
        if not re.fullmatch(r"[1-9][0-9]{0,8}", args["start_line"]):
            raise invalid
        args["start_line"] = int(args["start_line"])
    specs = devtools_local.TOOLS if programmer else TOOLS
    schema = next((t["function"]["parameters"] for t in specs if t["function"]["name"] == name), None)
    if schema is None:
        raise invalid
    if (args.keys() - schema["properties"].keys() or set(schema["required"]) - args.keys()
            or any(not str(args[k]).strip() for k in schema["required"] if k != "new")):
        raise invalid
    return {"name": name, "arguments": args}


class Output:
    """Trata delimitadores mesmo quando divididos entre vários tokens."""
    markers = ("<think>", "</think>", "<tool_call>", "</tool_call>", "<|im_end|>", "<|im_start|>")

    def __init__(self, thinking=False):
        # Com raciocínio, a abertura de <think> já vem no prompt Qwen.
        self.hidden = thinking
        self.pending = ""
        self.call = None
        self.closed = False
        self.visible = False

    def feed(self, text):
        output = []
        self.pending += text
        while self.pending and not self.closed:
            if self.call is not None:
                self.call += self.pending
                self.pending = ""
                if "</tool_call>" in self.call:
                    self.call = self.call.split("</tool_call>", 1)[0]
                    self.closed = True
                break
            before, start, after = self.pending.partition("<")
            if before and not self.hidden:
                output.append(before)
            self.pending = start + after
            if not self.pending:
                break
            marker = next((m for m in self.markers if self.pending.startswith(m)), None)
            if marker:
                self.pending = self.pending[len(marker):]
                if marker in ("<think>", "</think>"):
                    self.hidden = marker == "<think>"
                elif not self.hidden and marker == "<tool_call>":
                    self.call = ""
                elif not self.hidden:
                    self.closed = True
            elif any(m.startswith(self.pending) for m in self.markers):
                break
            else:
                if not self.hidden:
                    output.append("<")
                self.pending = after
        result = "".join(output)
        self.visible |= bool(result.strip())
        return result

    def finish(self):
        # Um fragmento de código pode acabar em '<' ou '</'. Não o perder.
        if self.hidden or self.closed or self.call is not None:
            return ""
        remaining, self.pending = self.pending, ""
        self.visible |= bool(remaining.strip())
        return remaining


class RepetitionGuard:
    """Interromper apenas ciclos persistentes, não listas ou parágrafos semelhantes."""
    def __init__(self):
        self.recent = deque(maxlen=1024)
        self.count = 0

    def add(self, token):
        self.recent.append(token)
        self.count += 1
        if self.count % 64 or len(self.recent) < self.recent.maxlen:
            return False
        tail = list(self.recent)
        return any(tail[:-n] == tail[n:] for n in range(1, 129))


class Engine:
    def __init__(self, path):
        from mlx_lm import load
        # A edição só de texto do 9B usa o nome qwen3_5_text. O MLX local
        # suporta estes pesos na implementação Qwen3.5 integrada.
        config = json.loads((path / "config.json").read_text())
        self.path,self.config=path,config
        kind = config["model_type"]
        self.text_only = kind in mlx_catalog.FAMILIES
        self.fold_system = kind in ("mistral", "gemma", "gemma2", "gemma3_text")
        self.context = INPUT_LIMIT + RECENT_TOKENS
        if self.text_only:
            key = "mlx:" + path.name
            if PATHS.get(key) != path or not installed(key):
                raise RequestError(tr("Volta a verificar a pasta do modelo MLX.", 'Check the MLX model folder again.'))
            context = config.get("max_position_embeddings")
            if type(context) is int and context >= 512:
                self.context = min(self.context, context)
        elif kind not in ("qwen3_5", "qwen3_5_text"):
            raise RequestError(tr("Configuração de modelo incompatível.", 'Incompatible model configuration.'))
        self.model, self.tokenizer = load(str(path), model_config={"model_type": kind if self.text_only else "qwen3_5"},
                                          tokenizer_config={"trust_remote_code": False, "local_files_only": True},
                                          trust_remote_code=False)
        self.prefix = []
        self.cache = None

    def prefill(self, tokens, emit, vectors=None):
        import mlx.core as mx
        from mlx_lm.models.cache import make_prompt_cache, KVCache, RotatingKVCache

        # A Qwen3.5 tem camadas recorrentes. Reutiliza só prefixos exatos.
        # A sequência final de geração muda no histórico do turno seguinte.
        prefix = tokens[:-1] if vectors is not None else tokens[:-12]
        if self.cache is None or prefix[:len(self.prefix)] != self.prefix:
            self.prefix = []
            self.cache = make_prompt_cache(self.model)
        begin = len(self.prefix)
        total = len(prefix) - begin
        if total > 512:
            emit("prefill", done=0, total=total)
        for start in range(begin, len(prefix), 512):
            part = mx.array([prefix[start:start + 512]])
            if vectors is None:
                self.model(part, cache=self.cache)
            else:
                self.model(part, cache=self.cache, input_embeddings=vectors[:,start:start+part.shape[1]])
            mx.eval([layer.state for layer in self.cache])
            mx.clear_cache()
            if total > 512:
                emit("prefill", done=min(total, start + 512 - begin), total=total)
        self.prefix = prefix
        # A Qwen mistura camadas recorrentes com camadas de atenção. Rodar
        # apenas estas últimas, numa cópia exclusiva desta geração.
        cache = []
        for layer in self.cache:
            if isinstance(layer, KVCache):
                window = RotatingKVCache(max_size=min(self.context, len(tokens) + RECENT_TOKENS), keep=len(tokens))
                if layer.offset:
                    window.update_and_fetch(*layer.keys_and_values())
                cache.append(window)
            else:
                cache.append(copy.deepcopy(layer))
        return tokens[len(prefix):], cache

    def answer(self, request):
        def emit(kind, **fields):
            send(kind, id=request["id"], **fields)

        agent = request.get("agent") is True
        thinking = request.get("thinking") is True
        programmer = agent and request.get("programmer") is True
        pictures=request.get('pictures',[])
        text_only = getattr(self, "text_only", False)
        fold_system = getattr(self, "fold_system", False)
        if text_only:
            if agent or pictures:
                raise RequestError(tr("Este modelo MLX só aceita texto. Usa a Conversa ou escolhe outro modelo.", 'This MLX model supports text only. Use Chat or choose another model.'))
            if thinking:
                emit("notice", text=tr("O raciocínio opcional está desligado para este modelo MLX de texto.", 'Optional reasoning is unavailable for this text-only MLX model.'))
                thinking = False
                request = dict(request, thinking=False)
        if len(pictures)>6:
            raise RequestError(tr("Demasiadas imagens.", 'Too many images.'))
        limit=INPUT_LIMIT-vision_local.cost(pictures)
        if text_only:
            limit = min(limit, self.context - min(1024, self.context // 4))
        refs=request.get('library')
        if refs and not agent and not request.get('web'):
            rows, count=reference_budget(self.tokenizer,request['messages'],refs,limit,thinking,fold_system=fold_system)
            if not count and request.get('focused'):
                raise RequestError(tr('Não há espaço para este excerto. Encurta o pedido ou abre uma conversa nova.', 'This excerpt does not fit. Shorten the request or start a new chat.'))
            if count < len(refs):
                emit("notice",text=tr("Alguns excertos da biblioteca ficaram de fora por falta de espaço no contexto.", 'Some library excerpts did not fit in the context window.'))
            request=dict(request,messages=rows)
            emit("library",count=count)
        tokens, trimmed = prompt_for(self.tokenizer, request["messages"], agent, thinking=thinking,
                                     limit=limit, programmer=programmer, read_only=request.get("readOnly") is True,
                                     fold_system=fold_system)
        if trimmed:
            emit("notice", text=tr("Usei apenas parte do histórico ou dos documentos para caber na memória.", 'Only part of the chat history or documents fit in memory.'))
        if pictures:
            with vision_local.visual_prompt(self,tokens,pictures,emit) as prepared:
                return _stream_answer(self,request,emit,*prepared)
        return _stream_answer(self,request,emit,*self.prefill(tokens,emit))


def _stream_answer(engine,request,emit,suffix,cache):
    from mlx_lm import stream_generate
    from mlx_lm.sample_utils import make_sampler
    agent = request.get("agent") is True
    programmer = agent and request.get("programmer") is True
    thinking = request.get("thinking") is True
    output = Output(thinking)
    sample = make_sampler(temp=0 if agent or request.get("web") or request.get("library") or request.get("preciseCanvas") else 0.55, top_p=0.9, top_k=20)
    sampler = sample
    timed_out = False
    if thinking:
        import mlx.core as mx
        end, = engine.tokenizer.encode("</think>", add_special_tokens=False)
        sampled = 0
        # MLX calcula um token de avanço. Reserva espaço para a resposta
        # mesmo quando o modelo não termina o raciocínio espontaneamente.
        def sampler(logprobs):
            nonlocal sampled, timed_out
            sampled += 1
            if output.hidden and sampled <= THINK_LIMIT + 1 and not timed_out:
                timed_out = time.monotonic() - started >= (40 if programmer else 120)
                if timed_out or sampled == THINK_LIMIT + 1:
                    return mx.array([end], dtype=mx.uint32)
            return sample(logprobs)
        emit("thinking", seconds=0)
        started = time.monotonic()
        last_tick = 0
    reasoning_tokens = 0
    # MLX termina no token de fim do Qwen. Um único fluxo mantém o mesmo
    # descodificador, o contexto e os delimitadores das ferramentas.
    stream = stream_generate(engine.model, engine.tokenizer, suffix, prompt_cache=cache,
                             sampler=sampler, max_tokens=-1)
    repetition = RepetitionGuard()
    try:
        for chunk in stream:
            text = output.feed(chunk.text)
            if thinking and not reasoning_tokens:
                elapsed = time.monotonic() - started
                if not output.hidden:
                    reasoning_tokens = chunk.generation_tokens
                    emit("thought", seconds=round(elapsed, 1))
                    if timed_out:
                        emit("directRetry")
                elif int(elapsed) > last_tick:
                    last_tick = int(elapsed)
                    emit("thinking", seconds=last_tick)
            if text:
                emit("delta", text=text)
            if output.closed:
                break
            if not output.hidden and repetition.add(chunk.token):
                if output.call is not None:
                    raise RequestError(tr("O modelo repetiu a mesma ação sem a concluir. Não foi executada.", 'The model repeated the same action without completing it. The action did not run.'))
                emit("notice", text=tr("Interrompi a resposta porque o modelo entrou num ciclo de repetição.", 'The model started repeating itself, so the response was stopped.'))
                break
    finally:
        stream.close()
    trailing = output.finish()
    if trailing:
        emit("delta", text=trailing)
    if output.call is not None:
        if not agent:
            raise RequestError(tr("Abre o modo de agente para trabalhar com ficheiros.", 'Switch to Agent mode to work with files.'))
        if not output.closed:
            raise RequestError(tr("A ação ficou incompleta. Tenta um pedido mais curto.", 'The action is incomplete. Try a shorter request.'))
        emit("tool", **parse_call(output.call, programmer))
        return
    if not output.visible:
        raise RequestError(tr("O modelo não gerou uma resposta. Experimenta reformular o pedido.", 'The model gave no response. Try rephrasing.'))
    emit("done", tps=round(chunk.generation_tps, 1), tokens=chunk.generation_tokens)


def main():
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                      HF_HUB_DISABLE_TELEMETRY="1", TOKENIZERS_PARALLELISM="false")
    if len(sys.argv) != 2 or not installed(sys.argv[1]):
        send("error", id=None, error=tr("Seleciona um dos modelos locais instalados.", 'Choose an installed local model.'))
        return 1
    try:
        engine = Engine(PATHS[sys.argv[1]])
    except Exception:
        send("error", id=None, error=tr("Não consegui carregar o modelo. Verifica a compatibilidade com o MLX e os ficheiros locais.", 'Could not load the model. Check MLX compatibility and local files.'))
        return 1
    send("ready")
    for line in sys.stdin:
        request_id = None
        try:
            request = json.loads(line)
            request_id = request["id"]
            engine.answer(request)
        except BrokenPipeError:
            return 0
        except Exception as error:
            engine.cache = None
            reason = str(error) if isinstance(error, RequestError) else (
                tr("Não consegui gerar a resposta. Tenta uma mensagem mais curta ou muda para o modelo 4B.", 'Could not generate a response. Try a shorter message or switch to the 4B model.'))
            send("error", id=request_id, error=reason)
    return 0


if __name__ == "__main__":
    sys.exit(main())
