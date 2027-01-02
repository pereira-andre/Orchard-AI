"""Circuit template previews, project scoping and insertion use no live sources."""
import json
import unittest

import test_mesa_store as harness


class Gallery(unittest.TestCase):
    def setUp(self):
        self.runner = harness.Mesa()
        self.addCleanup(self.runner.doCleanups)
        self.runner.setUp()
        self.call = self.runner.call

    def template(self, graph):
        self.call('MakeTemplate', name='Daily', graph=graph)
        return self.call('Templates')['items'][0]

    def test_gallery_index_omits_payload_and_preserves_legacy_list(self):
        inner = harness.flow(('document', dict(format='pdf', name='Private input')))
        graph = harness.flow(('subcircuit', dict(name='Inside', design=json.dumps(inner))))
        row = self.template(graph)
        self.assertEqual(set(row), {'id', 'created', 'name'})
        self.assertEqual(self.call('Templates', 'outro', overview=True)['items'], [])
        summary, = self.call('Templates', overview=True)['items']
        self.assertEqual(summary, dict(row, blocks=3, types=['document','output','subcircuit','text']))

    def test_rename_checks_current_name_and_project_without_rewriting_draft(self):
        row = self.template(harness.annotated())
        key = row['id']
        source = self.call('Template', design=key)
        change = dict(design=key, previous=row['name'], name='Next')
        with self.assertRaises(ValueError):
            self.call('RenameTemplate', 'outro', **change)
        with self.assertRaises(ValueError):
            self.call('RenameTemplate', **dict(change, name='  '))
        self.assertTrue(self.call('RenameTemplate', **change)['saved'])
        with self.assertRaises(ValueError):
            self.call('RenameTemplate', **dict(change, name='Stale'))
        self.assertEqual(self.call('Template', design=key), dict(source, name='Next'))
        self.assertEqual(self.call('Templates')['items'], [dict(row,name='Next')])
        self.assertFalse(self.runner.items())

    def test_fit_checks_full_parent_and_inner_graph_without_saving(self):
        def candidate(graph):
            return harness.flow(('subcircuit', dict(name='Routes',design=json.dumps(graph))))
        parent = candidate(harness.example())
        self.assertTrue(self.call('TemplateFit',graph=parent)['fits'])
        for bad in (candidate(harness.example('site',url='https://example.org/')),
                    candidate(dict(nodes=[dict(id='text',type='text')],edges=[])),
                    candidate(candidate(candidate(parent)))):
            with self.assertRaises(ValueError):
                self.call('TemplateFit', graph=bad)
        self.assertFalse(self.runner.items())
        self.assertFalse(self.call('Templates')['items'])
