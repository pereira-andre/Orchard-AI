"""English UI language changes the wording, never the tools granted to the model."""
from pathlib import Path
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import devchecks
import devtools_local as dev
import files
import orchard_language as language
import programmer
import recycle
import shelltool


class DeveloperLanguage(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(language, '_language', 'en'))
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()

    def test_prompts_follow_the_current_language(self):
        self.assertIn('specification-driven', dev.instructions())
        self.assertIn('read-only', dev.instructions(True))
        self.assertIn('English', dev.tools()[0]['function']['description'])
        self.assertEqual({tool['function']['name'] for tool in dev.tools(True)}, {'search_code', 'read_file'})
        names = [tool['function']['name'] for tool in dev.tools()]
        with patch.object(language, '_language', 'pt'):
            self.assertIn('português', dev.tools()[0]['function']['description'])
            self.assertIn('só de leitura', dev.instructions(True))
            self.assertEqual([tool['function']['name'] for tool in dev.tools()], names)

    def test_file_messages_follow_live_language_changes(self):
        def messages():
            return (files.CHANGED, files.TOO_LONG, recycle._CHANGED, shelltool.CHANGED)

        english = messages()
        self.assertIn('folder or file changed', english[0])
        with patch.object(language, '_language', 'pt'):
            self.assertIn('A pasta ou o ficheiro mudou', files.CHANGED)
            for original, localized in zip(english, messages()):
                self.assertNotEqual(original, localized)
        self.assertEqual(messages(), english)

    def test_english_analysis_stays_read_only(self):
        for request in ('Can you please explain this code?', 'Review this file without changing it.',
                        'How do I create a folder and add files?', 'Describe this project.',
                        'I only asked. Don’t implement anything.'):
            with self.subTest(request=request):
                self.assertTrue(dev.analysis_only(request))
        for request in ('Please add a test.', 'Fix the code without changing the existing test.',
                        'Check for a feature. If missing, implement it.'):
            with self.subTest(request=request):
                self.assertFalse(dev.analysis_only(request))

    def test_aliases_still_require_approval(self):
        proposals = []
        host = SimpleNamespace(active={}, program_event=lambda kind, **data: proposals.append((kind, data)))
        for alias in ('/test', '/testar'):
            host.active = {'query': alias}
            program = programmer.Program(host, self.root, alias)
            program.start()
            self.assertEqual(program.command, '/testar')
            kind, data = proposals.pop()
            self.assertEqual(kind, 'proposal')
            self.assertEqual(data['proposal']['kind'], 'program_start')
            self.assertIn('Tests will run', data['proposal']['summary'])
            self.assertIsNone(program.work.tmp)
        host.active = {'query': '/build'}
        with self.assertRaisesRegex(ValueError, '/build'):
            programmer.Program(host, self.root, '/build').start()

    def test_empty_test_run_still_fails_in_english(self):
        (self.root / 'test_empty.py').write_text('', encoding='utf-8')
        result = dict(output='Ran 0 tests in 0.000s', code=0, cancelled=False, timeout=False, truncated=False)
        with patch.object(shelltool, 'prepare_command'), patch.object(shelltool, 'run_command', return_value=result):
            reports = devchecks.run(self.root, False, [], threading.Event(), lambda message: None)
        self.assertEqual(len(reports), 1)
        self.assertFalse(reports[0]['ok'])
        self.assertIn('no runnable tests', reports[0]['output'])
