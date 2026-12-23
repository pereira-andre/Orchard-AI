"""Contrato local para anexos, histórico de visão e execução opcional do Qwen."""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import engine
import media_local
import service
import vision_local
from test_generation import JPEG,PNG


def image(color=b'\x11\x55\xaa'):
    return dict(nativeText='Teste',ocr=True,image=JPEG,thumb=JPEG,rgbWidth=32,rgbHeight=64,
                rgb=base64.b64encode(color*32*64).decode())


class Picture(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.app=service.Orchard(Path(tmp.name).resolve())
        self.addCleanup(self.app.db.close)
        self.enterContext(patch.object(service.catalog,'installed',return_value=True))

    def test_roundtrip(self):
        a=self.app
        item=a.attach('Teste.png',image())
        public=media_local.public(item)
        self.assertNotIn('picture',public)
        self.assertEqual(public['thumb'],JPEG)
        a.pending[item['id']]=item
        cid=a.begin(dict(pid='personal',model='4',docs=[item['id']],text='Cor?'))['cid']
        self.assertEqual(a.active['pictures'][0]['rgb'],image()['rgb'])
        self.assertEqual(a.action(dict(action='preview',doc=item['id'])),JPEG)
        self.assertEqual(a.turns(cid)[0]['meta']['docs'],[public])
        self.assertIn('Teste',a.active['messages'][-1]['content'])
        a.db.execute('DELETE FROM chats WHERE id=?',(cid,))
        self.assertEqual(a.db.execute('SELECT COUNT(*) FROM pictures').fetchone()[0],0)

    def test_text_only(self):
        a=self.app
        item=a.attach('Captura.png',image())
        a.pending[item['id']]=item
        a.begin(dict(pid='personal',model='4-heretic',docs=[item['id']],text='Lê o texto'))
        self.assertEqual(a.active['pictures'],[])
        self.assertIn('OCR',a.active['messages'][0]['content'])
        self.assertIn('Teste',a.active['messages'][-1]['content'])
        self.assertTrue(a.active['notes'])

    def test_art_supersedes_attachment(self):
        a=self.app
        item=a.attach('Teste.png',image())
        a.pending[item['id']]=item
        cid=a.begin(dict(pid='personal',model='4',docs=[item['id']],text='Cor?'))['cid']
        self.assertEqual(len(media_local.for_turn(a.db,cid)),1)
        with patch.object(service,'emit'):
            a.finish('Azul.')
        result=a.action(dict(action='addArt',pid='personal',cid=cid,prompt='Jardim',
                             width=1,height=1,image=PNG,thumb=JPEG,style='Natural'))
        with patch.object(media_local,'generated_picture',return_value=['nova']):
            self.assertEqual(media_local.for_turn(a.db,cid),['nova'])
        a.action(dict(action='deleteArt',artId=result['turns'][-1]['id']))
        self.assertEqual(media_local.for_turn(a.db,cid),[])

    def test_explicit_visual_question(self):
        for request in ('Procura na imagem o botão', 'Pesquisa nesta captura o código', 'Busca nas fotos o sinal'):
            self.assertIsNone(service.ops.explicit(request,'',False))
        self.assertEqual(service.ops.explicit('/web imagem','',False)[0],service.ops.WEB)

    def test_reject_invalid_media(self):
        for kwargs in (dict(rgbWidth=0),dict(rgbHeight=2000),dict(rgb='abcd'),
                       dict(nativeText='a\x00b'),dict(thumb='bad')):
            self.assertRaises(ValueError,self.app.attach,'Teste.png',dict(image(),**kwargs))
        self.assertRaises(ValueError,self.app.attach,'.env',image())
        self.assertRaises(ValueError,self.app.attach,'Teste.pdf',dict(nativeText=''))
        self.assertEqual(self.app.attach('Teste.pdf',dict(nativeText='Olá',ocr=True))['content'],'Olá')

    def test_rope(self):
        p=[image(),dict(rgbWidth=96,rgbHeight=64)]
        config=dict(vision_start_token_id=1,vision_end_token_id=2,image_token_id=3)
        seq,coords,shift,spans=vision_local.layout([9,8,7],2,p,config)
        self.assertEqual(len(seq),3+vision_local.cost(p))
        self.assertEqual(len(seq),len(coords))
        self.assertEqual(spans,[(3,5),(7,13)])
        self.assertEqual(coords[7],(7,7,7))
        self.assertEqual(coords[12],(7,8,9))
        self.assertEqual(shift,3)
        self.assertEqual(coords[-1],(11,11,11))

    def test_cancel_before_start(self):
        flag=threading.Event()
        flag.set()
        with patch('art_engine.Generator.support',return_value={'available':True}),patch.object(subprocess,'Popen') as launch:
            self.assertRaises(InterruptedError,media_local.generate,dict(text='Jardim'),flag)
            launch.assert_not_called()

    @unittest.skipUnless(os.getenv('ORCHARD_VISION_MODEL') in ('4','9'),'Teste local com imagem e MLX')
    def test_model(self):
        messages=[]
        for color in (b'\0\0\xff',b'\xff\0\0',None):
            pics=[dict(rgbWidth=224,rgbHeight=224,rgb=base64.b64encode(color*224**2).decode())] if color else []
            text='Qual é a cor sólida da imagem? Responde só com uma palavra.' if color else 'Quanto é 2+3? Só o número.'
            messages.append(dict(id=str(len(messages)),messages=[dict(role='user',content=text)],pictures=pics))
        cmd=[engine.BASE/'mlx/bin/python','-I','-B',engine.__file__,os.environ['ORCHARD_VISION_MODEL']]
        output=subprocess.run(cmd,input=''.join(json.dumps(m)+'\n' for m in messages),check=True,stdout=subprocess.PIPE,text=True,timeout=240)
        events=[json.loads(line) for line in output.stdout.splitlines()]
        for n,value in enumerate(('azul','vermelh','5')):
            batch=[e for e in events if e.get('id')==str(n)]
            self.assertEqual(batch[-1]['type'],'done')
            self.assertIn(value,''.join(e.get('text','') for e in batch if e['type']=='delta').lower())
