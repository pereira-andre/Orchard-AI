"""Guardian com leituras simuladas. Não recolher dados do computador de teste."""
import queue
import tempfile
from pathlib import Path
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import guardian as g


class Sensors(unittest.TestCase):
    def test_numeric_connections_do_not_keep_addresses(self):
        mac="""Active Internet connections
tcp4 0 0 127.0.0.1.8181 *.* LISTEN
tcp6 0 0 ::1.1234 ::1.8088 ESTABLISHED
tcp4 0 0 192.0.2.1.50010 192.0.2.2.443 ESTABLISHED
tcp4 0 0 192.0.2.1.50011 192.0.2.2.443 TIME_WAIT"""
        self.assertEqual(g._network_text(mac,False),(2,{8181}))
        windows="""TCP    0.0.0.0:8181    0.0.0.0:0      LISTENING
  TCP    192.0.2.1:50010    192.0.2.2:443    ESTABLISHED
  TCP    [::1]:8181      [::]:0         OUVINDO
  UDP    0.0.0.0:123    *:*"""
        self.assertEqual(g._network_text(windows,True),(1,{8181}))
        linux="""local_address rem_address st
0: 0100007F:1FF5 00000000:0000 0A
1: 0100007F:8344 0100007F:8182 01"""
        self.assertEqual(g._linux_tcp(linux),(1,{8181}))
        self.assertRaises(ValueError,g._network_text,'tcp4 dados inválidos',False)

    def test_startup_metadata_only(self):
        root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        path=root/'Exemplo'
        path.write_text('conteúdo privado')
        with patch.object(g,'_startup_paths',return_value=[('Teste',root)]),patch.object(g.os,'name','posix'):
            first=g._startup()
            self.assertEqual(list(first.keys()),['Teste · Exemplo'])
            self.assertNotIn('conteúdo',str(first))
            path.write_text('outra versão')
            self.assertNotEqual(first,g._startup())

    def test_probe_isolated_failures(self):
        output=queue.Queue()
        with patch.object(g,'_processes',side_effect=OSError('privado')), \
             patch.object(g,'_network',return_value=(0,set())),patch.object(g,'_startup',return_value={}):
            g._probe(g.threading.Event(),output)
        read=output.get_nowait()
        self.assertIsNone(read.processes)
        self.assertNotIn('privado',str(read.summary()))
        self.assertEqual(read.summary()['connections'],0)


class Session(unittest.TestCase):
    def setUp(self):
        self.app=SimpleNamespace(window_visible=True,prefs={},db=Mock(),notice_extension=Mock())
        self.t=1234
        self.enterContext(patch.object(g.time,'monotonic',new=lambda:self.t))
        self.start=self.enterContext(patch.object(g.threading.Thread,'start'))
        self.addCleanup(g.close,self.app)

    def call(self,key,**kw):
        return g.action(self.app,dict(action='guardian'+key,**kw))

    def inject(self,n,added=None,links=2,auto=None):
        data=g.Reading({'Aplicação',*(added or [])},(links,{80,n}),auto or {},self.t)
        self.app._guardian.pending.put(data)
        g.tick(self.app)

    def arm(self):
        result=self.call('Start',confirmed=True)
        self.assertTrue(result['busy'])
        self.inject(90)

    def test_explicit_and_local_only(self):
        self.assertFalse(self.call('State')['enabled'])
        self.assertRaises(ValueError,self.call,'Start')
        self.assertRaises(ValueError,self.call,'Start',confirmed=1)
        self.app.window_visible=False
        self.assertRaises(ValueError,self.call,'Start',confirmed=True)
        g.tick(self.app)
        self.start.assert_not_called()
        self.app.window_visible=True
        self.arm()
        self.start.assert_called_once()
        self.assertRaises(ValueError,self.call,'Check')
        self.assertFalse(self.call('State')['notices'])
        self.assertFalse(self.call('Stop')['enabled'])
        self.t+=900
        g.tick(self.app)
        self.start.assert_called_once()

    def test_interval_and_revocation(self):
        self.arm()
        self.app.window_visible=False
        self.t+=g.INTERVAL
        g.tick(self.app)
        self.start.assert_called_once()
        self.app.prefs['routineBackground']=True
        g.tick(self.app)
        self.assertEqual(self.start.call_count,2)
        previous=self.app._guardian
        g.close(self.app)
        self.assertTrue(previous.cancel.is_set())
        self.assertIsNone(previous.last)
        self.assertIsNone(previous.reference)
        self.assertFalse(previous.notices)
        self.app.db=None
        self.assertRaises(ValueError,self.call,'State')

    def test_change_explanations_and_history(self):
        self.arm()
        for i in range(24):
            self.t+=g.INTERVAL
            g.tick(self.app)
            self.inject(91+i,['Nova tarefa'],links=28,auto={'Registo · Item':(1,2)})
        self.assertEqual(self.app.notice_extension.call_count,24)
        self.assertNotIn('Nova tarefa',str(self.app.notice_extension.call_args))
        state=self.call('State')
        self.assertEqual(len(state['notices']),20)
        self.assertEqual(len(state['current']),4)
        self.assertEqual(state['unread'],20)
        self.assertFalse(self.call('Read')['unread'])
        self.assertRaises(ValueError,self.call,'Reset')
        self.assertTrue(self.call('Reset',confirmed=True)['busy'])
        self.inject(99)
        self.assertFalse(self.call('State')['notices'])
        self.assertEqual(self.call('State')['current'],[])

    def test_no_repeat_when_unchanged(self):
        self.arm()
        for _ in range(3):
            self.t+=5
            self.call('Check')
            self.inject(95)
        self.app.notice_extension.assert_called_once()
