"""Ensaio opt-in para runners descartáveis. Nunca se liga ao Ollama de uma pessoa."""
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


def main():
    if os.environ.get('GITHUB_ACTIONS')!='true' or os.environ.get('RUNNER_ENVIRONMENT')!='github-hosted':
        raise SystemExit('Usa um runner descartável do GitHub sem serviços locais.')
    import pc_setup
    import pc_media
    import ollama_local
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp).resolve()
        os.environ['HOME'] = os.environ['USERPROFILE'] = str(base)
        pc_media.install(base)
        setup = pc_setup.Setup(base)
        previous = set()

        def report(text, n=0, size=0):
            stage = (text, int(n*10/max(size,1)))
            if stage not in previous:
                previous.add(stage)
                print(text, f'{n}/{size}' if size else '',flush=True)
        try:
            info = setup.inspect()
            assert info['source']=='install'
            print('Disco livre',info['hardware']['freeBytes'],flush=True)
            selected = next(o['model'] for o in info['options'] if o['mode']=='fast' and o['fits'])
            assert selected in ('qwen3.5:0.8b','qwen3.5:2b','qwen3.5:4b')
            plan = setup.preview(selected,[])
            print(plan['detail'],flush=True)
            setup.apply(setup.take(plan['token']),report)
            assert selected in ollama_local.discover()
            setup.stop()
            setup.resume('private')
            assert selected in ollama_local.discover()
            assert setup.inspect()['source']=='active'
            print('PASS | Ollama privado, modelo local, fecho e novo arranque')
        finally:
            setup.close()


if __name__=='__main__':
    main()
