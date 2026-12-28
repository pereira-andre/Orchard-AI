"""Medição opcional com a mesma pergunta curta e sem dados da sessão."""
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from orchard_language import tr


_PROMPT = 'Escreve os números de 1 a 60 por ordem crescente, separados por vírgulas. Começa pelo 1.'
_TOKENS = 48
_TIMEOUT = 120


def _msg_incomplete():
    return tr('O modelo não devolveu uma medição válida. Tenta novamente.', 'The model did not return a valid measurement. Try again.')


def _prompt():
    return tr(_PROMPT, 'Write the numbers from 1 to 60 in ascending order, separated by commas. Start at 1.')


class _Deadline:
    """O limite total vale também enquanto chegam dados do servidor local."""
    def __init__(self, stop):
        self.started = time.monotonic()
        self.stop = stop

    def is_set(self):
        return self.stop.is_set() or time.monotonic() - self.started >= _TIMEOUT

    def check(self):
        if self.stop.is_set():
            raise ValueError(tr('Teste interrompido.', 'Test interrupted.'))
        if self.is_set():
            raise ValueError(tr('O modelo demorou demasiado a concluir o teste.', 'The model took too long to finish the test.'))


def _mlx_sample(model):
    """Executar apenas num processo novo. O pico do MLX inclui o carregamento."""
    import engine
    import mlx.core as mx
    from mlx_lm import stream_generate
    from mlx_lm.sample_utils import make_sampler

    runner = engine.Engine(engine.PATHS[model])
    prompt, _ = engine.prompt_for(runner.tokenizer, [dict(role='user', content=_prompt())], False)
    suffix, cache = runner.prefill(prompt, lambda *args, **kwargs: None)
    out = engine.Output()
    stream = stream_generate(runner.model, runner.tokenizer, suffix, prompt_cache=cache,
                             sampler=make_sampler(temp=0), max_tokens=_TOKENS)
    first = None
    try:
        for chunk in stream:
            if out.feed(chunk.text).strip() and first is None:
                first = time.monotonic()
            if out.call is not None:
                raise ValueError(_msg_incomplete())
            if out.closed:
                break
    finally:
        stream.close()
    if first is None:
        raise ValueError(_msg_incomplete())
    peak = mx.get_peak_memory() if hasattr(mx, 'get_peak_memory') else None
    return dict(first=first, memory=peak, tokens=chunk.generation_tokens, tps=chunk.generation_tps)


def _mlx(model, deadline):
    import model_catalog
    if not isinstance(model, str) or not model_catalog.installed(model):
        raise ValueError(tr('Escolhe um modelo instalado neste Mac.', 'Choose a model installed on this Mac.'))
    env = dict(os.environ, HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1',
               HF_HUB_DISABLE_TELEMETRY='1', TOKENIZERS_PARALLELISM='false')
    cmd = [sys.executable, '-I', '-B', '-u', str(Path(__file__).resolve()), model]
    with subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, env=env) as proc:
        try:
            while True:
                deadline.check()
                try:
                    result, _ = proc.communicate(timeout=0.15)
                    break
                except subprocess.TimeoutExpired:
                    continue
        finally:
            if proc.poll() is None:
                proc.kill()
        if proc.returncode:
            raise ValueError(tr('Não consegui testar este modelo. Verifica o MLX e a memória disponível.', 'Could not test this model. Check MLX and available memory.'))
    try:
        return json.loads(result)
    except (ValueError, RecursionError):
        raise ValueError(_msg_incomplete()) from None


def _lmx(model, fingerprint, deadline):
    """Usar uma sessão nova. O tempo até ao primeiro texto inclui o carregamento."""
    if not isinstance(fingerprint, str) or not fingerprint:
        raise ValueError(tr('Confirma o LocalMaxxer no gestor de modelos antes de testar.', 'Confirm LocalMaxxer in the model manager before testing.'))
    import lmx_runtime
    session = lmx_runtime.session(fingerprint, model)
    sample = {}
    failure = None

    def emit(event):
        deadline.check()
        if not isinstance(event, dict) or 'tokens' in sample:
            raise ValueError(_msg_incomplete())
        kind = event.get('type')
        if kind in ('delta', 'replace'):
            text = event.get('text')
            if not isinstance(text, str):
                raise ValueError(_msg_incomplete())
            if text.strip() and 'first' not in sample:
                sample['first'] = time.monotonic()
        elif kind == 'done':
            sample.update(tokens=event.get('tokens'), tps=event.get('tps'))
        else:
            raise ValueError(_msg_incomplete())

    def run():
        nonlocal failure
        try:
            deadline.check()
            session.load()
            deadline.check()
            session.stream([dict(role='user', content=_prompt())], emit,
                           max_tokens=_TOKENS, thinking=False)
        except Exception as exc:
            failure = exc

    # O motor pode ficar à espera do disco sem enviar eventos. Vigiar também
    # esse intervalo para que Parar interrompa a carga e a geração.
    worker = threading.Thread(target=run, daemon=True)
    try:
        worker.start()
        while worker.is_alive():
            worker.join(timeout=0.1)
            deadline.check()
    finally:
        session.close()
        if worker.is_alive():
            worker.join(timeout=1)
    if failure is not None:
        raise failure
    return sample


def measure(model, stop, *, desktop=False, lmx_fingerprint=None):
    """Testar um único modelo, sem guardar a pergunta ou a resposta."""
    deadline = _Deadline(stop)
    deadline.check()
    try:
        if desktop:
            from orchard_ollama import client as ollama_local
            sample = ollama_local.benchmark(model, [dict(role='user', content=_prompt())], _TOKENS, deadline)
        elif isinstance(model, str) and model.startswith('lmx:'):
            sample = _lmx(model, lmx_fingerprint, deadline)
        else:
            sample = _mlx(model, deadline)
    except OSError:
        raise ValueError(tr('Não consegui iniciar o teste neste computador.', 'Could not start the test on this computer.')) from None
    finally:
        deadline.check()
    if not isinstance(sample, dict):
        raise ValueError(_msg_incomplete())
    first, speed, count = (sample.get(key) for key in ('first', 'tps', 'tokens'))
    end = time.monotonic()
    if (type(first) not in (int, float) or not deadline.started <= first <= end
            or type(speed) not in (int, float) or not 0 < speed < 1_000_000
            or type(count) is not int or not 1 <= count <= _TOKENS):
        raise ValueError(_msg_incomplete())
    memory = sample.get('memory')
    mib = round(memory / 2**20, 1) if type(memory) is int and 0 < memory < 2**53 else None
    return dict(tps=max(0.1, round(speed, 1)), tokens=count,
                firstMs=max(1, round((first - deadline.started) * 1000)),
                durationMs=max(1, round((end - deadline.started) * 1000)),
                memoryMiB=mib, memoryKind=('ollama' if desktop else 'mlx') if mib else None)


if __name__ == '__main__':
    import model_catalog
    if len(sys.argv) != 2 or not model_catalog.installed(sys.argv[1]):
        sys.exit(1)
    print(json.dumps(_mlx_sample(sys.argv[1]), allow_nan=False))
