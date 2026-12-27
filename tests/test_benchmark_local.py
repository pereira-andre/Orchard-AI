"""Medições MLX sem pesos reais, GPU ou ficheiros do utilizador."""
import json
from pathlib import Path
import subprocess
import sys
import threading
import time
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import benchmark_local as bench
import engine
import model_catalog


class Benchmark(unittest.TestCase):
    def setUp(self):
        self.stop = threading.Event()
        self.process = self.enterContext(patch.object(bench.subprocess, 'Popen'))
        self.child = self.process.return_value.__enter__.return_value
        self.child.returncode = 0
        self.child.poll.return_value = 0
        self.installed = self.enterContext(patch.object(model_catalog, 'installed', return_value=True))

    def test_isolated_process_and_metrics(self):
        def result(**kwargs):
            return json.dumps(dict(first=time.monotonic(), memory=3 * 2**30, tokens=48, tps=21.742)), None
        self.child.communicate.side_effect = result
        result = bench.measure('4', self.stop)
        self.assertEqual(result['memoryKind'], 'mlx')
        self.assertEqual(result['memoryMiB'], 3072)
        self.assertEqual(result['tokens'], 48)
        self.assertEqual(result['tps'], 21.7)
        self.assertGreaterEqual(result['durationMs'], result['firstMs'])
        self.assertGreater(result['firstMs'], 0)
        cmd = self.process.call_args.args[0]
        self.assertEqual(cmd, [sys.executable, '-I', '-B', '-u', str(Path(bench.__file__).resolve()), '4'])
        flags = self.process.call_args.kwargs
        self.assertEqual(flags['stdin'], subprocess.DEVNULL)
        self.assertEqual(flags['env']['HF_HUB_OFFLINE'], '1')
        self.assertEqual(flags['env']['TRANSFORMERS_OFFLINE'], '1')
        self.child.kill.assert_not_called()

    def test_cancel_before_load_or_missing_model(self):
        self.stop.set()
        self.assertRaisesRegex(ValueError, 'interrompido', bench.measure, '4', self.stop)
        self.stop.clear()
        self.installed.return_value = False
        self.assertRaises(ValueError, bench.measure, 'ausente', self.stop)
        self.process.assert_not_called()

    def test_cancel_during_load(self):
        def block(timeout):
            self.stop.set()
            raise subprocess.TimeoutExpired('modelo', timeout)
        self.child.communicate.side_effect = block
        self.child.poll.return_value = None
        self.assertRaisesRegex(ValueError, 'interrompido', bench.measure, '4', self.stop)
        self.child.kill.assert_called_once()
        self.process.return_value.__exit__.assert_called_once()

    def test_timeout_during_load(self):
        self.child.poll.return_value = None
        self.child.communicate.side_effect = subprocess.TimeoutExpired('modelo', 0.15)
        with patch.object(bench.time, 'monotonic', side_effect=[0, 0, 0, 121, 121]):
            self.assertRaisesRegex(ValueError, 'demasiado', bench.measure, '4', self.stop)
        self.child.kill.assert_called_once()
        self.assertFalse(self.stop.is_set())

    def test_bad_output(self):
        for malformed in (b'{', b'[]', b'{}', b'{"first":0, "tokens":4, "tps":NaN}'):
            self.child.communicate.return_value = malformed, None
            self.assertRaises(ValueError, bench.measure, '4', self.stop)
        self.child.returncode = 1
        self.assertRaisesRegex(ValueError, 'MLX', bench.measure, '4', self.stop)

    def test_mlx_same_prompt_and_bound(self):
        mlx, lm, sampler = Mock(), Mock(), Mock()
        mlx.core.get_peak_memory.return_value = 2**32
        lm.stream_generate.return_value = (Mock(text=text, generation_tokens=i, generation_tps=15.3)
                                           for i, text in enumerate(['<think>oculto</think>', '1', ', 2'], 1))
        with patch.dict(sys.modules, {'mlx': mlx, 'mlx.core': mlx.core, 'mlx_lm': lm,
                                      'mlx_lm.sample_utils': sampler}), patch.object(engine, 'Engine') as runner:
            model = runner.return_value
            model.tokenizer.apply_chat_template.return_value = [1, 2]
            model.prefill.return_value = [2], None
            data = bench._mlx_sample('4')
            self.assertEqual(model.tokenizer.apply_chat_template.call_args.args[0],
                             [dict(role='user', content=bench._PROMPT)])
            self.assertFalse(model.tokenizer.apply_chat_template.call_args.kwargs['enable_thinking'])
            self.assertIsNone(model.tokenizer.apply_chat_template.call_args.kwargs['tools'])
        sampler.make_sampler.assert_called_once_with(temp=0)
        self.assertEqual(lm.stream_generate.call_args.kwargs['max_tokens'], 48)
        self.assertEqual(data['memory'], 2**32)
        self.assertEqual(data['tokens'], 3)
        self.assertEqual(data['tps'], 15.3)
        self.assertNotIn('oculto', str(data))


if __name__ == '__main__':
    unittest.main()
