"""Circuitos no serviço real com cofre temporário, modelo e leituras simulados."""
import json
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import mesa_run
import mesa_store
import service


def node(key, kind, **config):
    return dict(id=key, type=kind, config=config)


def edge(source, dest, port='out'):
    return {'from':source, 'to':dest, 'port':port}


def chain(*nodes):
    return dict(nodes=list(nodes), edges=[edge(a['id'], b['id']) for a,b in zip(nodes, nodes[1:])])


TEXT = node('input', 'text', text='  Bom dia!  ')
PROJECT = node('project', 'project')
SITE = node('site', 'site', url='https://example.org/novidades')
FILE = node('file', 'file', path='notas.txt')
AGENT = node('agent', 'agent', role='Resume num parágrafo.', model='local-b')
OUT = node('out', 'output')


class MesaRun(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        catalog = SimpleNamespace(installed=lambda name: name in ('local-a','local-b'))
        self.enterContext(patch.object(service, 'catalog', catalog))
        self.emit = self.enterContext(patch.object(service, 'emit'))
        self.fetch = self.enterContext(patch.object(mesa_run.monitor, 'fetch'))
        self.read = self.enterContext(patch.object(mesa_store, 'read_file'))
        self.app = service.Orchard(base / 'cofre')
        self.addCleanup(self.close)
        self.app.request_engine = Mock()
        self.app.start_model = Mock(side_effect=AssertionError('Tentativa de carregar um modelo real'))
        self.app.prefs.update(model='local-a', instructions='Instruções pessoais', thinking=True)
        self.pid = 'teste'
        self.folder = str(base)
        (base / 'notas.txt').write_text('Documento de ensaio', encoding='utf-8')
        with self.app.db:
            self.app.db.execute('INSERT INTO projects VALUES(?,?,?,?)',
                                (self.pid, 'Horta', self.folder, 'Couve e maçã'))
            self.app.db.execute("UPDATE projects SET notes='Notas privadas' WHERE id='personal'")

    def close(self):
        if self.app.scheduler:
            self.app.scheduler.close()
        if self.app.db is not None:
            self.app.db.close()

    def call(self, action, **data):
        request = dict(id='pedido-' + str(self.emit.call_count), action=action, pid=self.pid)
        request.update(data)
        self.app.handle(request)
        reply = self.emit.call_args.kwargs
        self.assertEqual(reply['id'], request['id'])
        if 'error' in reply:
            raise ValueError(reply['error'])
        return reply['result']

    def events(self, kind='mesa'):
        return [c.kwargs for c in self.emit.call_args_list if c.kwargs.get('event') == kind]

    def step(self):
        op, job, value, error = self.app.inbox.get(timeout=3)
        self.assertEqual(op, 'mesaStep')
        job.advance(value, error)

    def complete(self):
        for _ in range(70):
            if self.app.mesa_job is None:
                return self.events()[-1]
            self.step()
        self.fail('Execução não terminou')

    def model(self):
        a = self.app.active
        self.assertEqual(self.app.inbox.get(timeout=3), ('load', a['cid'], a['model']))
        self.app.proc = threading.Event()
        self.app.submit()
        return self.app.request_engine.call_args.args[0]

    def reply(self, rid, text):
        self.app.engine(self.app.proc, dict(type='delta', id=rid, text=text))
        self.app.engine(self.app.proc, dict(type='done', id=rid))

    def start_agent(self, source=TEXT, target=''):
        job = self.call('mesaRun', graph=chain(source, AGENT, OUT), target=target)['job']
        self.step()  # Ler a entrada.
        self.step()  # Enviá-la ao agente.
        return job, self.model()

    def test_inbox_project_branch_and_skipped_agent(self):
        graph = chain(PROJECT, node('upper', 'fn', op='upper'),
                      node('test', 'condition', contains='maçã'))
        graph['nodes'] += [AGENT, OUT, node('other', 'output')]
        graph['edges'] += [edge('test', 'agent', 'no'), edge('test', 'out', 'yes'),
                           edge('agent', 'other')]
        # A fila real processa os passos locais até esvaziar. Não há leitor de stdin.
        inbox = self.app.inbox
        inbox.put(('request', dict(action='mesaRun', pid=self.pid, graph=graph, id='run')))
        take = inbox.get
        with patch.object(inbox, 'get', side_effect=lambda timeout: take(False) if not inbox.empty() else ('quit',)):
            self.app.process_inbox()
        events = self.events()
        self.assertEqual(events[-1]['state'], 'done')
        self.assertEqual(events[-1]['text'], 'HORTA\nCOUVE E MAÇÃ')
        self.assertEqual([e['node'] for e in events if e.get('status')=='skipped'], ['agent','other'])
        self.app.start_model.assert_not_called()

    def test_partial_run_does_not_consult_other_sources(self):
        graph = chain(PROJECT, node('count', 'fn', op='count'), OUT)
        graph['nodes'] += [SITE, node('other', 'output')]
        graph['edges'].append(edge('site','other'))
        self.call('mesaRun', graph=graph, target='count')
        done = self.complete()
        self.assertEqual((done['state'], done['text']), ('done','4'))
        self.assertEqual({e['node'] for e in self.events()}, {'project','count'})
        self.fetch.assert_not_called()

    def test_private_agent_selected_model_and_old_messages(self):
        initial = self.app.db.total_changes
        job, request = self.start_agent(PROJECT)
        self.assertEqual(self.app.active['model'], 'local-b')
        self.assertTrue(self.app.active['private'])
        self.assertFalse(any(request[k] for k in ('agent','web','programmer','thinking')))
        system, user = request['messages']
        self.assertIn('Resume num parágrafo.', system['content'])
        self.assertEqual(user, dict(role='user', content='Horta\nCouve e maçã'))
        for secret in ('Notas privadas', 'Instruções pessoais', self.folder):
            self.assertNotIn(secret, repr(request))
        self.reply('antigo', 'Ignorar')
        self.assertEqual(self.app.active['text'], '')
        self.reply(request['id'], 'Resumo')
        done = self.complete()
        self.assertEqual((done['job'],done['state'],done['text']), (job,'done','Resumo'))
        self.assertIsNone(self.app.active)
        self.assertIsNone(self.app.proc)
        self.assertFalse(self.events('delta') or self.events('end'))
        self.assertEqual(self.app.db.total_changes, initial)

    def test_agent_cannot_invoke_tools(self):
        _, request = self.start_agent()
        with patch.object(self.app, 'tool') as tool:
            self.app.engine(self.app.proc, dict(type='tool', id=request['id'], name='read_file'))
            tool.assert_not_called()
        done = self.complete()
        self.assertEqual((done['state'],done['node'],done['text']), ('error','agent',''))
        self.assertIn('texto', done['error'])

    def test_invalid_agent_output_is_never_published(self):
        _, request = self.start_agent(target='agent')
        self.reply(request['id'], 'Resultado inválido\u202e')
        done = self.complete()
        self.assertEqual((done['state'],done['text']), ('error',''))
        self.assertFalse(any(e.get('status')=='done' and e['node']=='agent' for e in self.events()))
        self.assertNotIn('Resultado inválido', repr(self.events()))

    def test_stop_matches_project_and_job_and_ignores_late_results(self):
        job, request = self.start_agent()
        rid = request['id']
        old, proc = self.app.mesa_job, self.app.proc
        self.app.engine(proc, dict(type='delta', id=rid, text='Parcial'))
        self.call('mesaStop', job=job, pid='personal')
        self.call('mesaStop', job='antigo')
        self.assertFalse(old.cancelled.is_set())
        self.call('mesaStop', job=job)
        self.assertTrue(old.cancelled.is_set() and proc.is_set())
        self.assertIsNone(self.app.active)
        self.assertEqual(self.events()[-1]['state'], 'stopped')
        other = self.call('mesaRun', graph=chain(TEXT, OUT))['job']
        count = len(self.events())
        self.app.engine(proc, dict(type='done', id=rid))
        old.advance('Resposta antiga', '')
        old.advance(None, 'Erro antigo')
        self.assertEqual(len(self.events()), count)
        done = self.complete()
        self.assertEqual((done['job'],done['text']), (other,TEXT['config']['text']))
        self.assertEqual([e['state'] for e in self.events() if e['job']==job and e['state']!='node'],
                         ['stopped'])

    def test_generic_stop_cannot_forward_partial_text(self):
        _, request = self.start_agent()
        self.app.engine(self.app.proc, dict(type='delta', id=request['id'], text='Parcial'))
        self.call('stop', cid=self.app.active['cid'])
        done = self.complete()
        self.assertEqual((done['state'],done.get('text','')), ('stopped',''))
        self.assertFalse(any(e.get('node')=='out' for e in self.events()))

    def test_busy_before_model_and_hidden_window(self):
        job = self.call('mesaRun', graph=chain(TEXT, OUT))['job']
        for op in ('project','deleteProject','smartPrivate','send','prefs',
                   'vaultEnable','vaultChange','vaultDisable'):
            with self.subTest(op=op), self.assertRaisesRegex(ValueError, 'circuito|Mesa'):
                self.call(op)
        with self.assertRaises(ValueError):
            self.call('mesaRun', graph=chain(TEXT, OUT))
        self.call('routineWindow', visible=False)
        with self.assertRaises(ValueError):
            self.call('mesaList')
        self.call('mesaStop', job=job)
        self.assertIsNone(self.app.mesa_job)
        self.assertEqual(self.app.get('projects', self.pid)['name'], 'Horta')

    def test_scoped_file_read_and_truncation(self):
        graph = chain(FILE, OUT)
        self.read.return_value = 'a' * 13000
        with self.assertRaises(ValueError):
            self.call('mesaRun', graph=graph)
        preview = self.call('mesaReview', graph=graph)
        self.read.assert_not_called()
        self.call('mesaRun', graph=graph, token=preview['token'])
        self.assertIsNone(self.app.mesa_access)
        done = self.complete()
        self.assertEqual(done['state'], 'done')
        self.assertLessEqual(len(done['text']), 12000)
        self.assertIn('Excerto', done['text'])
        self.read.assert_called_once()
        scope, path = self.read.call_args.args
        self.assertEqual((scope['root'], path), (self.folder, 'notas.txt'))
        self.assertEqual(list(scope['chains']), [path])

    def test_late_site_read_after_lock_is_discarded(self):
        started, resume = threading.Event(), threading.Event()
        self.addCleanup(resume.set)
        def delayed(url, cancel):
            started.set()
            resume.wait(4)
            return 'Resultado depois do bloqueio'
        self.fetch.side_effect = delayed
        graph = chain(SITE, AGENT, OUT)
        token = self.call('mesaReview', graph=graph)['token']
        self.call('mesaRun', graph=graph, token=token)
        job = self.app.mesa_job
        self.step()
        self.assertTrue(started.wait(3))
        self.fetch.assert_called_once_with(SITE['config']['url'], job.cancelled)
        with patch.object(service.vault, 'is_encrypted', return_value=True):
            self.call('vaultLock')
        self.assertTrue(job.cancelled.is_set())
        self.assertIsNone(self.app.db)
        self.assertIsNone(self.app.mesa_pending)
        self.assertEqual(self.events()[-1]['state'], 'stopped')
        count = len(self.events())
        resume.set()
        self.step()
        self.assertEqual(len(self.events()), count)
        self.app.request_engine.assert_not_called()
        self.assertTrue(self.app.inbox.empty())
        with self.assertRaises(ValueError):
            self.call('mesaRun', graph=chain(TEXT, OUT))

    def test_lock_stops_active_model_and_discards_pending_steps(self):
        _, request = self.start_agent()
        rid = request['id']
        proc = self.app.proc
        self.app.engine(proc, dict(type='delta', id=rid, text='Dados transitórios'))
        with patch.object(service.vault, 'is_encrypted', return_value=True):
            self.call('vaultLock')
        self.assertTrue(proc.is_set())
        self.assertIsNone(self.app.active)
        self.assertIsNone(self.app.db)
        self.assertIsNone(self.app.mesa_job)
        self.app.engine(proc, dict(type='done', id=rid))
        while not self.app.inbox.empty():
            self.step()
        self.assertEqual(self.events()[-1]['state'], 'stopped')
        self.assertNotIn('Dados transitórios', repr(self.events()))

    def test_reload_revokes_pending_access_and_stops_previous_run(self):
        graph = chain(SITE, OUT)
        token = self.call('mesaReview', graph=graph)['token']
        with patch.object(self.app, 'snapshot', return_value={}):
            self.call('init', newWindow=True)
            with self.assertRaises(ValueError):
                self.call('mesaRun', graph=graph, token=token)
            self.call('mesaRun', graph=chain(TEXT, OUT))
            self.call('init', newWindow=True)
        self.assertIsNone(self.app.mesa_job)
        self.assertEqual(self.events()[-1]['state'], 'stopped')
        self.fetch.assert_not_called()

    def test_unexpected_source_error_is_sanitised(self):
        self.fetch.side_effect = OSError('detalhe privado')
        graph = chain(SITE, OUT)
        token = self.call('mesaReview', graph=graph)['token']
        self.call('mesaRun', graph=graph, token=token)
        done = self.complete()
        self.assertEqual((done['state'],done['node']), ('error','site'))
        self.assertNotIn('detalhe privado', repr(self.events()))

    def test_plan_is_proposal_only(self):
        graph = chain(node('input','text',text='Conteúdo privado'), OUT)
        initial = self.app.db.total_changes
        self.call('mesaPlan', graph=graph, description='Acompanha um site')
        self.step()
        req = self.model()
        self.assertEqual(self.app.active['model'], 'local-a')
        self.assertNotIn('Conteúdo privado', repr(req))
        self.reply(req['id'], json.dumps(dict(name='Leitura', **chain(SITE, OUT))))
        done = self.complete()
        self.assertEqual(done['state'], 'done')
        self.assertEqual(done['plan']['name'], 'Leitura')
        self.fetch.assert_not_called()
        self.assertEqual(self.app.db.total_changes, initial)

    def test_plan_retries_malformed_json_once_but_never_a_forbidden_design(self):
        private = chain(node('input','text',text='Conteúdo fora do pedido'), OUT)
        valid = json.dumps(chain(SITE, OUT))
        invalid = json.dumps(dict(**chain(SITE, OUT), minutes=60))
        for responses in (('Resposta livre',valid), ('Resposta livre','{'), (invalid,)):
            self.call('mesaPlan', graph=private, description='Ler notícias')
            prompts = []
            for answer in responses:
                self.step()
                req = self.model()
                self.assertNotIn('Conteúdo fora do pedido', repr(req))
                self.assertNotIn('Resposta livre', repr(req))
                prompts.append(req['messages'])
                self.reply(req['id'], answer)
            end = self.complete()
            self.assertEqual(end['state'], 'done' if responses[-1] == valid else 'error')
            if len(prompts) == 2:
                self.assertEqual(prompts[0][1], prompts[1][1])
                self.assertNotEqual(prompts[0][0], prompts[1][0])
        self.fetch.assert_not_called()

    def test_automatic_run_is_private_until_saved(self):
        item = self.call('mesaSave', graph=chain(PROJECT,OUT), name='Relatório')['item']
        options = dict(circuit=item['id'], revision=item['revision'], minutes=60)
        token = self.call('mesaSchedule', **options)['token']
        self.call('mesaSchedule', **options, token=token)
        with self.app.db:
            self.app.db.execute('UPDATE orchard_circuits SET due=0')
        mesa_run.tick(self.app, service.catalog)
        job_id = self.app.mesa_job.id
        self.assertEqual(self.call('mesaStatus')['job'], job_id)
        self.assertFalse(self.call('mesaStatus', pid='personal')['job'])
        self.complete()
        self.assertEqual(self.events(), [dict(event='mesa',state='starting',pid=self.pid,job=job_id),
                                         dict(event='mesa',state='scheduled',pid=self.pid)])
        stored = self.call('mesaList')['items'][0]
        self.assertEqual(stored['last'], 'Horta\nCouve e maçã')
        self.assertIsNone(self.app.mesa_running)
        self.assertIsNone(self.app.mesa_job)

    def test_schedule_write_error_unblocks_ui_and_does_not_leak_data(self):
        fail = Mock(side_effect=ValueError('Exceção confidencial'))
        job = mesa_run.Run(self.app, self.pid, service.catalog, graph=chain(PROJECT,OUT), done=fail)
        job.begin()
        self.complete()
        fail.assert_called_once()
        self.assertIsNone(self.app.mesa_job)
        self.assertEqual(self.events()[-1]['state'], 'scheduled')
        self.assertIn('guardar', self.events()[-1]['error'])
        self.assertNotIn('confidencial', repr(self.events()))
        self.assertNotIn('Couve', repr(self.events()))

    def test_preflight_missing_model_blocks_site_run_and_schedule(self):
        missing = node('missing', 'agent', role='Resumir', model='not-local')
        graph = chain(SITE, missing, OUT)
        with self.assertRaisesRegex(ValueError, 'modelo instalado'):
            self.call('mesaReview', graph=graph)
        with self.assertRaisesRegex(ValueError, 'modelo instalado'):
            self.call('mesaRun', graph=graph)
        saved = self.call('mesaSave', graph=graph, name='Teste')['item']
        with self.assertRaisesRegex(ValueError, 'modelo instalado'):
            self.call('mesaSchedule', circuit=saved['id'], revision=saved['revision'], minutes=60)
        self.assertEqual(self.call('mesaList')['items'][0]['minutes'], 0)
        self.fetch.assert_not_called()
        self.app.start_model.assert_not_called()

    def test_preflight_after_model_removal_blocks_earlier_site(self):
        graph = chain(SITE, AGENT, OUT)
        item = self.call('mesaSave', graph=graph, name='Teste')['item']
        data = dict(circuit=item['id'], revision=item['revision'], minutes=60)
        p = self.call('mesaSchedule', **data)
        self.call('mesaSchedule', token=p['token'], **data)
        with self.app.db:
            self.app.db.execute('UPDATE orchard_circuits SET due=0')
        with patch.object(service.catalog, 'installed', return_value=False):
            mesa_run.tick(self.app, service.catalog)
        self.assertEqual(self.call('mesaList')['items'][0]['minutes'], 0)
        self.assertIsNone(getattr(self.app, 'mesa_job', None))
        self.fetch.assert_not_called()

    def test_preflight_missing_file_rechecked_at_confirmation(self):
        graph = chain(FILE, OUT)
        token = self.call('mesaReview', graph=graph)['token']
        (Path(self.folder) / 'notas.txt').unlink()
        with self.assertRaisesRegex(ValueError, 'ficheiro'):
            self.call('mesaRun', graph=graph, token=token)
        saved = self.call('mesaSave', graph=graph, name='Ficheiro')['item']
        with self.assertRaisesRegex(ValueError, 'ficheiro'):
            self.call('mesaSchedule', circuit=saved['id'], revision=saved['revision'], minutes=60)
        self.read.assert_not_called()

    def test_manual_stop_is_not_a_scheduled_failure(self):
        item = self.call('mesaSave', graph=chain(TEXT,OUT), name='Rotina')['item']
        data = dict(circuit=item['id'], revision=item['revision'], minutes=60)
        p = self.call('mesaSchedule', **data)
        self.call('mesaSchedule', token=p['token'], **data)
        for _ in range(3):
            with self.app.db:
                self.app.db.execute('UPDATE orchard_circuits SET due=0')
            self.app.mesa_next=0
            mesa_run.tick(self.app, service.catalog)
            self.call('mesaStop', job=self.app.mesa_job.id)
            self.step()  # A queued step cannot overwrite a cancellation.
        stored = self.call('mesaList')['items'][0]
        self.assertEqual((stored['minutes'], stored['failures'], stored['last']), (60, 0, ''))

    def test_weekday_is_constrained_to_input_before_merge(self):
        graph = chain(node('msg', 'text', text='A reunião foi adiada para domingo.'),
                      node('agent', 'agent', role='Indica apenas o dia da semana previsto.'), OUT)
        self.call('mesaRun', graph=graph)
        self.step()
        self.step()
        self.reply(self.model()['id'], 'quarta-feira')
        done = self.complete()
        self.assertEqual((done['state'], done['text']), ('done','domingo'))
        self.assertTrue(any(e.get('check') for e in self.events()))
        self.assertNotIn('quarta-feira', repr(self.events()))

    def test_missing_literal_and_ambiguous_weekday_block_downstream_step(self):
        for role, answer in [('Give only the day of the week.', 'Friday'),
                             ('Reply with the name only.', 'Julia')]:
            graph = chain(node('msg', 'text', text='Ana will be in Porto from Monday to Thursday.'),
                          node('agent', 'agent', role=role), OUT)
            job = self.call('mesaRun', graph=graph)['job']
            self.step()
            self.step()
            self.reply(self.model()['id'], answer)
            done = self.complete()
            self.assertEqual((done['state'], done['node']), ('error','agent'))
            self.assertFalse(any(e.get('node')=='out' and e['job']==job for e in self.events()))

    def test_name_format_retry_reuses_only_original_input_and_model(self):
        self.read.return_value = 'A Rita envia o novo orçamento na sexta-feira.'
        role = 'Identifica a pessoa responsável pelo orçamento. Responde só com o nome.'
        graph = chain(FILE, node('human','approval',question='Prosseguir?'),
                      node('agent','agent',role=role,model='local-b'), OUT)
        initial = self.app.db.total_changes
        token = self.call('mesaReview', graph=graph)['token']
        job = self.call('mesaRun', graph=graph, token=token)['job']
        self.step()
        self.step()
        self.call('mesaAdvance', job=job, token=self.events()[-1]['token'])
        self.step()
        self.step()
        first = self.model()
        self.reply(first['id'], 'A pessoa responsável é Rita.')
        self.step()
        second = self.model()
        self.assertNotEqual(first['id'], second['id'])
        self.assertEqual(self.app.active['model'], 'local-b')
        self.assertEqual(second['messages'][1], first['messages'][1])
        self.assertEqual(len(second['messages']), 2)
        self.assertIn('Copia apenas', second['messages'][0]['content'])
        self.assertIn('Copia apenas', self.app.active['mesaRole'])
        self.assertFalse(any(second[k] for k in ('web','agent','programmer','thinking')))
        for secret in ('A pessoa responsável é Rita.', 'Instruções pessoais', 'Notas privadas', token, self.folder):
            self.assertNotIn(secret, repr(second))
        self.reply(second['id'], 'RITA')
        end = self.complete()
        self.assertEqual((end['state'],end['text']), ('done','Rita'))
        self.assertEqual(len([e for e in self.events() if e['state']=='waiting']), 1)
        self.assertTrue(any('segunda tentativa' in e.get('check','') for e in self.events()))
        self.assertNotIn('A pessoa responsável é Rita.', repr(self.events()))
        self.assertEqual(self.app.db.total_changes, initial)
        self.read.assert_called_once()

    def test_format_retry_must_return_same_literal_once_or_stop(self):
        graph = chain(node('msg','text',text='Rita and Ana will send the quote.'),
                      node('agent','agent',role='Reply with the name only.'), OUT)
        for second in ('Name: Rita', 'Julia', 'Ana'):
            job = self.call('mesaRun', graph=graph)['job']
            self.step()
            self.step()
            self.reply(self.model()['id'], '{"name":"Rita"}')
            self.step()
            self.reply(self.model()['id'], second)
            end = self.complete()
            self.assertEqual((end['state'],end['node'],end['text']), ('error','agent',''))
            self.assertFalse(any(e.get('node')=='out' and e['job']==job for e in self.events()))
            self.assertNotIn('agent', self.app.mesa_retry['values'])
        self.assertEqual(self.app.request_engine.call_count, 6)

    def test_stop_during_format_retry_discards_late_answer(self):
        graph = chain(node('msg','text',text='Rita will send it.'),
                      node('agent','agent',role='Reply with the name only.'), OUT)
        job = self.call('mesaRun', graph=graph)['job']
        self.step()
        self.step()
        self.reply(self.model()['id'], 'The name is Rita.')
        self.step()
        req = self.model()
        proc = self.app.proc
        self.call('mesaStop', job=job)
        self.app.engine(proc, dict(type='done', id=req['id']))
        while not self.app.inbox.empty():
            self.step()
        self.assertTrue(proc.is_set())
        self.assertEqual(self.events()[-1]['state'], 'stopped')
        self.assertIsNone(self.app.mesa_retry)
        self.assertFalse(any(e.get('node')=='out' for e in self.events()))

    def test_invented_and_partial_dates_are_not_format_errors(self):
        graph = chain(node('msg','text',text='A entrega é a 2026-03-26.'),
                      node('agent','agent',role='Extrai apenas a data. Não inventes dados.'), OUT)
        for answer in ('2026-03-28', '2026-03', '03-26', 'Data: 2026-03-27'):
            self.call('mesaRun', graph=graph)
            self.step()
            self.step()
            self.reply(self.model()['id'], answer)
            self.assertEqual(self.complete()['state'], 'error')
        self.assertEqual(self.app.request_engine.call_count, 4)
        self.assertFalse(any(e.get('node')=='out' for e in self.events()))

    def test_explicit_json_only_role_retries_syntax_once(self):
        graph = chain(TEXT, node('agent','agent',role='Return valid JSON only.'), OUT)
        for final, status in (('{"answer":1}', 'done'), ('{', 'error')):
            self.call('mesaRun',graph=graph)
            self.step()
            self.step()
            self.reply(self.model()['id'], '{"secret":NaN}')
            self.step()
            req = self.model()
            self.assertNotIn('secret', repr(req))
            self.reply(req['id'], final)
            end = self.complete()
            self.assertEqual((end['state'],end['text']), (status,final if status == 'done' else ''))
        self.assertEqual(self.app.request_engine.call_count, 4)

    def test_english_literal_day_and_freeform_summary_are_distinct(self):
        from mesa_engine import check_agent
        for weekday in ('Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday'):
            agent = node('a','agent',role='Give only the day of the week.')
            match, note = check_agent(agent,'We will arrive on '+weekday+'.','an incorrect answer')
            self.assertEqual(match, weekday)
            self.assertTrue(note)
        self.assertEqual(check_agent(AGENT,'Notas','Resumo do mês.'), ('Resumo do mês.', ''))

    def test_simulation_uses_only_samples_and_predicts_skipped_path(self):
        graph = chain(FILE, AGENT, node('human','approval',question='Prosseguir?'),
                      node('judge','supervisor',role='Verifica.',model='missing'),
                      node('test','condition',contains='verde'))
        graph['nodes'] += [node('upper','fn',op='upper'),OUT,node('other','output')]
        graph['edges'] += [edge('test','upper','yes'),edge('upper','out'),edge('test','other','no')]
        before = self.app.db.total_changes
        with patch.object(mesa_store, '_access', side_effect=AssertionError), \
             patch.object(service.catalog, 'installed', side_effect=AssertionError):
            for source in (SITE,PROJECT,FILE):
                graph['nodes'][0] = source
                graph['edges'][0]['from'] = source['id']
                res = self.call('mesaSimulate', graph=graph, samples={source['id']:'Amostra','agent':'Verde'})
                self.assertEqual(res['text'],'VERDE')
                trace = {step['node']:step for step in res['trace']}
                self.assertEqual(trace['agent']['input'],'Amostra')
                self.assertEqual(trace['other']['status'],'skipped')
                self.assertEqual(trace['human']['text'],'Verde')
                self.assertNotIn('token',repr(res))
            res=self.call('mesaSimulate',graph=chain(TEXT,OUT),samples={'input':'Outro texto'})
            self.assertEqual(res['text'],'Outro texto')
            with self.assertRaises(ValueError):
                self.call('mesaSimulate',graph=chain(TEXT,OUT),samples={'out':'Não permitido'})
        self.assertEqual(self.app.db.total_changes,before)
        self.read.assert_not_called()
        self.fetch.assert_not_called()
        self.app.start_model.assert_not_called()

    def test_preflight_returns_blocking_nodes_together(self):
        graph=chain(node('doc','file',path='missing.txt'),node('ask','approval'),
                    node('judge','supervisor',role='Rever',model='invalid'),OUT)
        graph['nodes'].append(node('extra','code',expr='unknown'))
        self.assertEqual({i['node'] for i in self.call('mesaCheck',graph=graph)['issues']},
                         {'doc','ask','judge','extra'})
        self.read.assert_not_called()
        self.app.start_model.assert_not_called()

    def test_approval_is_explicit_bound_to_job_and_single_use(self):
        graph = chain(TEXT,node('human','approval',question='Prosseguir?'),OUT)
        job = self.call('mesaRun',graph=graph)['job']
        self.step(); self.step()
        event = self.events()[-1]
        self.assertEqual((event['state'],event['node'],event['input']),('waiting','human',TEXT['config']['text']))
        for data in [dict(token='bad',job=job),dict(pid='personal',token=event['token'],job=job),
                     dict(token=event['token'],job='other')]:
            with self.assertRaises(ValueError):
                self.call('mesaAdvance',**data)
        self.app.mesa_job.advance('PASS','')
        self.assertTrue(self.app.inbox.empty())
        self.call('mesaAdvance',job=job,token=event['token'])
        with self.assertRaises(ValueError):
            self.call('mesaAdvance',job=job,token=event['token'])
        done = self.complete()
        self.assertEqual((done['state'],done['text']),('done',TEXT['config']['text']))

    def test_gate_cancel_timeout_and_window_hidden(self):
        graph = chain(TEXT,node('human','approval',question='Prosseguir?'),OUT)
        for why in ('timeout','hidden','stop'):
            job = self.call('mesaRun',graph=graph)['job']
            self.step(); self.step()
            token = self.events()[-1]['token']
            if why=='timeout':
                self.app.mesa_job.waiting=(token,0)
                mesa_run.tick(self.app,service.catalog)
            elif why=='hidden':
                mesa_run.hidden(self.app)
            else:
                self.call('mesaStop',job=job)
            with self.assertRaises(ValueError):
                self.call('mesaAdvance',job=job,token=token)
            self.assertEqual(self.events()[-1]['state'],'stopped')
            self.assertIsNone(self.app.mesa_job)
        self.assertFalse(any(e.get('node')=='out' for e in self.events()))

    def test_unattended_approval_is_rejected_before_fetch(self):
        graph = chain(SITE,node('human','approval',question='Prosseguir?'),OUT)
        item = self.call('mesaSave',graph=graph,name='Protegido')['item']
        with self.assertRaisesRegex(ValueError,'manual'):
            self.call('mesaSchedule',circuit=item['id'],revision=item['revision'],minutes=60)
        with self.app.db:
            self.app.db.execute('UPDATE orchard_circuits SET minutes=60, due=0')
        mesa_run.tick(self.app,service.catalog)
        self.assertEqual(self.call('mesaList')['items'][0]['minutes'],0)
        with self.assertRaisesRegex(ValueError,'manual'):
            mesa_run.Run(self.app,self.pid,service.catalog,graph=graph,done=Mock())
        self.fetch.assert_not_called()

    def test_step_by_step_waits_before_read_before_code_and_output(self):
        graph = chain(SITE,node('cap','code',expr='text.upper()'),OUT)
        self.fetch.return_value='Texto'
        data=dict(graph=graph,stepwise=True)
        token=self.call('mesaReview',**data)['token']
        with self.assertRaises(ValueError):
            self.call('mesaRun',graph=graph,token=token)
        token=self.call('mesaReview',**data)['token']
        job=self.call('mesaRun',**data,token=token)['job']
        self.step()
        self.fetch.assert_not_called()
        for ident in ('site','cap','out'):
            e=self.events()[-1]
            self.assertEqual((e['state'],e['node']),('waiting',ident))
            self.call('mesaAdvance',job=job,token=e['token'])
            self.step(); self.step()
        self.fetch.assert_called_once()
        self.assertEqual(self.events()[-1]['text'],'TEXTO')

    def test_supervisor_forwards_only_original_on_exact_pass(self):
        graph = chain(TEXT,node('judge','supervisor',role='Há texto?',model='local-b'),OUT)
        for answer, expected in [('PASS (ok)','error'),('FAIL','error'),('PASS','done')]:
            job=self.call('mesaRun',graph=graph)['job']
            self.step(); self.step()
            req=self.model()
            self.assertEqual(self.app.active['model'],'local-b')
            self.assertIn('PASS',req['messages'][0]['content'])
            self.assertFalse(req['agent'] or req['web'] or req['programmer'])
            self.reply(req['id'], answer)
            done=self.complete()
            self.assertEqual(done['state'],expected)
            self.assertEqual(done['text'],TEXT['config']['text'] if expected=='done' else '')
            if expected=='error':
                self.assertFalse(any(e.get('node')=='out' and e['job']==job for e in self.events()))

    def test_supervisor_refusal_is_distinct_from_a_missing_decision(self):
        graph = chain(TEXT, node('judge','supervisor',role='Validar'), OUT)
        for reply, rejected in [('Falta a data.',True), ('',False), ('\u202e',False)]:
            self.call('mesaRun', graph=graph)
            self.step()
            self.step()
            self.reply(self.model()['id'], reply)
            end = self.complete()
            self.assertEqual((end['state'],end['node'],end['text']), ('error','judge',''))
            self.assertEqual(end['rejected'], rejected)
            self.assertEqual(end['retry'], not rejected)
            self.assertEqual(self.app.mesa_retry is None, rejected)
        self.assertFalse(any(e.get('node')=='out' for e in self.events()))

    def test_scheduled_supervisor_refusals_do_not_pause_and_visual_edits_survive(self):
        graph = chain(TEXT, node('judge','supervisor',role='Validar'), OUT)
        item = self.call('mesaSave', graph=graph, name='Revisão')['item']
        data = dict(circuit=item['id'], revision=item['revision'], minutes=60)
        token = self.call('mesaSchedule', **data)['token']
        item = self.call('mesaSchedule', token=token, **data)['item']
        for index in range(3):
            with self.app.db:
                self.app.db.execute('UPDATE orchard_circuits SET due=0')
            self.app.mesa_next = 0
            mesa_run.tick(self.app, service.catalog)
            self.step()
            self.step()
            req = self.model()
            edit = dict(circuit=item['id'], revision=item['revision'], name=item['name'])
            with self.assertRaises(ValueError):
                self.call('mesaSave', **edit, graph=chain(TEXT, OUT))
            item['graph']['nodes'][0]['x'] = index+1
            self.call('mesaSave', **edit, graph=item['graph'])
            self.reply(req['id'], 'Recusado por motivo privado')
            self.complete()
            item = self.call('mesaList')['items'][0]
            self.assertEqual((item['lastStatus'],item['minutes'],item['failures']), ('rejected',60,0))
            self.assertEqual(item['graph']['nodes'][0]['x'], index+1)
            self.assertNotIn('motivo privado', item['last'])
        self.assertNotIn('motivo privado', repr(self.events()))
        self.assertEqual(self.app.request_engine.call_count, 3)

    def test_replay_can_repair_failed_node_but_not_skip_access_or_human_gate(self):
        graph=chain(FILE,node('human','approval',question='Prosseguir?'),AGENT,OUT)
        self.read.return_value='Maçã'
        token=self.call('mesaReview',graph=graph)['token']
        failed=self.call('mesaRun',graph=graph,token=token)['job']
        self.step(); self.step()
        self.call('mesaAdvance',job=failed,token=self.events()[-1]['token'])
        self.step(); self.step()
        self.reply(self.model()['id'],'Inválido\u202e')
        err=self.complete()
        self.assertTrue(err['retry'])
        self.assertEqual(err['node'],'agent')
        patched=chain(FILE,graph['nodes'][1],node('agent','agent',role='Nova tarefa'),OUT)
        data=dict(graph=patched,retry=failed)
        with self.assertRaises(ValueError):
            self.call('mesaRun',**data)
        with self.assertRaises(ValueError):
            self.call('mesaReview',graph=chain(FILE,node('human','approval',question='Outro?'),AGENT,OUT),retry=failed)
        new=self.call('mesaReview',**data)['token']
        retry=self.call('mesaRun',**data,token=new)['job']
        self.step(); self.step()
        self.assertEqual(self.events()[-1]['state'],'waiting')
        self.call('mesaAdvance',job=retry,token=self.events()[-1]['token'])
        self.step(); self.step()
        req=self.model()
        self.assertIn('Nova tarefa',req['messages'][0]['content'])
        self.assertEqual(req['messages'][1]['content'],'Maçã')
        self.reply(req['id'],'Fruta')
        self.assertEqual(self.complete()['text'],'Fruta')
        self.read.assert_called_once()
        with self.assertRaises(ValueError):
            self.call('mesaReview',**data)

    def test_replay_is_ephemeral_and_scoped(self):
        for why in ('expired','forget','lock'):
            job, req=self.start_agent()
            self.reply(req['id'],'Falha\u202e')
            self.complete()
            data=dict(graph=chain(TEXT,AGENT,OUT),retry=job)
            with self.assertRaises(ValueError):
                self.call('mesaRun',pid='personal',**data)
            if why=='expired':
                self.app.mesa_retry['expires']=0
                mesa_run.tick(self.app,service.catalog)
            elif why=='forget':
                self.call('mesaForget')
            else:
                mesa_run.suspend(self.app)
            self.assertIsNone(self.app.mesa_retry)
            with self.assertRaises(ValueError):
                self.call('mesaRun',**data)

    def test_v2_round_trip_is_design_only(self):
        graph=chain(SITE,node('human','approval',question='Prosseguir?'),
                    node('r','supervisor',role='Válido?'),OUT)
        wire=self.call('mesaExport',name='Rever',graph=graph)['text']
        data=json.loads(wire)
        self.assertEqual(data['version'],2)
        self.assertEqual(set(data),{'format','name','version','graph'})
        self.assertEqual(self.call('mesaImport',text=wire)['graph'],data['graph'])
        for change in (dict(version=1),dict(values={'token':'PASS'}),dict(minutes=60)):
            with self.assertRaises(ValueError):
                self.call('mesaImport',text=json.dumps({**data,**change}))
        self.fetch.assert_not_called()

    def test_partial_review_binds_all_blocks_and_project_even_outside_target(self):
        graph=chain(SITE,OUT)
        data=dict(graph=graph,target='site')
        token=self.call('mesaReview',**data)['token']
        with self.assertRaises(ValueError):
            self.call('mesaRun',graph=chain(SITE,node('other','output')),target='site',token=token)
        token=self.call('mesaReview',**data)['token']
        with self.app.db:
            self.app.db.execute("UPDATE projects SET notes='Outro contexto' WHERE id=?", (self.pid,))
        with self.assertRaises(ValueError):
            self.call('mesaRun',**data,token=token)
        self.fetch.assert_not_called()

    def test_ai_review_draft_cannot_select_an_unapproved_model(self):
        graph=chain(TEXT,node('r','supervisor',role='Válido?',model='foreign:model'),
                    node('human','approval',question='Aceitas?'),OUT)
        plan=mesa_run.mesa_engine.parse_plan(json.dumps(graph))
        self.assertEqual(plan['graph']['nodes'][1]['config']['model'],'')
        self.assertEqual(plan['graph']['nodes'][2]['config'],{'question':'Aceitas?'})
