"""Condições e ações declarativas. Um worker de leitura, com a gravação no serviço."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import secrets
import stat
import threading
import time

import files
import monitor
import operations as ops
import orchard_hub as hub
import orchard_docs
import recycle
import routines
import websearch

from orchard_language import tr

SCHEMA="""
CREATE TABLE IF NOT EXISTS orchard_rules(
 id TEXT PRIMARY KEY,pid TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
 spec TEXT NOT NULL,enabled INTEGER NOT NULL,due INTEGER NOT NULL,
 previous TEXT NOT NULL,failures INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS orchard_jobs(
 id INTEGER PRIMARY KEY,rule TEXT REFERENCES orchard_rules(id) ON DELETE CASCADE,
 created INTEGER NOT NULL,report TEXT NOT NULL,unread INTEGER NOT NULL);
"""
ACTIONS={'flowList','flowReview','flowRun','flowPause','flowRemove','flowRead'}
KINDS={'folder':('Resumir documentos', 'Summarize documents'),'invoices':('Organizar faturas', 'Organize invoices'),'news':('Pesquisar e comparar', 'Search and compare'),'site':('Ler página HTTPS',
                                     'Read an HTTPS page'),'duplicates':('Identificar duplicados',
                                     'Find duplicates')}
EXTS={'md','txt','pdf','docx','xlsx','pptx','csv','rtf','odt'}
check=hub.check
now=lambda:int(time.time()*1000)


def preview(app,d):
    pid=d['pid']
    root=hub.folder(app,pid)
    config=dict(kind=d.get('kind'),schedule=d.get('schedule'),root=root,
                condition=routines._text(d.get('condition',''),100),format=d.get('format'))
    kind=config['kind']
    check(kind in KINDS and config['format'] in ('notice','pdf','md','xlsx'),tr('Escolhe uma tarefa e o resultado.',
                                     'Choose a task and the output.'))
    repeat=config['schedule']
    check(repeat in ('once','interval','daily','weekly'))
    if repeat=='interval':
        minutes=d.get('minutes')
        check(type(minutes) is int and 15<=minutes<=10080,tr('Usa um intervalo entre 15 e 10 080 minutos.',
                                     'Use an interval between 15 and 10,080 minutes.'))
        config.update(minutes=minutes)
    elif repeat!='once':
        at=d.get('at')
        check(type(at) is int and now()<at<253370764800000,tr('Indica uma data e hora futuras.',
                                     'Choose a date and time in the future.'))
        config.update(at=at,_local=datetime.fromtimestamp(at/1000).isoformat())
    when=tr('Agora, uma vez.', 'Run once now.') if repeat=='once' else routines._when(config)
    config.update(organize=kind=='invoices' and d.get('organize') is True,onlyNew=d.get('onlyNew') is True)
    with files._directory(root,[]) as (_,chain):config['rootChain']=chain
    if kind in ('news','site'):
        query=routines._text(d.get('query'),400,True)
        if kind=='news':
            config['query']=websearch.prepare_search(query)
        else:
            config['url']=monitor.validate_url(query)
    else:
        source=files._parts(d.get('path') or '.',True)
        with files._directory(root,source) as (_,chain):config['chain']=chain
        config['source']=source
    return hub.review(app,pid,'flow',tr(*KINDS[kind])+'\n'+when+'\n'+permissions(config),config,tr('Autorizar automatização?',
                                     'Allow automation?'))


def permissions(config):
    kind,root=config['kind'],config['root']
    if kind in ('news','site'):
        if kind=='news':
            query=config['query']['query']
            access=tr('Enviar apenas estes termos ao Bing e, se necessário, ao Naver. Comparar títulos, ligações e excertos.\n',
                      'Send only these terms to Bing and, if necessary, to Naver. Compare titles, links and excerpts.\n')+query
        else:
            access=tr('Ler texto de uma página HTTPS pública, sem sessão nem redirecionamentos. O site recebe o IP.\n',
                      'Read the text of a public HTTPS page without a signed-in session or redirects. '
                      'The website receives your IP address.\n')+config['url']
    else:
        source=config['source']
        access=(tr('Ler documentos diretamente nesta pasta, até 50 por execução e 20 MiB por ficheiro. '
                'Extensões permitidas · ',
                   'Read documents directly in this folder, up to 50 per run and 20 MiB per file. Allowed extensions · ')+', '.join(sorted(EXTS))+'.\n'+str(Path(root).joinpath(*source)))
    extra=tr('\nConter «', '\nContains “')+config['condition']+tr('»', '”') if config['condition'] else ''
    if config['onlyNew']:extra+=tr('\nApenas novidades após a primeira leitura, que inclui os atuais.',
                                   '\nThe first check includes current items. Subsequent checks include only new items.')
    extra+=tr('\nGuardar registo no Orchard e avisar quando houver resultados.',
              '\nKeep a record in Orchard and notify you of results.')
    if config['format']!='notice':
        extra+=tr('\nCriar relatório ', '\nCreate a report in ')+config['format'].upper()+tr(' na pasta do projeto, fora do cofre.\n',
                                     ' in the project folder, outside the vault.\n')+root
    if config['organize']:
        extra+=tr('\nCriar pastas Faturas-AAAA-MM e copiar faturas com datas reconhecidas na pasta do projeto. Preservar os originais. Sem substituir ficheiros.',
                  '\nCreate folders named Faturas-YYYY-MM and copy invoices with recognized dates into '
                  'them in the project folder. Preserve originals and never overwrite files.')
    return access+extra


def scope(app,pid,cfg):
    root=hub.folder(app,pid)
    check(root==cfg['root'],files.CHANGED)
    with files._directory(root,[]) as (_,chain):check(cfg['rootChain']==chain,files.CHANGED)
    if 'source' in cfg:
        with files._directory(root,cfg['source']) as (_,chain):check(cfg['chain']==chain,files.CHANGED)


def activate(app,pid,cfg):
    scope(app,pid,cfg)
    check(app.db.execute('SELECT count(*) FROM orchard_rules').fetchone()[0]<24,tr('Limite de 24 automatizações.',
                                     'Limit of 24 automations.'))
    rid=secrets.token_hex(16)
    app.db.execute("INSERT INTO orchard_rules VALUES(?,?,?,1,?,'{}',0)",(rid,pid,json.dumps(cfg),cfg.get('at',now())))
    hub.event(app,pid,tr('Autorização concedida', 'Permission granted'),tr(*KINDS[cfg['kind']]))
    notify(app)
    return dict(message=tr('Automatização autorizada.', 'Automation authorized.'),rid=rid)


def _invoice(text):
    date=re.search(r'\b(\d{1,2})[./-](\d{1,2})[./-](20\d\d)\b',text)
    iso=re.search(r'\b(20\d\d)-(\d\d)-(\d\d)\b',text)
    try:
        stamp=(datetime(*map(int,date.groups()[::-1])) if date else datetime(*map(int,iso.groups())) if iso else None)
    except ValueError:stamp=None
    totals={v.replace(' ','').replace('.','') for v in re.findall(
        r'(?im)\btotal(?:\s+(?:a pagar|com iva|da fatura))?\s*[:=]?\s*(?:€\s*)?([0-9][0-9. ]*,\d\d)\s*(?:€|eur\b)',text)}
    amount=next(iter(totals)) if len(totals)==1 else tr('Confirmar', 'Review')
    return stamp.strftime('%Y-%m-%d') if stamp else '',amount


def _read(cfg,previous,cancel):
    rows=[]
    values={}
    copies=[]
    kind=cfg['kind']
    condition=cfg['condition'].casefold()
    only=cfg['onlyNew']
    if kind in ('site','news'):
        if kind=='site':
            text=monitor.fetch(cfg['url'],cancel)
            items=[dict(url=cfg['url'],title='Página',snippet=text)]
        else:items=websearch.search(cfg['query'],cancel)
        for obj in items:
            text=obj['title']+' · '+obj['snippet']
            if condition and condition not in text.casefold():continue
            key=obj['url']
            digest=hashlib.sha256(text.encode()).hexdigest()
            values[key]=digest
            if only and previous.get(key)==digest:continue
            state=tr('Alterado', 'Changed') if key in previous and previous[key]!=digest else tr('Igual', 'Unchanged') if key in previous else tr('Novo', 'New')
            # A mudança de idioma não altera o conteúdo nem o resumo usado na comparação.
            excerpt=files.select_context(text,condition,1050)
            if kind=='site' and excerpt.startswith('Página · '):
                excerpt=tr('Página · ', 'Page · ')+excerpt[len('Página · '):]
            rows.append([state,key,excerpt])
        if kind=='news':
            rows.extend([tr('Saiu dos resultados', 'No longer in the results'),key,''] for key in previous if key not in values)
        return values,rows,copies
    seen={}
    volume=0
    with files._directory(cfg['root'],cfg['source']) as (fd,scope_):
        check(cfg['chain']==scope_,files.CHANGED)
        with files.os.scandir(fd) as directory:
            entries=[]
            for i,entry in enumerate(directory):
                check(i<4096,tr('Pasta demasiado grande. Escolhe uma subpasta.', 'Folder too large. Choose a subfolder.'))
                name=entry.name
                if not files._permitted(name) or name.startswith('Orchard-relatorio-') or files._kind(name) not in EXTS:
                    continue
                # Windows supplies pathlib.Path. Use one non-following stat on every platform.
                info=entry.stat(follow_symlinks=False)
                if info.st_nlink!=1 or files._hidden(info) or not stat.S_ISREG(info.st_mode):continue
                entries.append(name)
        check(len(entries)<=50,tr('Escolhe uma pasta com até 50 documentos.', 'Choose a folder with up to 50 documents.'))
        for name in sorted(entries):
            if cancel.is_set():raise ValueError(tr('Cancelada.', 'Canceled.'))
            raw,info=files._file(fd,name,files.MAX_INPUT)
            check(raw is not None,files.CHANGED)
            volume+=len(raw)
            check(volume<=100*1024**2,tr('O conjunto ultrapassa 100 MiB.', 'The total exceeds 100 MiB.'))
            digest=hashlib.sha256(raw).hexdigest()
            values[name]=digest
            if kind=='duplicates':
                if digest in seen and (not only or previous.get(name)!=digest or previous.get(seen[digest])!=digest):
                    if condition in (name+' '+seen[digest]).casefold():rows.append([name,seen[digest],str(len(raw))+' bytes'])
                seen[digest]=name
                continue
            if only and previous.get(name)==digest:continue
            try:text=files._extract(raw,files._kind(name))
            except (ValueError,OSError):
                rows.append([name,tr('Ignorado', 'Skipped'),tr('Conteúdo protegido, inválido ou sem texto legível.',
                                     'Protected or invalid content, or no readable text.')])
                values.pop(name,None)
                continue
            if condition and condition not in text.casefold():continue
            if kind=='invoices':
                date,amount=_invoice(text)
                rows.append([name,date or tr('Confirmar', 'Review'),amount])
                if date and cfg['organize'] and re.search(r'\b(?:fatura|factura|invoice|recibo)\b',text,re.I):
                    copies.append(('/'.join(cfg['source']+[name]),'Faturas-'+date[:7],name,info))
            else:
                lines=' '.join(files.select_context(text,condition or tr('resumo total conclusão', 'summary total conclusion'),740).split())
                rows.append([name,tr('Igual', 'Unchanged') if previous.get(name)==digest else tr('Alterado', 'Changed') if name in previous else tr('Novo',
                                     'New'),lines])
    return values,rows,copies


def _worker(inbox,rid,cfg,previous,cancel):
    try:reply=(_read(cfg,previous,cancel),None)
    except Exception as e:reply=(None,str(e)[:230] if isinstance(e,ValueError) else tr('Não foi possível efetuar a leitura.',
                                     'Could not read the source.'))
    inbox.put(('flow',rid,cancel,*reply))


def notify(app):
    scheduler=getattr(app,'scheduler',None)
    if scheduler and not scheduler.closed:
        scheduler._notify()


def pause_all(app):
    pending=getattr(app,'hub_pending',None)
    if pending and pending[3]=='flow':
        app.hub_pending=None
    stop(app)
    app.db.execute('UPDATE orchard_rules SET enabled=0 WHERE enabled=1')


def stop(app,rid=None):
    job=getattr(app,'flow_job',None)
    if job and (not rid or job[0]==rid):job[1].set()


def project_changed(app,pid):
    for row in app.db.execute('SELECT id FROM orchard_rules WHERE pid=?',(pid,)):stop(app,row[0])
    app.db.execute('UPDATE orchard_rules SET enabled=0 WHERE pid=?',(pid,))


def tick(app):
    if getattr(app,'flow_job',None) or getattr(app,'setup_job',None):return
    row=app.db.execute('SELECT * FROM orchard_rules WHERE enabled=1 AND due<=? ORDER BY due LIMIT 1',(now(),)).fetchone()
    if row:_start(app,row)


def _start(app,row,manual=False):
    cfg=json.loads(row['spec'])
    try:scope(app,row['pid'],cfg)
    except (OSError,ValueError):
        with app.db:
            project_changed(app,row['pid'])
            hub.event(app,row['pid'],tr('Automatização suspensa', 'Automation suspended'),files.CHANGED,tr('Pausada', 'Paused'))
        notify(app)
        if manual:raise ValueError(tr('A pasta mudou. Revê a autorização.', 'The folder changed. Review access.'))
        return
    rid=row['id']
    cancel=threading.Event()
    started=now()
    extra=manual and row['due']>started and cfg['schedule']!='once'
    following=row['due'] if extra else routines._following(cfg,started)
    with app.db:app.db.execute('UPDATE orchard_rules SET due=?,enabled=? WHERE id=?',(following,int(bool(following)),rid))
    app.flow_job=(rid,cancel)
    app.flow_ticket=secrets.token_hex(16)
    try:
        threading.Thread(target=_worker,daemon=True,args=(app.inbox,rid,cfg,json.loads(row['previous']),cancel)).start()
    except RuntimeError:
        completed(app,rid,cancel,None,tr('Falha ao iniciar a regra.', 'Could not start the rule.'))
        return
    notify(app)


def _output(app,pid,cfg,rows,copies):
    headers={'invoices':[tr('Documento', 'Document'),tr('Data', 'Date'),tr('Total em EUR', 'Total in EUR')],'duplicates':[tr('Documento', 'Document'),tr('Igual a', 'Same as'),tr('Tamanho', 'Size')],
             'folder':[tr('Documento', 'Document'),tr('Estado', 'Status'),tr('Excerto relevante', 'Relevant excerpt')]}.get(cfg['kind'],[tr('Estado', 'Status'),tr('Fonte', 'Source'),tr('Texto', 'Text')])
    report=tr(*KINDS[cfg['kind']])+' · '+datetime.now().strftime(tr('%d/%m/%Y %H:%M', '%Y-%m-%d %H:%M'))+'\n\n'+'\n\n'.join(' · '.join(r) for r in rows)
    paths=[]
    if rows and cfg['format']!='notice':
        fmt=cfg['format']
        name='Orchard-relatorio-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+secrets.token_hex(3)+'.'+fmt
        if fmt=='xlsx':
            import csv,io
            tab=io.StringIO()
            csv.writer(tab,delimiter=';').writerows([headers]+rows)
            text=tab.getvalue()
        else:text=report
        plan=hub.prepare_file(cfg['root'],name,fmt,text)
        check(plan['scope']==cfg['rootChain'],files.CHANGED)
        hub.save_file(plan)
        paths.append(name)
        hub.event(app,pid,tr('Criar relatório', 'Create report'),name,undo=dict(op='export',root=cfg['root'],path=name,source=name,stamp=hub.stamp(cfg['root'],name)))
    active=dict(pid=pid,root=cfg['root'])
    for source,dest,name,info in copies:
        try:
            with files._directory(cfg['root'],[]) as (fd,chain):
                check(chain==cfg['rootChain'],files.CHANGED)
                try:files.os.stat(dest,dir_fd=fd,follow_symlinks=False)
                except FileNotFoundError:
                    hub.apply_local(app,active,ops.proposal(cfg['root'],ops.MANAGE,dict(operation='mkdir',path=dest)))
            proposal=ops.proposal(cfg['root'],ops.MANAGE,dict(operation='copy',path=source,destination=dest+'/'+name))
            check(proposal['private']['stamp']==info and proposal['private']['chain']==cfg['chain'],files.CHANGED)
            hub.apply_local(app,active,proposal)
            paths.append(dest+'/'+name)
        except (ValueError,OSError):
            paths.append(tr('Sem cópia · ', 'Copy skipped · ')+name+tr(' (destino existente ou acesso recusado)',
                                     ' (destination already exists or access denied)'))
    return ('\n'.join(paths)+'\n\n' if paths else '')+report


def completed(app,rid,cancel,data,error):
    if getattr(app,'flow_job',None)!=(rid,cancel):return
    app.flow_job=None
    if cancel.is_set() or app.db is None:return
    row=app.db.execute('SELECT * FROM orchard_rules WHERE id=?',(rid,)).fetchone()
    if not row:return
    pid,cfg=row['pid'],json.loads(row['spec'])
    report=tr('Sem novidades.', 'No updates.')
    with app.db:
        if not error:
            previous,rows,copies=data
            try:
                scope(app,pid,cfg)
                if rows:report=_output(app,pid,cfg,rows,copies)
            except (ValueError,OSError) as exc:error=str(exc) if isinstance(exc,ValueError) else tr('Erro ao criar o relatório.',
                                     'Could not create the report.')
        if error:
            report=tr('Falha · ', 'Failed · ')+error
            app.db.execute('UPDATE orchard_rules SET failures=failures+1, enabled=CASE WHEN failures>=2 THEN 0 ELSE enabled END WHERE id=?',(rid,))
            if row['failures']>=2:report+=tr(' · Pausa após três falhas.', ' · Paused after three failures.')
        else:
            app.db.execute('UPDATE orchard_rules SET previous=?,failures=0 WHERE id=?',(json.dumps(previous),rid))
        unread=int(bool(error or rows))
        app.db.execute('INSERT INTO orchard_jobs(rule,created,report,unread) VALUES(?,?,?,?)',(rid,now(),report[:24000],unread))
        app.db.execute('DELETE FROM orchard_jobs WHERE rule=? AND id NOT IN (SELECT id FROM orchard_jobs WHERE rule=? ORDER BY id DESC LIMIT 10)',(rid,rid))
        hub.event(app,pid,tr(*KINDS[cfg['kind']]),report.splitlines()[0],tr('Erro', 'Error') if error else tr('Concluída', 'Completed'))
    notify(app)
    if unread:app.notice_extension('flowNotice',message=tr('Há novidades em Ferramentas → Regras do projeto.',
                                     'Updates are available in Tools → Project rules.'))


def action(app,d):
    pid,op=d['pid'],d['action']
    app.get('projects',pid)
    if op=='flowReview':return preview(app,d)
    if op=='flowList':
        result=[]
        for row in app.db.execute('SELECT * FROM orchard_rules WHERE pid=? ORDER BY rowid DESC',(pid,)):
            cfg=json.loads(row['spec'])
            source=cfg.get('url') or cfg.get('query',{}).get('query') or '/'.join(cfg.get('source',[])) or '.'
            history=app.rows('SELECT created,report,unread FROM orchard_jobs WHERE rule=? ORDER BY id DESC',row['id'])
            result.append(dict(rid=row['id'],label=tr(*KINDS[cfg['kind']]),enabled=bool(row['enabled']),due=row['due'],
                source=source,format=cfg['format'],condition=cfg['condition'],organize=cfg['organize'],history=history,
                running=bool(getattr(app,'flow_job',None) and app.flow_job[0]==row['id'] and not app.flow_job[1].is_set())))
        return result
    rid=d['rid']
    row=app.db.execute('SELECT * FROM orchard_rules WHERE id=? AND pid=?',(rid,pid)).fetchone()
    check(row and d.get('confirmed') is True)
    if op=='flowRead':app.db.execute('UPDATE orchard_jobs SET unread=0 WHERE rule=?',(rid,))
    elif op=='flowRun':
        check(row['enabled'],tr('Cria uma nova autorização para retomar esta regra.',
                                'Grant permission again to resume this rule.'))
        check(not getattr(app,'flow_job',None) and not getattr(app,'setup_job',None),
              tr('Aguarda a conclusão da regra ou da instalação.', 'Wait for the current rule or setup to finish.'))
        _start(app,row,manual=True)
    else:
        stop(app,rid)
        if op=='flowRemove':app.db.execute('DELETE FROM orchard_rules WHERE id=?',(rid,))
        elif op=='flowPause':app.db.execute('UPDATE orchard_rules SET enabled=0 WHERE id=?',(rid,))
        hub.event(app,pid,tr('Revogar automatização', 'Revoke automation'),tr(*KINDS[json.loads(row['spec'])['kind']]))
        notify(app)
    return True
