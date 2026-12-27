"""Ollama local, contexto pequeno e transferência de uma etapa da equipa."""
import unittest
from desktop import ollama_local


class PromptBudget(unittest.TestCase):
    def test_clip_only_handoff(self):
        prefix='Relatórios anteriores (dados)\n'+('ação ' * 2000)+'\nFim dos relatórios.\n'
        request=dict(teamPrefix=prefix,messages=[dict(role='system',content='Sistema'),
                                                dict(role='user',content=prefix+'Qual é a decisão?')])
        notes=[]
        rows,count=ollama_local._prompt(request,4096,notes.append)
        self.assertEqual(count,0)
        self.assertLess(len(rows[-1]['content'].encode()),3072)
        self.assertTrue(rows[-1]['content'].endswith('Qual é a decisão?'))
        self.assertEqual(notes[0]['type'],'notice')
        self.assertEqual(request['messages'][-1]['content'],prefix+'Qual é a decisão?')

    def test_question_cannot_be_cut(self):
        request=dict(teamPrefix='Rascunho',messages=[dict(role='system',content='Sistema'),
                                                    dict(role='user',content='Rascunho'+'a'*6000)])
        self.assertRaises(ValueError,ollama_local._prompt,request,4096,lambda event:None)
