"""Local, cross-project view of the existing schedulers. No new worker or remote API."""
import ctypes
import hashlib
import json
import os
import secrets
import shutil
import sys
import time
from datetime import datetime

import mesa_store
import model_choice
import orchard_flows as flows
import orchard_hub as hub
import routines
from orchard_language import tr


def _resources(s):
    """Sample the service without waking an engine, scanning models or running commands."""
    app = s.host
    now = s.monotonic()
    cpu = time.process_time()
    start, previous = getattr(s, 'control_cpu', (now, cpu))
    percent = None
    if now - start >= .25:
        percent = round(100 * max(0, cpu - previous) / (now - start), 1)
    if not hasattr(s, 'control_cpu') or percent is not None:
        s.control_cpu = (now, cpu)
    stats = dict(cpu=percent, cores=os.cpu_count(), peakMiB=None, freeMiB=None, availableMiB=None,
                 ramMiB=None, loaded=app.model if app.ready else '', selected=app.prefs.get('model', ''))
    try:
        total, available = model_choice._ram()
        if total and total > 0:
            stats['ramMiB'] = total // 2**20
            if available is not None and 0 <= available <= total:
                stats['availableMiB'] = available // 2**20
    except (OSError, ValueError, AttributeError, ctypes.ArgumentError):
        pass
    try:
        stats['freeMiB'] = shutil.disk_usage(app.base).free // 2**20
    except OSError:
        pass
    try:
        if sys.platform == 'win32':
            class Counters(ctypes.Structure):
                _fields_ = [('size', ctypes.c_uint32), ('faults', ctypes.c_uint32),
                            ('peak', ctypes.c_size_t), ('remaining', ctypes.c_size_t * 7)]

            info = Counters()
            info.size = ctypes.sizeof(info)
            if ctypes.windll.kernel32.K32GetProcessMemoryInfo(ctypes.c_void_p(-1), ctypes.byref(info), info.size):
                stats['peakMiB'] = info.peak // 2**20
        else:
            import resource
            peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            stats['peakMiB'] = peak // (2**20 if sys.platform == 'darwin' else 1024)
    except (ImportError, OSError, AttributeError, ctypes.ArgumentError):
        pass
    return stats


def _entry(kind, ident, pid, name, revision, *, cfg=None, running=False, enabled=False, due=0,
           last=0, failed=False, detail='', step=''):
    cfg = cfg or {}
    # Bind every action to the particular task, permissions and invocation the user saw.
    key = kind + '/' + ident
    stamp = json.dumps([key, pid, revision, running, enabled, due, last])
    version = hashlib.sha256(stamp.encode()).hexdigest()
    schedule = cfg.get('schedule', '')
    at = cfg.get('at', 0)
    if schedule in ('daily', 'weekly'):
        at = round(datetime.fromisoformat(cfg['_local']).timestamp() * 1000)
    return dict(kind=kind, id=ident, key=key, pid=pid, version=version, name=name,
                running=bool(running), enabled=bool(enabled), due=due if enabled else 0,
                last=last, failed=bool(failed), detail=detail[:220], step=step,
                schedule=schedule, minutes=cfg.get('minutes', 0), at=at)


def _node(job):
    return ((job.step or {}).get('node') or {}).get('name', '') if job else ''


def _tasks(s):
    """Return sanitized summaries. Bodies, reports and access details stay out of polling."""
    app = s.host
    for row in s.db.execute('SELECT * FROM routines'):
        cfg, rid = routines._config(row), row['rid']
        running = s._running(rid)
        item = _entry('routine', rid, row['pid'], cfg['name'], row['revision'], cfg=cfg,
                      running=running, enabled=row['enabled'], due=row['due'], last=row['last'],
                      failed=not running and (row['failures'] or row['status'] == 'error'),
                      detail=cfg['url'] or cfg['path'])
        item['subtype'] = cfg['kind']
        item['canResume'] = row['status'] == 'paused'
        yield item, row
    flow = getattr(app, 'flow_job', None)
    for row in s.db.execute("""SELECT r.*, (SELECT created FROM orchard_jobs WHERE rule=r.id
                               ORDER BY id DESC LIMIT 1) AS last FROM orchard_rules r"""):
        cfg, rid = json.loads(row['spec']), row['id']
        running = bool(flow and flow[0] == rid and not flow[1].is_set())
        source = cfg.get('url') or cfg.get('query', {}).get('query') or '/'.join(cfg.get('source', [])) or '.'
        item = _entry('flow', rid, row['pid'], tr(*flows.KINDS[cfg['kind']]), row['spec'], cfg=cfg,
                      running=app.flow_ticket if running else '', enabled=row['enabled'],
                      due=row['due'], last=row['last'] or 0,
                      failed=row['failures'], detail=source)
        item['canResume'] = cfg['schedule'] != 'once'
        yield item, row
    job, running = getattr(app, 'mesa_job', None), getattr(app, 'mesa_running', None)
    for row in s.db.execute("""SELECT id,pid,name,revision,minutes,due,lastAt,failures,
                               EXISTS(SELECT 1 FROM orchard_mesa_intervals WHERE circuit=c.id) AS had_schedule,
                               (SELECT status FROM orchard_circuit_history WHERE circuit=c.id
                                ORDER BY id DESC LIMIT 1) AS latest FROM orchard_circuits c"""):
        current = job if running == (row['pid'], row['id']) else None
        cfg = dict(schedule='interval', minutes=row['minutes']) if row['minutes'] else {}
        item = _entry('circuit', row['id'], row['pid'], row['name'], row['revision'], cfg=cfg,
                      running=current.id if current else '', enabled=bool(cfg), due=row['due'],
                      last=row['lastAt'], failed=row['failures'] or row['latest'] == 'error',
                      step=_node(current))
        item['revision'] = row['revision']
        item['rejected'] = row['latest'] == 'rejected'
        item['paused'] = not row['minutes'] and bool(row['had_schedule'] or row['lastAt'])
        yield item, row
    if job and not job.automatic:
        yield _entry('canvas', job.id, job.pid, tr('Mesa de agentes', 'Agent Canvas'), job.id,
                     running=True, step=_node(job)), None
    if s._active_agent():
        active = app.active
        label = (tr('Programador', 'Developer') if active.get('program') else
                 tr('Equipa de agentes', 'Agent team') if active.get('team') else tr('Agente', 'Agent'))
        if '_controlId' not in active:
            active['_controlId'] = secrets.token_hex(16)
        pending = tr('A aguardar autorização', 'Awaiting approval') if active.get('proposal') else ''
        team = active.get('team')
        if not pending and isinstance(team, dict):
            pending = team.get('title', '')
        yield _entry('agent', active['_controlId'], active['pid'], label, active.get('cid'),
                     running=True, step=pending, detail=active.get('model', '')), None


def _history(s, item, row):
    rid = item['id']
    if item['kind'] == 'routine':
        return [dict(h) for h in s.db.execute(
            'SELECT at,status,message FROM routine_history WHERE rid=? ORDER BY id DESC LIMIT 20', (rid,))]
    if item['kind'] == 'flow':
        return [dict(at=h[0], message=h[1], status='error' if h[1].startswith(('Falha · ', 'Failed · ')) else 'ok')
                for h in s.db.execute('SELECT created,report FROM orchard_jobs WHERE rule=? ORDER BY id DESC LIMIT 10', (rid,))]
    if item['kind'] == 'circuit':
        history = [dict(at=h[0], status=h[1], message='') for h in s.db.execute(
            'SELECT at,status FROM orchard_circuit_history WHERE circuit=? ORDER BY id DESC LIMIT 10', (rid,))]
        if row['lastAt']:
            # Older installs have a result but no per-run metadata.
            latest = next((h for h in history if h['status'] != 'stopped'), None)
            if latest:
                latest['message'] = mesa_store.last_result(row, latest['status'])
            else:
                history.append(dict(at=row['lastAt'], status='error' if item['failed'] else 'ok', message=row['last']))
        return history
    return []


def _access(item, row):
    kind = item['kind']
    if kind == 'routine':
        return routines.permissions(routines._config(row))
    if kind == 'flow':
        return flows.permissions(json.loads(row['spec']))
    if kind == 'circuit':
        if not row['minutes']:
            return tr('Sem horário autorizado. Revê os acessos na Mesa.', 'No schedule is authorized. Review access in Agent Canvas.')
        try:
            graph, scope = mesa_store._decode(row['spec'], strict=True), json.loads(row['scope'])
            return mesa_store.describe_access(graph, scope)
        except (ValueError, KeyError, TypeError, RecursionError):
            return tr('Revê o circuito e os acessos na Mesa.', 'Review this circuit and its access on Agent Canvas.')
    if kind == 'canvas':
        return tr('Execução manual da Mesa, limitada a esta sessão.', 'Manual Agent Canvas run for this session only.')
    return tr('Acompanha os pedidos de autorização na conversa.', 'Review approval requests in the conversation.')


def _sessions(app):
    # Never include the pairing code, address, fingerprint, credentials or probe results.
    link = getattr(app, 'phone', None)
    phone = dict(pid=link.pid, caps=sorted(link.caps)) if link and not link.expired() else None
    return dict(phone=phone, guardian=bool(getattr(app, '_guardian', None)),
                background=bool(app.prefs.get('routineBackground')))


def _overview(s, d):
    result = dict(rows=[item for item, _ in _tasks(s)], sessions=_sessions(s.host), now=s.now())
    if d.get('view') == 'resources':
        result['resources'] = _resources(s)
    if d.get('view') == 'activity':
        pid = d.get('pid')
        rows = s.db.execute("""SELECT pid,created AS at,label,detail,state FROM orchard_events
                               WHERE ?='' OR pid=? ORDER BY id DESC LIMIT 200""", (pid or '', pid or ''))
        events = [dict(r) for r in rows]
        for h in s.db.execute('''SELECT r.pid,h.at,r.config,h.rid,h.message,h.status
                                 FROM routine_history h JOIN routines r ON r.rid=h.rid
                                 WHERE ?='' OR r.pid=? ORDER BY h.id DESC LIMIT 200''', (pid or '', pid or '')):
            events.append(dict(pid=h['pid'], at=h['at'], label=routines._config(h)['name'], key='routine/'+h['rid'],
                               detail=h['message'][:340], status=h['status']))
        result['events'] = sorted(events, key=lambda event: event['at'], reverse=True)[:200]
    return result


def _target(s, d):
    for item, row in _tasks(s):
        if (item['key'], item['pid'], item['version']) == (d.get('key'), d.get('pid'), d.get('version')):
            if item['kind'] == 'circuit' and d['action'] == 'routineControlRead':
                row = mesa_store._find(s.host, item['pid'], item['id'])
            return item, row
    raise ValueError(tr('A tarefa mudou. Atualiza e volta a rever.', 'This task changed. Refresh and review it again.'))


def _cancel(s, item):
    app, kind, rid = s.host, item['kind'], item['id']
    hub.check(item['running'])
    message = tr('Execução interrompida.', 'Run stopped.')
    if kind == 'routine':
        s._cancel(rid)
        s.db.execute("UPDATE routines SET status='stopped',message=?,revision=? WHERE rid=?",
                     (message, routines._stamp(), rid))
        s._history(rid, 'stopped', message, False)
    elif kind == 'flow':
        flows.stop(app, rid)
    elif kind in ('canvas', 'circuit'):
        app.mesa_job.cancel()
        return  # The scheduled run callback records its own event.
    else:
        hub.check(kind == 'agent')
        app.stop()
    hub.event(app, item['pid'], item['name'], message, tr('Interrompida', 'Stopped'))


def _pause(s, item, row):
    app, kind, rid = s.host, item['kind'], item['id']
    hub.check(item['enabled'])
    if kind == 'routine':
        s._pause(row)
        hub.event(app, item['pid'], item['name'], '', tr('Pausada', 'Paused'))
    elif kind == 'flow':
        flows.action(app, dict(action='flowPause', pid=item['pid'], rid=rid, confirmed=True))
    else:
        hub.check(kind == 'circuit')
        mesa_store.handle(app, 'mesaSchedule', dict(pid=item['pid'], circuit=rid,
                                                    revision=row['revision'], minutes=0))


def _plan(s, item, row, intent):
    """Re-check scopes before both review and use. Never accept a proposed config from the UI."""
    kind, pid, now = item['kind'], item['pid'], s.now()
    hub.check(kind in ('routine', 'flow') and intent in ('run', 'resume') and not item['running'])
    if kind == 'routine':
        cfg = routines._config(row)
        if cfg['kind'] == 'file':
            folder = s._folder(pid)
            hub.check(cfg['_scope']['folder'] == folder and
                      cfg['_scope'] == routines._file_scope(folder, cfg['path']), tr(*routines._FOLDER))
    else:
        cfg = json.loads(row['spec'])
        flows.scope(s.host, pid, cfg)
    if intent == 'run':
        hub.check(item['enabled'] or (not item['canResume'] and item['schedule'] == 'once'),
                  tr('Retoma primeiro o agendamento.', 'Resume the schedule first.'))
        return 0
    hub.check(not item['enabled'] and item['canResume'])
    if row['due'] < now and item['schedule'] in ('daily', 'weekly'):
        return routines._following(cfg, now)
    return max(now, row['due'])


def _grant(s, item, row, intent, due):
    app, pid, rid = s.host, item['pid'], item['id']
    if intent == 'run':
        if item['kind'] == 'routine':
            s.action(dict(action='routineRun', rid=rid))
        else:
            hub.check(not getattr(app, 'flow_job', None) and not getattr(app, 'setup_job', None),
                      tr('Aguarda a conclusão da regra ou da instalação.', 'Wait for the current rule or setup to finish.'))
            flows._start(app, row, manual=True)
    else:
        if item['kind'] == 'routine':
            s._resume(row)
        else:
            s.db.execute('UPDATE orchard_rules SET enabled=1,due=?,failures=0 WHERE id=? AND pid=?', (due, rid, pid))
        hub.event(app, pid, item['name'], tr('Agendamento retomado', 'Schedule resumed'),
                  tr('Autorizada', 'Allowed'))


def action(s, d):
    op = d['action']
    if op == 'routineControl':
        return _overview(s, d)
    if op == 'routineControlReview' and d.get('intent') == 'discard':
        if s.control_review and s.control_review[0] == d.get('token'):
            s.control_review = None
        return True
    pending = s.control_review
    if op != 'routineControlRead':
        s.control_review = None
    item, row = _target(s, d)
    if op == 'routineControlRead':
        return dict(item=item, history=_history(s, item, row), access=_access(item, row))
    if op == 'routineControlReview':
        intent = d.get('intent')
        due = _plan(s, item, row, intent)
        token = secrets.token_urlsafe(24)
        s.control_review = (token, s.monotonic() + routines.REVIEW_SECONDS, item['version'], intent)
        return dict(token=token, item=item, access=_access(item, row), due=due)
    with s.db:
        if op == 'routineControlCancel':
            _cancel(s, item)
        elif op == 'routineControlPause':
            _pause(s, item, row)
        else:
            intent = {'routineControlRun': 'run', 'routineControlResume': 'resume'}.get(op)
            hub.check(not (set(d) - {'action', 'id', 'token', 'key', 'pid', 'version'}), tr(*routines._EXPIRED))
            hub.check(intent and pending and pending[0] == d.get('token') and s.monotonic() < pending[1]
                      and pending[2:] == (item['version'], intent), tr(*routines._EXPIRED))
            due = _plan(s, item, row, intent)
            _grant(s, item, row, intent, due)
    s._notify()
    return True
