"""Orchard AI. Motor MLX local. Um pedido JSON por linha, sem servidor HTTP."""
import copy
import json
import os
from pathlib import Path
import re
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from model_catalog import BASE, PATHS, installed
INPUT_LIMIT = 8192
OUTPUT_LIMIT = 4096
THINK_LIMIT = 1024


def tool(name, description, required, **properties):
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": properties, "required": required},
    }}


PATH = {"type": "string", "description": "Caminho relativo à pasta do projeto."}
TOOLS = [
    tool("list_files", "Lista uma pasta do projeto. Usa . para a raiz.",
         ["path"], path=PATH),
    tool("read_file", "Lê um ficheiro do projeto. A primeira linha é a 1.",
         ["path"], path=PATH, start_line={"type": "integer", "minimum": 1}),
    tool("write_file", "Abre uma pré-visualização para criar ou substituir um ficheiro. Não grava. Chama diretamente para apresentar a proposta ao utilizador.",
         ["path", "content"], path=PATH,
         content={"type": "string", "description": "Texto completo, sem delimitadores de código."}),
    tool("web_search", "Propõe uma pesquisa na Internet para responder com informação atual. Envia só termos públicos e sem dados privados.",
         ["query"], query={"type":"string","description":"Termos da pesquisa."}),
    tool("run_command", "Propõe um comando zsh na pasta do projeto. Usa para terminal e testes. Para apagar, usa trash_file.",
         ["command"], command={"type":"string","description":"Comando local exato, uma só linha, sem rede e sem sudo."}),
    tool("trash_file", "Propõe mover um ficheiro da pasta do projeto para o Lixo, incluindo ficheiros ZIP.",
         ["path"], path=PATH),
    tool("manage_file", "Cria uma pasta (mkdir), copia um ficheiro (copy) ou move/muda o nome de um ficheiro (move).",
         ["operation","path"], operation={"type":"string","enum":["mkdir","copy","move"]},path=PATH,
         destination={"type":"string","description":"Caminho relativo completo do destino. Omite para mkdir."}),
]
NAMES = {t["function"]["name"] for t in TOOLS}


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
                    raise RequestError("Não foi possível interpretar o histórico de ações.")
                args = {k: plain(v) if isinstance(v, str) else v for k, v in args.items()}
                item["tool_calls"].append({"function": {"name": fn["name"], "arguments": args}})
        result.append(item)
    return result


def prompt_for(tokenizer, messages, agent, limit=INPUT_LIMIT, *, thinking=False):
    """Preserva as instruções, o pedido e os pares de ferramenta e resultado."""
    rows = prepare(messages)
    first = int(bool(rows and rows[0]["role"] == "system"))
    users = [i for i, row in enumerate(rows) if row["role"] == "user"]
    if not users:
        raise RequestError("Escreve uma mensagem para iniciar a conversa.")

    def render(parts):
        return tokenizer.apply_chat_template(
            parts, add_generation_prompt=True, enable_thinking=thinking, tokenize=True,
            tools=TOOLS if agent else None,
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
        row = max(rows, key=lambda x: len(x["content"]))
        ids = tokenizer.encode(row["content"], add_special_tokens=False)
        if len(ids) < 128:
            raise RequestError("O pedido é demasiado longo. Envia um excerto mais curto.")
        keep = max(48, len(ids) - (len(tokens) - limit) - 40)
        split = keep * 2 // 3
        row["content"] = (tokenizer.decode(ids[:split]) + "\n[… excerto omitido …]\n"
                          + tokenizer.decode(ids[split - keep:]))
        tokens = render(rows)
    return tokens, True


def parse_call(raw):
    """Aceita só uma chamada Qwen completa. Um ficheiro cortado nunca é proposto."""
    invalid = RequestError("A ação ficou incompleta. Tenta um pedido mais curto ou específico.")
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
    schema = next(t["function"]["parameters"] for t in TOOLS if t["function"]["name"] == name)
    if (args.keys() - schema["properties"].keys() or set(schema["required"]) - args.keys()
            or any(not str(args[k]).strip() for k in schema["required"])):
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


class Engine:
    def __init__(self, path):
        from mlx_lm import load
        # A edição só de texto do 9B usa o nome qwen3_5_text. O MLX local
        # suporta estes pesos na implementação Qwen3.5 integrada.
        config = json.loads((path / "config.json").read_text())
        if config["model_type"] not in ("qwen3_5", "qwen3_5_text"):
            raise RequestError("Configuração de modelo incompatível.")
        self.model, self.tokenizer = load(str(path), model_config={"model_type": "qwen3_5"},
                                          tokenizer_config={"trust_remote_code": False},
                                          trust_remote_code=False)
        self.prefix = []
        self.cache = None

    def prefill(self, tokens, emit):
        import mlx.core as mx
        from mlx_lm.models.cache import make_prompt_cache

        # A Qwen3.5 tem camadas recorrentes. Reutiliza só prefixos exatos.
        # A sequência final de geração muda no histórico do turno seguinte.
        prefix = tokens[:-12]
        if self.cache is None or prefix[:len(self.prefix)] != self.prefix:
            self.prefix = []
            self.cache = make_prompt_cache(self.model)
        begin = len(self.prefix)
        total = len(prefix) - begin
        if total > 512:
            emit("prefill", done=0, total=total)
        for start in range(begin, len(prefix), 512):
            part = mx.array([prefix[start:start + 512]])
            self.model(part, cache=self.cache)
            mx.eval([layer.state for layer in self.cache])
            mx.clear_cache()
            if total > 512:
                emit("prefill", done=min(total, start + 512 - begin), total=total)
        self.prefix = prefix
        return tokens[len(prefix):], copy.deepcopy(self.cache)

    def answer(self, request):
        from mlx_lm import stream_generate
        from mlx_lm.sample_utils import make_sampler

        def emit(kind, **fields):
            send(kind, id=request["id"], **fields)

        agent = request.get("agent") is True
        thinking = request.get("thinking") is True
        limit = min(OUTPUT_LIMIT, max(1, int(request.get("max_tokens", 1536))))
        tokens, trimmed = prompt_for(self.tokenizer, request["messages"], agent, thinking=thinking)
        if trimmed:
            emit("notice", text="Usei apenas parte do histórico ou dos documentos para caber na memória.")
        suffix, cache = self.prefill(tokens, emit)
        output = Output(thinking)
        sample = make_sampler(temp=0 if agent or request.get("web") else 0.55, top_p=0.9, top_k=20)
        sampler = sample
        budget = 0
        if thinking:
            import mlx.core as mx
            end, = self.tokenizer.encode("</think>", add_special_tokens=False)
            budget = THINK_LIMIT
            sampled = 0
            # MLX calcula um token de avanço. Reserva espaço para a resposta
            # mesmo quando o modelo não termina o raciocínio espontaneamente.
            def sampler(logprobs):
                nonlocal sampled
                sampled += 1
                if sampled == budget + 1 and output.hidden:
                    return mx.array([end], dtype=mx.uint32)
                return sample(logprobs)
            emit("thinking", seconds=0)
            started = time.monotonic()
            last_tick = 0
        reasoning_tokens = 0
        stream = stream_generate(self.model, self.tokenizer, suffix, prompt_cache=cache,
                                 sampler=sampler, max_tokens=min(OUTPUT_LIMIT, limit + budget + int(thinking)))
        try:
            for chunk in stream:
                text = output.feed(chunk.text)
                if thinking and not reasoning_tokens:
                    elapsed = time.monotonic() - started
                    if not output.hidden:
                        reasoning_tokens = chunk.generation_tokens
                        emit("thought", seconds=round(elapsed, 1))
                    elif int(elapsed) > last_tick:
                        last_tick = int(elapsed)
                        emit("thinking", seconds=last_tick)
                if text:
                    emit("delta", text=text)
                if output.closed:
                    break
                if reasoning_tokens and chunk.generation_tokens >= reasoning_tokens + limit:
                    break
        finally:
            stream.close()
        trailing = output.finish()
        if trailing:
            emit("delta", text=trailing)
        if output.call is not None:
            if not agent:
                raise RequestError("Abre o modo de agente para trabalhar com ficheiros.")
            if not output.closed:
                raise RequestError("A ação ficou incompleta. Tenta um pedido mais curto.")
            emit("tool", **parse_call(output.call))
            return
        if not output.visible:
            raise RequestError("O modelo não gerou uma resposta. Experimenta reformular o pedido.")
        if chunk.finish_reason == "length" or (reasoning_tokens and not chunk.finish_reason):
            emit("notice", text="A resposta atingiu o limite. Podes pedir para continuar.")
        emit("done", tps=round(chunk.generation_tps, 1), tokens=chunk.generation_tokens)


def main():
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                      HF_HUB_DISABLE_TELEMETRY="1", TOKENIZERS_PARALLELISM="false")
    if len(sys.argv) != 2 or not installed(sys.argv[1]):
        send("error", id=None, error="Seleciona um dos modelos locais instalados.")
        return 1
    try:
        engine = Engine(PATHS[sys.argv[1]])
    except Exception:
        send("error", id=None, error="Não consegui carregar o Qwen. Verifica a instalação local do MLX e do modelo.")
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
                "Não consegui gerar a resposta. Tenta uma mensagem mais curta ou muda para o modelo 4B.")
            send("error", id=request_id, error=reason)
    return 0


if __name__ == "__main__":
    sys.exit(main())
