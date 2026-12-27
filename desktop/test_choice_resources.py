"""Testes de seleção para o PC sem Ollama nem acesso à rede."""
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import model_choice as choice
import pc_recommend


SMALL = 'qwen3.5:2b'
MEDIUM = 'qwen3.5:4b'
LARGE = 'qwen3.5:9b'
ALL = {'completion', 'tools', 'vision', 'thinking'}


class DesktopChoice(unittest.TestCase):
    def setUp(self):
        models = {k: {'size': pc_recommend.MODELS[k]} for k in (LARGE, MEDIUM, SMALL)}
        models.update({'qwen3.5:9b-cloud': {}, '4': {}, 'custom': {'size': True},
                       'someone/qwen3.5:4b': {}, 'qwen3.5:4b-heretic': {}})
        self.catalog = SimpleNamespace(CATALOG=models, available=lambda: list(models))
        self.stats = dict(ramMiB=16384, availableMiB=12000)
        self.capabilities = Mock(return_value=ALL)

    def pick(self, **options):
        return choice.choose(self.catalog, MEDIUM, 'Bom dia', stats=self.stats,
                             performance={}, capabilities=self.capabilities, **options)[0]

    def test_only_local_official_ids(self):
        self.assertEqual(choice.candidates(self.catalog), [SMALL, MEDIUM, LARGE])
        self.assertEqual(self.pick(), SMALL)
        self.capabilities.assert_called_once_with(SMALL)
        self.catalog.CATALOG.pop(LARGE)
        self.assertEqual(self.pick(programmer=True), MEDIUM)
        self.catalog.CATALOG[MEDIUM]['size'] = 3170 * 1024**2 + 1
        with patch.object(choice, '_ram', return_value=(8 << 30, 2 << 30)):
            info = choice.resources(self.catalog, Path.cwd())
        self.assertEqual(info['availableMiB'], 2048)
        self.assertIsNone(info['sizes']['custom'])
        self.assertEqual(info['sizes'][MEDIUM], 3171)
        self.assertNotIn(LARGE, info['sizes'])

    def test_capability_filter_and_laziness(self):
        for option, capability in [('agent', 'tools'), ('programmer', 'tools'),
                                   ('thinking', 'thinking'), ('pictures', 'vision')]:
            with self.subTest(option=option):
                self.capabilities = Mock(side_effect=[ALL - {capability}, ALL])
                self.assertEqual(self.pick(**{option: True}), MEDIUM)
                self.assertEqual(self.capabilities.call_count, 2)
        self.capabilities = Mock(return_value=ALL - {'completion'})
        with self.assertRaisesRegex(ValueError, 'compatível'):
            self.pick()

    def test_single_candidate_still_checks_requested_features(self):
        self.catalog.available = lambda: [MEDIUM]
        self.assertEqual(self.pick(), MEDIUM)
        self.capabilities.return_value = ALL - {'vision'}
        with self.assertRaisesRegex(ValueError, 'compatível'):
            self.pick(pictures=True, agent=True)

    def test_server_error_stops_immediately(self):
        self.capabilities.side_effect = ValueError('indisponível')
        with self.assertRaisesRegex(ValueError, 'indisponível'):
            self.pick()
        self.capabilities.assert_called_once()

    def test_memory_limits(self):
        self.stats = dict(ramMiB=8192, availableMiB=7900)
        self.assertEqual(self.pick(thinking=True), MEDIUM)
        self.stats.update(availableMiB=3500)
        self.assertEqual(self.pick(thinking=True), SMALL)
        self.stats['sizes'] = {SMALL: 32000, MEDIUM: 32000}
        with self.assertRaisesRegex(ValueError, 'RAM'):
            self.pick()
        self.assertEqual(self.capabilities.call_count, 2)

    def test_previous_ollama_reply_does_not_inflate_available_ram(self):
        self.stats.update(availableMiB=4200, loaded=MEDIUM, sizes={MEDIUM:3200})
        self.assertEqual(self.pick(programmer=True), MEDIUM)

    def test_linux_host_and_container_limits(self):
        gib = 1024**3
        for limit, usage, total, free in [('max', '0', 16, 10), (6, 4, 6, 2), (6, 7, 6, 0)]:
            data = ['MemAvailable: 10485760 kB\n',
                    limit if limit == 'max' else str(gib * limit), str(gib * usage), OSError()]
            with patch.object(Path, 'read_text', side_effect=data):
                self.assertEqual(choice._linux_ram(16 * gib), (total * gib, free * gib))

    def test_win32_memory_layout(self):
        def fill(pointer):
            status = pointer._obj
            self.assertEqual(status.length, 64)
            status.physical, status.available = 16 << 30, 5 << 30
            return 1
        with patch.object(choice.c, 'windll', create=True) as dll:
            dll.kernel32.GlobalMemoryStatusEx.side_effect = fill
            self.assertEqual(choice._windows_ram(), (16 << 30, 5 << 30))


if __name__ == '__main__':
    unittest.main()
