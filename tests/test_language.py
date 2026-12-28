"""Language changes never rewrite existing content, tool permissions or circuit files."""
from pathlib import Path
import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import engine
import operations
import orchard_language as language
import service


class Language(unittest.TestCase):
    def setUp(self):
        old = 'en' if language.english() else 'pt'
        self.enterContext(patch.dict(os.environ))
        self.addCleanup(language.set_language, old)
        self.enterContext(patch.object(service, 'emit'))
        self.enterContext(patch.object(service.model_manager.Manager, 'startup'))
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.app = service.Orchard(root)
        self.addCleanup(self.close)

    def close(self):
        self.app.suspend_extensions()
        if self.app.scheduler:
            self.app.scheduler.close()
        if self.app.db is not None:
            self.app.db.close()

    def choose(self, code):
        return self.app.action(dict(action='setLanguage', language=code))

    def test_roundtrip_preserves_project_and_approval_data(self):
        self.app.db.execute("INSERT INTO projects VALUES ('custom','Pessoal','','Nova conversa')")
        before = list(map(tuple, self.app.db.execute('SELECT * FROM projects')))
        self.choose('en')
        self.assertEqual(self.app.project_list()[0]['name'], 'Personal')
        self.assertEqual(self.app.project_list()[1]['name'], 'Pessoal')
        self.assertEqual(self.app.project_list()[1]['notes'], 'Nova conversa')
        self.assertEqual(os.environ['ORCHARD_LANGUAGE'], 'en')
        with self.assertRaisesRegex(ValueError, 'Invalid language'):
            self.choose('fr')
        self.assertTrue(language.english())
        self.choose('pt')
        self.assertEqual(self.app.project_list()[0]['name'], 'Pessoal')
        self.assertEqual(before, list(map(tuple, self.app.db.execute('SELECT * FROM projects'))))

    def test_prompts_and_tool_labels_follow_choice(self):
        self.choose('en')
        self.assertIn('Answer in English', service.base_prompt())
        self.assertIn('English', operations.web_rules())
        self.assertIn('English', operations.terminal_rules())
        self.assertIn('Agent mode', service.agent_rules())
        self.assertIn('Search the web', service.chat_rules())
        self.assertIn('approval', service.agent_rules())
        self.assertIn('search', operations.web_prompt('pesquisar', []).lower())
        self.assertIn('Run', operations.action_labels()[operations.RUN])
        self.assertIn('List', engine.tools()[0]['function']['description'])
        self.choose('pt')
        self.assertIn('português de Portugal', service.base_prompt())
        self.assertIn('Lista', engine.tools()[0]['function']['description'])

    def test_command_aliases_only_create_proposals(self):
        for pt,en in [('/lixo','/trash'),('/copiar','/copy'),('/mover','/move'),('/pasta','/folder'),('/pesquisar','/search')]:
            suffix=' Uma pasta/Olá.txt -> Nova conversa.txt'
            self.assertEqual(operations.explicit(pt+suffix,None,True),operations.explicit(en+suffix,None,True))
        self.assertIsNone(operations.explicit('Search the web for my files',None,False))
        self.assertEqual(operations.explicit('Search the web for Portugal',None,False),
                         (operations.WEB,{'query':'Portugal'}))

    def test_circuit_name_text_and_keys_survive_language_switch(self):
        path=Path(__file__).resolve().parents[1]/'docs/examples/mesa-demo.json'
        spec=json.loads(path.read_text())
        spec['name']='Nova conversa'
        self.choose('en')
        draft=self.app.action(dict(action='mesaImport',pid='personal',text=json.dumps(spec)))
        self.assertEqual(draft['name'],spec['name'])
        self.assertEqual(draft['graph']['nodes'][0]['config']['text'],'Olá, Orchard!')
        self.assertEqual(self.app.action(dict(action='mesaList',pid='personal'))['items'],[])
        self.choose('pt')
        result=self.app.action(dict(action='mesaExport',pid='personal',**draft))
        self.assertEqual(json.loads(result['text']),spec)
