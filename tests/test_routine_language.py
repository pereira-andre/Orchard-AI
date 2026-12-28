"""Language changes apply to new drafts and previews, never to saved user content."""
from datetime import datetime
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mesa_engine
import mesa_store
import orchard_language as language
import routine_draft
import routine_details
import routines


class LocalizedWorkflows(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(language, '_language', 'en'))

    def draft(self, text):
        return routine_draft.parse(text, 'personal', now=datetime(2026, 1, 1, 8, 0))

    def test_examples(self):
        reminder = self.draft('Remind me to review expenses tomorrow at 09:00')
        self.assertEqual((reminder['kind'], reminder['schedule'], reminder['note']),
                         ('reminder', 'once', 'Review expenses'))
        self.assertEqual(datetime.fromtimestamp(reminder['at'] / 1000), datetime(2026, 1, 2, 9, 0))
        site = self.draft('Monitor https://example.com/product daily at 10:00 and alert me if the price drops below €300')
        self.assertEqual((site['kind'], site['schedule'], site['priceBelow']), ('site', 'daily', 30000))
        file = self.draft('Monitor the file “Notes/agenda.md” every 30 minutes')
        self.assertEqual((file['kind'], file['path'], file['minutes']), ('file', 'Notes/agenda.md', 30))
        summary = self.draft('Weekly summary on Friday at 18:00')
        self.assertEqual((summary['kind'], summary['schedule']), ('digest', 'weekly'))
        self.assertEqual(datetime.fromtimestamp(summary['at'] / 1000), datetime(2026, 1, 2, 18, 0))

    def test_draft_dates_match_the_interface_locale(self):
        for text in ('Remind me to cook on 2/5/2026 at 12pm', 'Remind me to cook on 2026-02-05 at 12pm'):
            self.assertEqual(datetime.fromtimestamp(self.draft(text)['at'] / 1000), datetime(2026, 2, 5, 12))
        with patch.object(language, '_language', 'pt'):
            note = self.draft('Lembra-me de cozinhar no dia 5/2/2026 às 12:00')
            self.assertEqual(datetime.fromtimestamp(note['at'] / 1000), datetime(2026, 2, 5, 12))

    def test_recurrence_and_price(self):
        note = self.draft('Remind me every Tuesday at 7pm to cook')
        self.assertEqual(note['note'], 'Cook')
        self.assertEqual(note['schedule'], 'weekly')
        self.assertEqual(datetime.fromtimestamp(note['at'] / 1000), datetime(2026, 1, 6, 19, 0))
        site = self.draft('Monitor https://example.com/ every hour if the price drops below 299.97 EUR')
        self.assertEqual(site['priceBelow'], 29997)
        self.assertEqual(routine_details.euros(29997), '€299.97')
        self.assertIn('below', routines._outcome(site, '', '19990')[1])

    def test_ambiguous_or_invalid_drafts(self):
        for text in ('Monitor https://example.com if the price drops below €300 and €400',
                     'Monitor https://example.com if the price drops below €-300',
                     'Monitor https://example.com if the price drops below €1 200',
                     'Monitor https://example.com if the price drops below - 100 EUR',
                     'Monitor https://example.com every 3 minutes',
                     'Monitor https://example.com if the price drops below $300',
                     'Remind me tomorrow at 12:00 and at 13:15 to cook',
                     'Remind me to cook tomorrow at 13pm',
                     'Weekly summary at 20:00'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                self.draft(text)

    def test_canvas_import_and_review_do_not_translate_user_content(self):
        payload = dict(format='orchard-mesa', version=1, name='Teste',
                       graph=dict(nodes=[dict(id='x', type='text', name='Guardar', config={'text':'Projeto'}),
                                         dict(id='y', type='output')],
                                  edges=[{'from':'x', 'to':'y', 'port':'out'}]))
        graph = mesa_store._import_json(json.dumps(payload))['graph']
        self.assertEqual(graph['nodes'][1]['name'], 'Result')
        self.assertEqual(graph['nodes'][0]['name'], 'Guardar')
        self.assertEqual(graph['nodes'][0]['config']['text'], 'Projeto')
        detail = mesa_store._detail({'name':'Projeto'},graph,{'chains':{},'sites':[]},60,'Teste')
        self.assertIn('Project “Projeto”', detail)
        self.assertIn('every hour', detail)
        self.assertIn('English', mesa_engine.plan_prompt('Build a circuit', graph))
        with patch.object(language, '_language', 'pt'):
            self.assertIn('Execu', mesa_store._detail({'name':'Projeto'}, graph, {'chains':{},'sites':[]},60,'Teste'))
            self.assertEqual(mesa_store._import_json(json.dumps(payload))['graph']['nodes'][1]['name'], 'Resultado')
            self.assertEqual(routine_details.euros(29997), '299,97 €')
