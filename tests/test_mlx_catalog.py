"""Modelos de conversa adicionais. Todos os ficheiros usados são temporários."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import engine
import mlx_catalog
import model_catalog as catalog


def save(path, data):
    path.write_text(json.dumps(data), encoding='utf-8')


TEMPLATE = "{% for m in messages %}{{ m['content'] }} {% endfor %}"


class Models(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.base = self.home / 'Library/Application Support/Orchard AI/Models'
        self.base.mkdir(parents=True)
        self.enterContext(patch.object(catalog, 'EXTRA', self.base))
        self.enterContext(patch.dict(catalog.CATALOG))
        self.enterContext(patch.dict(catalog.PATHS))
        for key in catalog.PATHS:
            catalog.PATHS[key] = self.home / key
        self.model = self.base / 'Llama 3.2 (4bit)'
        self.model.mkdir()
        self.key = 'mlx:' + self.model.name
        save(self.model/'config.json', dict(model_type='llama'))
        save(self.model/'tokenizer_config.json', dict(chat_template=TEMPLATE))
        save(self.model/'tokenizer.json', dict(model={}))
        header = b'{"a":{"dtype":"U8","shape":[1],"data_offsets":[0,1]}}   '
        self.payload = len(header).to_bytes(8, 'little') + header + b'\x00'
        (self.model/'model.safetensors').write_bytes(self.payload)

    def test_isolated_refresh_and_removal(self):
        catalog.CATALOG['ollama:example'] = dict(label='Outro')
        before = catalog.CATALOG.copy()
        catalog.refresh_mlx()
        self.assertEqual(catalog.available(), [self.key])
        self.assertEqual(catalog.PATHS[self.key], self.model)
        item = catalog.CATALOG[self.key]
        self.assertEqual(item['family'], 'Llama')
        self.assertTrue(item['textOnly'])
        self.assertEqual(item['size'], sum(f.stat().st_size for f in self.model.iterdir()))
        (self.model/'model.safetensors').unlink()
        self.assertFalse(catalog.installed(self.key))
        catalog.refresh_mlx()
        self.assertNotIn(self.key, catalog.PATHS)
        self.assertEqual(catalog.CATALOG, before)

    def test_engine_resolves_only_known_direct_children(self):
        self.assertNotIn(self.key, catalog.PATHS)
        self.assertTrue(catalog.installed(self.key))
        self.assertEqual(catalog.PATHS[self.key], self.model)
        for name in ('', '..', '.', str(self.model), '../Llama', 'Llama/..', 'a*', '[q]', '4-heretic'):
            self.assertFalse(catalog.installed('mlx:' + name))
        (self.base/'alias').symlink_to(self.model, target_is_directory=True)
        self.assertFalse(catalog.installed('mlx:alias'))
        for name in ('remote.py', 'weights.bin', 'data.pickle', 'extra.pt', 'model-copy.safetensors'):
            path = self.model / name
            path.write_bytes(b'none')
            self.assertFalse(catalog.installed(self.key), name)
            path.unlink()
        (self.model/'template').symlink_to(self.model/'config.json')
        self.assertFalse(catalog.installed(self.key))

    def test_supported_families_require_template(self):
        save(self.model/'tokenizer_config.json', {})
        self.assertFalse(catalog.installed(self.key))
        save(self.model/'tokenizer_config.json', dict(chat_template=[dict(name='default', template=TEMPLATE)]))
        self.assertTrue(catalog.installed(self.key))
        save(self.model/'tokenizer_config.json', {})
        (self.model/'chat_template.jinja').write_text(TEMPLATE)
        for kind in mlx_catalog.FAMILIES:
            save(self.model/'config.json', dict(model_type=kind))
            self.assertTrue(catalog.installed(self.key), kind)
        save(self.model/'config.json', dict(model_type='inexistente'))
        self.assertFalse(catalog.installed(self.key))

    def test_remote_code_and_invalid_metadata(self):
        for key in ['model_file', 'auto_map', 'trust_remote_code', 'tokenizer_file',
                    'chat_template_type', 'tool_parser_type']:
            save(self.model/'tokenizer_config.json', dict(chat_template=TEMPLATE, **{key: '../remote'}))
            self.assertFalse(catalog.installed(self.key), key)
        save(self.model/'tokenizer_config.json', dict(chat_template=TEMPLATE))
        for bad in (b'{', b'null', b'[]', b'{"model_type":[]}', b'{"model_type":"llama","auto_map":{"model":"a"}}'):
            (self.model/'config.json').write_bytes(bad)
            self.assertFalse(catalog.installed(self.key))
        save(self.model/'config.json', dict(model_type='llama'))
        (self.model/'model.safetensors').write_bytes(b'bad')
        self.assertFalse(catalog.installed(self.key))

    def test_shards(self):
        a = 'model-00001-of-00002.safetensors'
        b = 'model-00002-of-00002.safetensors'
        index = self.model/'model.safetensors.index.json'
        (self.model/'model.safetensors').rename(self.model/a)
        save(index, dict(weight_map={'a': a, 'b': b}))
        self.assertFalse(catalog.installed(self.key))
        (self.model/b).write_bytes(self.payload)
        self.assertTrue(catalog.installed(self.key))
        for value in ('../' + b, 'https://example.org/' + b, ['bad'], a):
            save(index, dict(weight_map={'a': a, 'b': value}))
            self.assertFalse(catalog.installed(self.key))

    def test_system_and_text_only(self):
        rows = [dict(role='system', content='Regras'), dict(role='user', content='Pedido')]
        self.assertEqual(engine._chat_parts(rows, True), [dict(role='user', content='Regras\n\nPedido')])
        self.assertEqual(engine._chat_parts(rows, False), rows)
        runner = engine.Engine.__new__(engine.Engine)
        runner.text_only = True
        for request in [dict(agent=True), dict(pictures=['foto'])]:
            with self.assertRaisesRegex(engine.RequestError, 'texto'):
                runner.answer(dict(id='1', messages=rows, **request))

    @unittest.skipUnless(os.environ.get('ORCHARD_TEST_MLX_TINY') == '1', 'Requer MLX local')
    def test_synthetic_llama(self):
        # Rede de uma camada, criada de raiz. A entrada desconhecida gera Olá e fim.
        env = dict(os.environ, HOME=str(self.home), HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1',
                   HF_HUB_DISABLE_TELEMETRY='1', TOKENIZERS_PARALLELISM='false')
        cfg = dict(model_type='llama', hidden_size=8, num_hidden_layers=1, intermediate_size=16,
                   num_attention_heads=1, rms_norm_eps=1e-5, vocab_size=32, tie_word_embeddings=False,
                   max_position_embeddings=2048, eos_token_id=2)
        save(self.model/'config.json', cfg)
        save(self.model/'tokenizer_config.json', dict(chat_template=TEMPLATE, eos_token='<eos>',
             unk_token='[UNK]', tokenizer_class='PreTrainedTokenizerFast'))
        build = """
import json
from pathlib import Path
import mlx.core as mx
from mlx.utils import tree_flatten
from mlx_lm.models import llama
from tokenizers import Tokenizer, models, pre_tokenizers
vocab = {'[UNK]':0, 'Olá':1, '<eos>':2, '<bos>':3, '<pad>':4}
vocab.update({str(i): i for i in range(5, 32)})
tokenizer = Tokenizer(models.WordLevel(vocab, unk_token='[UNK]'))
tokenizer.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
tokenizer.save('tokenizer.json')
model = llama.Model(llama.ModelArgs.from_dict(json.loads(Path('config.json').read_text())))
weights = {k: mx.zeros_like(p) for k, p in tree_flatten(model.parameters())}
weights['model.embed_tokens.weight'] = mx.eye(32, 8)
weights['model.norm.weight'] = mx.ones((8,))
weights['lm_head.weight'] = mx.roll(mx.eye(32, 8), 1, axis=0) * 100
mx.save_safetensors('model.safetensors', weights)
"""
        subprocess.run([sys.executable, '-I', '-B', '-c', build], env=env, cwd=self.model,
                       timeout=60, check=True)
        request = dict(id='a', thinking=True, messages=[dict(role='user', content='Teste')])
        result = subprocess.run([sys.executable, '-I', '-B', ROOT/'engine.py', self.key],
            env=env, text=True, input=json.dumps(request)+'\n', capture_output=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        events = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(events[0]['type'], 'ready', events)
        self.assertEqual(events[-1]['type'], 'done', events)
        self.assertEqual(''.join(e['text'] for e in events if e['type']=='delta').strip(), 'Olá')
        self.assertNotIn('thinking', [e['type'] for e in events])
        measurement = subprocess.run([sys.executable, '-I', '-B', ROOT/'benchmark_local.py', self.key],
            env=env, text=True, capture_output=True, timeout=60, check=True)
        metrics = json.loads(measurement.stdout)
        self.assertGreater(metrics['tps'], 0)
        self.assertIn(metrics['tokens'], (1, 2))
