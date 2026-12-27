"""Escolha MLX sem carregar o motor, pesos ou dados pessoais."""
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import model_choice as choice


class Choice(unittest.TestCase):
    def setUp(self):
        self.catalog = SimpleNamespace(PATHS={}, available=lambda: ['9-abliterated', '9', '4-heretic', '4'])
        self.stats = dict(ramMiB=16384, availableMiB=10000, sizes={'4': 2920, '9': 5700})
        self.results = {}

    def pick(self, text='Bom dia', preferred='9', **options):
        model, reason = choice.choose(self.catalog, preferred, text, stats=self.stats,
                                      performance=self.results, **options)
        self.assertTrue(reason)
        self.assertNotIn(text, reason)
        return model

    def test_explicit_originals_only(self):
        self.assertEqual(choice.candidates(self.catalog), ['4', '9'])
        self.assertEqual(self.pick(preferred='9-abliterated'), '4')
        self.assertEqual(self.pick(pictures=True, preferred='4-heretic'), '4')
        self.catalog.available = lambda: ['9-abliterated', '4-heretic']
        self.assertFalse(choice.candidates(self.catalog))
        with self.assertRaisesRegex(ValueError, 'manualmente'):
            self.pick()

    def test_capacity_for_complex_tasks(self):
        self.assertEqual(self.pick(), '4')
        for task in ('Escreve código em Python', 'Analisa o orçamento', 'Compara os anexos',
                     'Explain step by step', 'x' * 801):
            self.assertEqual(self.pick(task, preferred='4'), '9')
        for mode in ('agent', 'programmer', 'thinking'):
            self.assertEqual(self.pick(preferred='4', **{mode: True}), '9')

    def test_physical_memory_and_measured_peak(self):
        self.stats.update(ramMiB=8192, availableMiB=7800)
        self.assertEqual(self.pick(thinking=True), '4')
        self.stats.update(ramMiB=16384, availableMiB=9500)
        self.results['9'] = dict(memoryMiB=9100)
        self.assertEqual(self.pick(programmer=True), '4')
        self.results['9'] = dict(memoryMiB=6300)
        self.assertEqual(self.pick(programmer=True), '9')
        self.stats.update(ramMiB=4096, availableMiB=3096)
        with self.assertRaisesRegex(ValueError, 'RAM'):
            self.pick()

    def test_available_ram_accounts_for_already_resident_model(self):
        self.stats.update(availableMiB=4250)
        self.assertEqual(self.pick(thinking=True), '4')
        self.stats.update(loaded='4')
        self.assertEqual(self.pick(thinking=True), '9')
        self.stats.update(availableMiB=0, loaded=None)
        self.assertEqual(self.pick(thinking=True), '4')
        self.stats = {'ramMiB': None, 'availableMiB': None}
        self.assertEqual(self.pick(programmer=True), '4')

    def test_compare_latency_and_generation(self):
        self.results['9'] = dict(tps=40, firstMs=300)
        self.assertEqual(self.pick(), '4')  # Apenas o maior foi medido.
        self.results['4'] = dict(tps=20, firstMs=80)
        self.assertEqual(self.pick(preferred='4'), '9')
        self.results['9']['firstMs'] = 3400
        self.assertEqual(self.pick(), '4')
        self.assertEqual(self.pick(thinking=True), '9')
        self.results['9']['tps'] = float('inf')
        self.assertEqual(self.pick(), '4')

    def test_close_results_keep_resident_or_preferred(self):
        self.results = {'9': dict(tps=19, firstMs=200), '4': dict(tps=20, firstMs=200)}
        self.assertEqual(self.pick(preferred='9'), '9')
        self.stats['loaded'] = '4'
        self.assertEqual(self.pick(), '4')
        self.stats['loaded'] = '9'
        self.assertEqual(self.pick(preferred='4'), '9')

    def test_file_sizes_and_partial_data(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(choice, '_ram', return_value=(8 << 30, 0)):
            base = Path(temp)
            (base / 'tokenizer.json').write_bytes(b'{}')
            (base / 'model.safetensors').write_bytes(bytes(1024**2))
            (base / 'cache').mkdir()
            (base / 'cache' / 'ignore').write_bytes(bytes(1024**2))
            self.catalog.PATHS = {'4': base, '9': base / 'absent'}
            stats = choice.resources(self.catalog, base)
            self.assertEqual(stats['ramMiB'], 8192)
            self.assertEqual(stats['availableMiB'], 0)
            self.assertEqual(stats['sizes']['4'], 2)
            self.assertIsNone(stats['sizes']['9'])
            self.assertIsNone(stats['sizes']['4-heretic'])
        with patch.object(choice, '_ram', side_effect=OSError):
            stats = choice.resources(self.catalog, base)
            self.assertIsNone(stats['ramMiB'])
            self.assertIsNone(stats['availableMiB'])
            self.assertIsNone(stats['freeMiB'])


if __name__ == '__main__':
    unittest.main()
