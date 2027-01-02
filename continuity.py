"""Cópias portáteis usando o mesmo formato do cofre, manutenção e atualizações."""
from contextlib import closing
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
import threading
import time

import continuity_update as updates
import vault

from orchard_language import tr


ACTIONS = frozenset('''continuityInfo continuityFolder continuityBackup continuitySchedule
    continuityPreview continuityRestore continuityRemove continuityCheck continuityDownload
    continuityInstall continuityRepair continuityCompact continuityUpdates
    continuityPrune continuityDependencies'''.split())
_NAME = re.compile(r'[\w .()-]{1,100}\.orchardbak')
_ID = re.compile(r'[a-zA-Z0-9._-]{1,128}')
_AUTO = re.compile(r'Auto-\d{8}-\d{6}-[a-f0-9]{12}\.orchardbak')
_HOURS = (0, 1, 6, 24, 168)
_KEEP = 7
_BAD = ('Esta cópia é incompatível ou está danificada. Mantive o histórico.',
          'This backup is incompatible or damaged. Your history was preserved.')
_BUSY = ('Aguarda o fim da tarefa atual.', 'Wait for the current task to finish.')
_STALE = ('A revisão expirou ou o ficheiro mudou. Revê a cópia novamente.',
            'The review expired or the file changed. Review the backup again.')
_TABLES = ('projects','chats','turns','docs','chat_flags','memories','generated_art','pictures',
           'routines','routine_history','routine_samples','routine_observations','shelf_books',
           'shelf_parts','smart_prompts','smart_stars','orchard_circuits','orchard_circuit_versions','orchard_mesa_templates')
_PREFS = {'theme','fontSize','sidebar','thinking','instructions','project'}
_INTERVAL = 'backupHours'
_UPDATE = 'releaseCheckDaily'


def _check(test, reason=None):
    if not test:
        raise ValueError(reason if reason is not None else tr(*_BAD))


def _child(base, name, create=False):
    base = Path(base)
    _check(base.is_dir() and not base.is_symlink() and base.resolve(strict=True)==base,
           tr('Pasta de dados indisponível.', 'Data folder unavailable.'))
    path = base / name
    if create:
        path.mkdir(mode=0o700,exist_ok=True)
    if os.path.lexists(path):
        st = path.lstat()
        _check(stat.S_ISDIR(st.st_mode) and not getattr(st,'st_file_attributes',0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
               and (os.name=='nt' or st.st_uid==os.getuid()) and path.resolve(strict=True)==path,
               tr('A pasta local foi substituída.', 'The local folder was replaced.'))
    return path


def _folder(base,create=False):
    return _child(base,'Cópias',create)


def _list(base):
    directory = _folder(base)
    if not directory.is_dir():
        return []
    entries = []
    for path in directory.iterdir():
        if not _NAME.fullmatch(path.name):
            continue
        try:
            stamp = vault._stamp(path.lstat())
            entries.append(dict(name=path.name,size=stamp[2],date=stamp[3]//1000000,
                                revision=hashlib.sha256(repr(stamp).encode()).hexdigest(),
                                auto=bool(_AUTO.fullmatch(path.name))))
        except (OSError,ValueError):
            continue
    return sorted(entries,key=lambda r:r['date'],reverse=True)


def _path(base,filename):
    _check(isinstance(filename,str) and _NAME.fullmatch(filename),tr('Escolhe uma cópia local.', 'Choose a local backup.'))
    return _folder(base)/filename


def _erase(key):
    if key is not None:
        vault._sodium().sodium_memzero(key,vault._KEY)


def _session_key(app):
    _erase(getattr(app,'_copy_key',None))
    app._copy_key = None
    app._copy_session_hours = 0


def _seal(data,password):
    salt=os.urandom(vault._SALT)
    key=vault._derive(password,salt,new=True)
    try:
        return vault._encrypt(data,key,salt)
    finally:
        _erase(key)


def _snapshot(app,password=None):
    if vault.is_encrypted(app.db):
        vault._ready(app.db,app.base,encrypted=True)
        blob,stamp=vault._read(app.db._lease.path)
        _check(stamp==app.db._stamp,vault.message(vault._CHANGED))
        return blob
    _check(vault.size(app.db)<=vault.LIMIT,tr('As cópias encriptadas admitem até 160 MiB.',
                                     'Encrypted backups can hold up to 160 MiB.'))
    if password is not None:
        return _seal(app.db.serialize(),password)
    key=getattr(app,'_copy_key',None)
    _check(key is not None,tr('Escolhe uma palavra-passe para proteger a cópia.', 'Choose a password to protect the backup.'))
    return vault._encrypt(app.db.serialize(),key,app._copy_salt)


def _save(base,blob,prefix):
    """Publicar pelo nome definitivo só depois de verificar os bytes encriptados."""
    folder=_folder(base,True)
    _check(blob.startswith(vault._MAGIC))
    name=prefix+time.strftime('-%Y%m%d-%H%M%S-')+secrets.token_hex(6)+'.orchardbak'
    target=_path(base,name)
    with tempfile.NamedTemporaryFile(dir=folder,prefix='.copia-',delete=False) as out:
        tmp=Path(out.name)
        try:
            out.write(blob)
            out.flush()
            os.fsync(out.fileno())
            out.seek(0)
            _check(out.read()==blob,tr('Não foi possível confirmar os bytes da cópia.', 'Could not verify the backup contents.'))
            out.close()
            _check(not os.path.lexists(target) and _folder(base)==folder)
            os.replace(tmp,target)
        finally:
            out.close()
            tmp.unlink(missing_ok=True)
    return name


def _auto_save(app,blob):
    try:
        saved=_save(app.base,blob,'Auto')
        # Só remover ficheiros dessa instalação. Nunca podar uma cópia importada
        # com nome semelhante ou que tenha sido substituída pelo utilizador.
        ledger=_folder(app.base)/'.automáticas.json'
        rows=[]
        if os.path.lexists(ledger):
            stamp=vault._stamp(ledger.lstat())
            _check(stamp[2]<65536)
            rows=json.loads(ledger.read_text(encoding='utf-8'))
            _check(isinstance(rows,list))
        rows.insert(0,[saved,hashlib.sha256(blob).hexdigest()])
        good=[]
        for name,digest in rows:
            if not _AUTO.fullmatch(name):
                continue
            path=_path(app.base,name)
            if not path.exists():
                continue
            if len(good)<_KEEP:
                good.append([name,digest])
                continue
            data,stamp=vault._read(path)
            if hashlib.sha256(data).hexdigest()==digest and vault._stamp(path.lstat())==stamp:
                path.unlink()
        with tempfile.NamedTemporaryFile(dir=ledger.parent,delete=False) as out:
            tmp=Path(out.name)
            out.write(json.dumps(good).encode())
        try:
            tmp.replace(ledger)
        finally:
            tmp.unlink(missing_ok=True)
        app._copy_problem=''
    except Exception:
        app._copy_problem=tr('Verifica a pasta das cópias e o espaço livre. A cópia automática não ficou confirmada.',
                             'Check the backup folder and free space. Orchard could not verify the automatic backup.')


def _auto_hours(app):
    value=app.prefs.get(_INTERVAL,0) if vault.is_encrypted(app.db) else getattr(app,'_copy_session_hours',0)
    return value if type(value) is int and value in _HOURS else 0


def _worker(app,fn):
    app._continuity_result=None
    generation=getattr(app,'_care_epoch',0)
    def run():
        try:
            result=dict(done=fn())
        except Exception as exc:
            result=dict(error=str(exc) if type(exc) is ValueError else
                        tr('Não foi possível concluir. Confirma o acesso, a ligação e o espaço no disco.',
                           'Could not complete the operation. Check access, connectivity and free disk space.'))
        if generation==getattr(app,'_care_epoch',0):
            app._continuity_result=result
        else:
            updates.discard(getattr(app,'_release',None))
            app._release=None
    app._continuity_worker=threading.Thread(target=run,daemon=True)
    app._continuity_worker.start()


def _running(app):
    worker=getattr(app,'_continuity_worker',None)
    return bool(worker and worker.is_alive())


def _check_release(app,credential):
    updates.discard(getattr(app,'_release',None))
    app._release=None
    plan=updates.latest(credential)
    if plan:
        plan.update(token=secrets.token_hex(24),expires=time.monotonic()+900)
        app._release=plan
        return tr('Há uma versão nova disponível.', 'A new version is available.')
    return tr('Esta versão está atualizada.', 'This version is up to date.')


def tick(app):
    """Aceder à base apenas na fila do serviço. I/O automático em segundo plano."""
    now=time.monotonic()
    if not app.db or _running(app) or now<getattr(app,'_copy_check',0):
        return
    app._copy_check=now+30
    try:
        plan=getattr(app,'_release',None)
        if plan and now>=plan['expires']:
            updates.discard(plan)
            app._release=None
        if vault.is_encrypted(app.db) and getattr(app,'_copy_key',None) is not None:
            _session_key(app)
        hours=_auto_hours(app)
        if hours and time.time() >= getattr(app,'_copy_after',0):
            if not hasattr(app,'_copy_after'):
                last=max((row['date']/1000 for row in _list(app.base) if row['auto']),default=0)
                app._copy_after=min(last,time.time())+hours*3600
                if time.time()<app._copy_after:
                    return
            app._copy_after=time.time()+hours*3600
            if vault.is_encrypted(app.db):
                # Ler o ficheiro atómico do cofre já encriptado, sem partilhar a chave.
                path=app.db._lease.path
                stamp=app.db._stamp
                def take():
                    try:
                        blob,current=vault._read(path)
                        _check(current==stamp)
                        _auto_save(app,blob)
                    except (OSError,ValueError):
                        app._copy_problem=tr('O cofre mudou durante a cópia. Nova tentativa dentro de um minuto.',
                                     'The vault changed during backup. Trying again in one minute.')
                        app._copy_after=time.time()+60
                _worker(app,take)
            else:
                # A chave de sessão é apagada ao bloquear ou fechar.
                blob=_snapshot(app)
                _worker(app,lambda:_auto_save(app,blob))
            return
        if app.prefs.get(_UPDATE) is True and now>=getattr(app,'_release_after',0):
            app._release_after=now+86400
            _worker(app,lambda:_check_release(app,''))
    except Exception:
        app._copy_problem=tr('A criação da cópia automática falhou. Confirma o cofre e o espaço livre.',
                             'Automatic backup failed. Check the vault and free disk space.')


def close(app):
    _session_key(app)
    app._care_epoch=getattr(app,'_care_epoch',0)+1
    app._continuity_result=None
    app._migration=None
    updates.discard(getattr(app,'_release',None))
    app._release=None
    for attr in ('_copy_check','_copy_after'):
        if hasattr(app,attr):
            delattr(app,attr)


def _portable(source,app):
    """Copiar dados para um esquema local novo, sem herdar gatilhos ou permissões."""
    with closing(sqlite3.connect(':memory:')) as old, closing(sqlite3.connect(':memory:')) as clean:
        old.deserialize(source)
        vault._setup(old)
        old.execute('pragma query_only=ON')
        _check(not old.execute("SELECT 1 FROM sqlite_schema WHERE type IN ('trigger','view') OR upper(sql) LIKE 'CREATE VIRTUAL%'").fetchone())
        vault._check(old)
        _check(not old.execute('pragma foreign_key_check').fetchone())
        vault._setup(clean)
        app._schema(clean)
        old_tables={n for n, in old.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
        new_tables={n for n, in clean.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
        _check({'prefs','projects','turns','chats','docs'}<=old_tables)
        _check(old.execute("SELECT 1 FROM projects WHERE id='personal'").fetchone())
        clean.execute('DELETE FROM projects')
        for table in _TABLES:
            if table not in old_tables or table not in new_tables:
                continue
            fields=[r[1] for r in clean.execute('PRAGMA table_info('+table+')')]
            _check(fields==[r[1] for r in old.execute('PRAGMA table_info('+table+')')])
            for row in old.execute('SELECT * FROM '+table):
                record=dict(zip(fields,row))
                for col in ('id','mid','pid','cid','doc','book','rid','request_id','circuit'):
                    value=record.get(col)
                    if value is not None and not (table=='routine_history' and col=='id'):
                        _check(isinstance(value,str) and _ID.fullmatch(value))
                if table=='projects':
                    record['folder']=''
                elif table=='orchard_circuits':
                    import mesa_store
                    mesa_store.restore_record(record)
                elif table in ('orchard_circuit_versions','orchard_mesa_templates'):
                    import mesa_library
                    mesa_library.restore_record(record)
                elif table=='turns':
                    _check(record['role'] in ('user','assistant') and isinstance(json.loads(record['meta']),dict))
                elif table=='routines':
                    config=json.loads(record['config'])
                    for c in (config,config.get('_advanced',{})):
                        if c.get('kind')=='file':
                            c['_scope']={'folder':''}
                    record.update(config=json.dumps(config),enabled=0,status='paused',
                                  message=tr('Revê o destino antes de retomar.', 'Review the destination before resuming.'),revision=secrets.token_hex(16))
                clean.execute('INSERT INTO '+table+' VALUES('+','.join('?'*len(fields))+')',tuple(record.values()))
        for key,value in old.execute('SELECT key,value FROM prefs'):
            if key not in _PREFS:
                continue
            val=json.loads(value)
            if key=='project' and (not isinstance(val,str) or not clean.execute('SELECT 1 FROM projects WHERE id=?',(val,)).fetchone()):
                continue
            if key in ('theme','fontSize','instructions') and not isinstance(val,str):
                continue
            if key in ('sidebar','thinking') and type(val) is not bool:
                continue
            clean.execute('INSERT OR REPLACE INTO prefs VALUES (?,?)',(key,value))
        clean.commit()
        vault._check(clean)
        _check(not clean.execute('pragma foreign_key_check').fetchone())
        counts={key:clean.execute('SELECT count(*) FROM '+key).fetchone()[0] for key in ('projects','chats','routines')}
        return clean.serialize(),counts


def _inspect_copy(app,d):
    app._migration=None
    name=d.get('name')
    password=d.pop('password',None)
    blob,stamp=vault._read(_path(app.base,name))
    salt=blob[len(vault._MAGIC):len(vault._MAGIC)+vault._SALT]
    key=vault._derive(password,salt)
    try:
        content=vault._decrypt(blob,key)
        try:
            clean,counts=_portable(content,app)
        except Exception:
            raise ValueError(tr(*_BAD)) from None
        digest=hashlib.sha256(blob).digest()
        token=secrets.token_hex(24)
        app._migration=(token,time.monotonic()+180,name,stamp,digest)
        return dict(token=token,counts=counts,name=name)
    finally:
        _erase(key)


def _restore(app,d):
    plan=getattr(app,'_migration',None)
    app._migration=None
    _check(plan and d.get('token')==plan[0] and time.monotonic()<plan[1],tr(*_STALE))
    _,_,name,stamp,digest=plan
    blob,current=vault._read(_path(app.base,name))
    _check(current==stamp and hashlib.sha256(blob).digest()==digest,tr(*_STALE))
    password=d.pop('password',None)
    salt=blob[len(vault._MAGIC):len(vault._MAGIC)+vault._SALT]
    key=vault._derive(password,salt)
    try:
        content=vault._decrypt(blob,key)
        clean,_=_portable(content,app)
    finally:
        _erase(key)
    db=app.db
    protect=not vault.is_encrypted(db)
    if protect:
        # Sem palavra-passe de destino, proteger o histórico anterior com a da cópia.
        _save(app.base,_seal(db.serialize(),password),'Anterior')
        app.db=db=vault.enable(db,app.base,password)
    else:
        _save(app.base,_snapshot(app),'Anterior')
    try:
        encrypted=vault._encrypt(clean,db._key,db._salt)
        _check(vault._decrypt(encrypted,db._key)==clean)
        db._stamp=vault._publish(db._lease,encrypted,db._stamp,verify=True)
    except Exception:
        if protect:
            try:
                app.db=vault.disable(db,app.base,password)
            except Exception:
                raise ValueError(tr('Falhou a reposição. O histórico anterior continua protegido pela palavra-passe de importação. Reabre o Orchard.',
                                    'Restore failed. The previous history remains protected by the import password. Reopen Orchard.')) from None
        raise
    return app._private_action(dict(action='vaultLock'))


def _usage(app):
    import model_choice
    import service
    db=app.db
    def total(table,expr):
        return db.execute('SELECT coalesce(sum('+expr+'),0) FROM '+table).fetchone()[0]
    models=model_choice.resources(service.catalog,app.base)['sizes'].values()
    return dict(database=vault.size(db),models=sum(n or 0 for n in models)*1048576,
                temporary=sum(stamp[2] for _,stamp in _old_packages(app.base)),
                pictures=total('generated_art','length(image)')+total('pictures','length(preview)+length(pixels)'),
                documents=total('docs','length(CAST(content AS BLOB))')+total('shelf_parts','length(CAST(text AS BLOB))'),
                messages=total('turns','length(CAST(text AS BLOB))'),
                free=shutil.disk_usage(app.base).free,
                reusable=db.execute('PRAGMA freelist_count').fetchone()[0]*db.execute('PRAGMA page_size').fetchone()[0])


def _old_packages(base):
    threshold=time.time_ns()-86400*10**9
    for path in base.glob('.atualizar-*'):
        if re.fullmatch(r'\.atualizar-[a-z0-9_]{8}',path.name):
            try:
                stamp=vault._stamp(path.lstat())
            except (OSError,ValueError):
                continue
            if stamp[-1]<threshold:
                yield path,stamp


def _dependencies():
    if sys.platform!='darwin' or getattr(sys,'frozen',False):
        return []
    commands=[]
    brew=Path('/opt/homebrew/bin/brew')
    if not vault.available() and brew.is_file() and os.access(brew,os.X_OK):
        commands.append([str(brew),'install','libsodium'])
    from model_catalog import BASE
    if Path(sys.executable).parent==BASE/'mlx/bin':
        missing=[package for module,package in [('mlx','mlx==0.33.0'),('mlx_lm','mlx-lm==0.32.2')]
                 if importlib.util.find_spec(module) is None]
        if missing:
            commands.append([sys.executable,'-I','-m','pip','--isolated','install','--only-binary=:all:',*missing])
    return commands


def _repair(commands):
    env={'HOME':str(Path.home()),'PATH':'/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin',
         'LANG':'en_US.UTF-8','HOMEBREW_NO_AUTO_UPDATE':'1','HOMEBREW_NO_INSTALL_CLEANUP':'1',
         'HOMEBREW_NO_ANALYTICS':'1','HOMEBREW_NO_ENV_HINTS':'1'}
    for command in commands:
        subprocess.run(command,check=True,env=env,cwd=Path.home(),timeout=300,
                       stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    return tr('Instalação concluída. Reabre o Orchard e volta a verificar o diagnóstico.',
              'Installation complete. Reopen Orchard and run diagnostics again.')


def _info(app):
    import service
    rows=_list(app.base)
    plan=getattr(app,'_release',None)
    release=None
    if plan and plan['expires']>time.monotonic():
        release={k:plan[k] for k in ('version','token','size','sha','name')}
        release['ready']=bool(plan.get('path'))
    storage=_usage(app)
    storage['copies']=sum(row['size'] for row in rows)
    checks=[
        [tr('Histórico', 'History'),app.db.execute('PRAGMA quick_check(1)').fetchone()[0]=='ok',tr('Confirma a integridade antes de migrar.',
                                     'Check integrity before migrating.')],
        [tr('Cofre e cópias', 'Vault and backups'),vault.available(),tr('Dependem de libsodium e da serialização de SQLite.',
                                     'Require libsodium and SQLite serialization.')],
        [tr('Modelos locais', 'Local models'),bool(service.catalog.available()),tr('Abre Modelos e componentes para configurar o motor.',
                                     'Open Models and components to configure the engine.') if hasattr(app,'setup') else tr('Confirma os pesos MLX e o motor nas definições.',
                                     'Check MLX weights and engine settings.')],
        [tr('Espaço livre', 'Free space'),storage['free']>3*vault.size(app.db)+104857600,tr('Reserva espaço para duas cópias e para a manutenção.',
                                     'Allow enough space for two backups and maintenance.')],
    ]
    if hasattr(app,'setup'):
        import pc_media
        image=pc_media.support()
        checks.append([tr('OCR local', 'Local OCR'),bool(image.get('ocr')),tr('Instala o OCR em Modelos e componentes.',
                                     'Install OCR in Models and components.')])
    else:
        import art_engine
        image=art_engine.Generator().support()
        checks.append([tr('Motor de texto MLX', 'MLX text engine'),all(importlib.util.find_spec(m) is not None for m in ('mlx','mlx_lm')),
                       tr('Instala os pacotes em falta no ambiente Python do Orchard.',
                          'Install missing packages in the Orchard Python environment.')])
    checks.append([tr('Imagens locais', 'Local images'),bool(image.get('available')),tr('Motor opcional. Consulta o guia para o ativar.',
                                     'Optional engine. See the guide to enable it.')])
    return dict(usage=storage,copies=rows[:150],count=len(rows),hours=_auto_hours(app),
                dependencies=[' '.join(cmd) for cmd in _dependencies()],
                encrypted=vault.is_encrypted(app.db),available=vault.available(),checks=checks,
                scheduled=app.prefs.get(_UPDATE) is True,cli=bool(updates.client()),version=updates.CURRENT,
                release=release,problem=getattr(app,'_copy_problem',''),running=_running(app),
                result=getattr(app,'_continuity_result',None))


def _open(path):
    if os.name=='nt':
        os.startfile(str(path))
    else:
        subprocess.Popen(['/usr/bin/open' if sys.platform=='darwin' else '/usr/bin/xdg-open',str(path)],
                         stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)


def action(app,d):
    op=d['action']
    _check(op in ACTIONS and app.db is not None and app.window_visible,tr('Abre e desbloqueia a janela do Orchard.',
                                     'Open and unlock the Orchard window.'))
    if op=='continuityInfo':
        return _info(app)
    _check(not _running(app),tr(*_BUSY))
    if op=='continuityFolder':
        _open(_folder(app.base,True))
        return True
    _check(d.get('confirmed') is True,tr('Confirma a operação na janela.', 'Confirm the operation in the window.'))
    _check(not app.active and not app.workers and not app.comparison and not app.art_job and
           not getattr(app,'flow_job',None) and not getattr(app,'mesa_job',None) and
           not getattr(app,'mesa_running',None) and
           app.scheduler and not app.scheduler.summary()['running'],tr(*_BUSY))
    _check(not app.db.in_transaction,tr(*_BUSY))
    if op=='continuitySchedule':
        hours=d.get('hours')
        _check(type(hours) is int and hours in _HOURS,tr('Escolhe o intervalo.', 'Choose the interval.'))
        if vault.is_encrypted(app.db):
            _session_key(app)
            app.preferences(**{_INTERVAL:hours})
        else:
            if hours:
                salt=os.urandom(vault._SALT)
                key=vault._derive(d.pop('password',None),salt,new=True)
                _session_key(app)
                app._copy_salt=salt
                app._copy_key=key
                app._copy_session_hours=hours
            else:
                _session_key(app)
            app.preferences(**{_INTERVAL:0})
        app._copy_check=app._copy_after=0
        return True
    if op=='continuityBackup':
        blob=_snapshot(app,d.pop('password',None))
        return dict(name=_save(app.base,blob,'Manual'))
    if op=='continuityPreview':
        return _inspect_copy(app,d)
    if op=='continuityRestore':
        return _restore(app,d)
    if op=='continuityRemove':
        path=_path(app.base,d.get('name'))
        stamp=vault._stamp(path.lstat())
        _check(d.get('date')==stamp[3]//1000000 and d.get('size')==stamp[2] and
               d.get('revision')==hashlib.sha256(repr(stamp).encode()).hexdigest(),tr(*_STALE))
        path.unlink()
        return True
    if op=='continuityUpdates':
        allow=d.get('enable')
        _check(type(allow) is bool and (not allow or updates.client()),tr('Instala e autentica a GitHub CLI para pesquisas diárias.',
                                     'Install and authenticate the GitHub CLI to check daily.'))
        app.preferences(**{_UPDATE:allow})
        app._release_after=0
        return True
    if op=='continuityCheck':
        token=d.pop('credential','')
        _worker(app,lambda:_check_release(app,token))
        return True
    if op in ('continuityDownload','continuityInstall'):
        plan=getattr(app,'_release',None)
        _check(plan and d.get('token')==plan['token'] and time.monotonic()<plan['expires'],tr(*_STALE))
        _check((op=='continuityInstall')==bool(plan.get('path')),tr(*_STALE))
        if op=='continuityDownload':
            token=d.pop('credential','')
            def receive():
                try:
                    return updates.download(app.base,plan,token)
                finally:
                    if plan is not getattr(app,'_release',None):
                        updates.discard(plan)
            _worker(app,receive)
            return True
        app._release=None
        return dict(message=updates.install(app.base,plan,_open))
    if op=='continuityCompact':
        vault._check(app.db)
        app.db.execute('VACUUM')
        vault._check(app.db)
        return True
    if op=='continuityRepair':
        vault._check(app.db)
        app.db.execute('REINDEX')
        app.db.execute('PRAGMA optimize')
        app.release()
        return True
    if op=='continuityDependencies':
        commands=_dependencies()
        _check(commands and d.get('commands')==[' '.join(c) for c in commands],tr(*_STALE))
        _worker(app,lambda:_repair(commands))
        return True
    if op=='continuityPrune':
        for path,stamp in _old_packages(app.base):
            if vault._stamp(path.lstat())==stamp:
                path.unlink()
        return True
    raise ValueError(tr('Operação inválida.', 'Invalid operation.'))
