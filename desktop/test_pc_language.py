"""Language changes must leave model IDs, permissions and user content intact."""
import os
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import benchmark_local
import lmx_runtime
import model_catalog
import model_choice
import model_manager
import orchard_language as language
import orchard_ollama
import pc_recommend
import pc_setup


class ModelLanguage(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ))
        self.enterContext(patch.object(language, '_language', 'pt'))

    def test_existing_catalog_refreshes_labels_in_place(self):
        catalog = model_manager.MacCatalog(SimpleNamespace(
            PATHS={}, CATALOG=model_catalog.originals(), originals=model_catalog.originals, refresh_mlx=lambda: None))
        installed = {'sample': dict(size=1_250_000_000, label='Meu modelo')}
        lmx = dict(fingerprint='test', options=[dict(label='LFM', ram=8)],
                   items={'lmx:demo': dict(label='LFM', model='demo')})
        catalog.update(installed, lmx, 'test')
        app = SimpleNamespace(prefs=dict(model='4', localMaxxerApproval='test'))
        manager = model_manager.Manager(app, catalog)
        manager.lmx = lmx
        manager.pending = ('previous-language',)
        before = list(catalog.CATALOG)
        language.set_language('en')
        manager.language_changed()
        self.assertIsNone(manager.pending)
        self.assertEqual(list(catalog.CATALOG), before)
        self.assertIn('Quick replies', catalog.CATALOG['4']['detail'])
        self.assertEqual(catalog.CATALOG['ollama:sample']['label'], 'Meu modelo')
        self.assertEqual(catalog.CATALOG['ollama:sample']['detail'], 'Local Ollama · 1.25 GB')
        self.assertIn('8 GB of memory', catalog.CATALOG['lmx:demo']['detail'])
        catalog.update({}, lmx, 'test')
        self.assertIn('Quick replies', catalog.CATALOG['4']['detail'])
        self.assertIn('8 GB of memory', catalog.CATALOG['lmx:demo']['detail'])
        catalog.CATALOG.update(model_manager.ollama_entries(installed, 'ollama:'))
        language.set_language('pt')
        manager.language_changed()
        self.assertIn('Respostas rápidas', catalog.CATALOG['4']['detail'])
        self.assertEqual(catalog.CATALOG['ollama:sample']['detail'], 'Ollama local · 1,25 GB')
        self.assertEqual(app.prefs, dict(model='4', localMaxxerApproval='test'))

    def test_selection_and_install_review(self):
        language.set_language('en')
        hw = dict(ramBytes=16 << 30, freeBytes=32 << 30, threads=4)
        self.assertIn('Lightweight', pc_recommend.recommend(hw, [])[0]['reason'])
        self.assertEqual(pc_setup._size(1_250_000_000), '1.25 GB')
        catalog = SimpleNamespace(PATHS={}, available=lambda: ['4', '9'])
        stats = dict(ramMiB=16384, availableMiB=10000)
        for task in ('Analyse the dataset', 'Compare both options', 'Explain this algorithm'):
            key, reason = model_choice.choose(catalog, '4', task, stats=stats, performance={})
            self.assertEqual(key, '9')
            self.assertIn('coding and analysis', reason)
        with patch.object(orchard_ollama, '_index', return_value={}):
            plan = orchard_ollama.review('pull', 'gemma3:1b')
        self.assertIn('Ollama will contact the registry', plan['detail'])
        self.assertEqual(plan['name'], 'gemma3:1b')

    def test_lmx_and_benchmark_hints(self):
        language.set_language('en')
        request = dict(messages=[dict(role='user', content='As minhas notas')])
        def prompt(active, preferences):
            return lmx_runtime._adapt(active, preferences, request)['messages'][-1]['content']
        self.assertIn('Reply in English', prompt({}, {}))
        self.assertIn('Task: Reviewer', prompt(dict(mesaRole='Reviewer'), {}))
        self.assertEqual(prompt({}, dict(instructions='Em português')), 'As minhas notas')
        self.assertEqual(request['messages'][-1]['content'], 'As minhas notas')
        self.assertIn('Write the numbers', benchmark_local._prompt())
        language.set_language('pt')
        self.assertIn('Responde em português', prompt({}, {}))
        self.assertEqual(benchmark_local._prompt(), benchmark_local._PROMPT)
