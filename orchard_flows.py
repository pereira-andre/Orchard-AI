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
KINDS={'folder':'Resumir documentos','invoices':'Organizar faturas','news':'Pesquisar e comparar','site':'Ler página HTTPS','duplicates':'Identificar duplicados'}
EXTS={'md','txt','pdf','docx','xlsx','pptx','csv','rtf','odt'}
check=hub.check
now=lambda:int(time.time()*1000)


def preview(app,d):
    pid=d['pid']
    root=hub.folder(app,pid)
    config=dict(kind=d.get('kind'),schedule=d.get('schedule'),root=root,
                condition=routines._text(d.get('condition',''),100),format=d.get('format'))
    kind=config['kind']
    check(kind in KINDS and config['format'] in ('notice','pdf','md','xlsx'),'Escolhe uma tarefa e o resultado.')
    repeat=config['schedule']
    check(repeat in ('once','interval','daily','weekly'))
    if repeat=='interval':
        minutes=d.get('minutes')
        check(type(minutes) is int and 15<=minutes<=10080,'Usa um intervalo entre 15 e 10 080 minutos.')
        config.update(minutes=minutes)
    elif repeat!='once':
        at=d.get('at')
        check(type(at) is int and now()<at<253370764800000,'Indica uma data e hora futuras.')
        config.update(at=at,_local=datetime.fromtimestamp(at/1000).isoformat())
    when='Agora, uma vez.' if repeat=='once' else routines._when(config)
    config.update(organize=kind=='invoices' and d.get('organize') is True,onlyNew=d.get('onlyNew') is True)
    with files._directory(root,[]) as (_,chain):config['rootChain']=chain
    if kind in ('news','site'):
        query=routines._text(d.get('query'),400,True)
        if kind=='news':
            config['query']=websearch.prepare_search(query)
            access='Enviar apenas estes termos ao Bing e, se necessário, ao Naver. Comparar títulos, ligações e excertos.\n'+query
        else:
            config['url']=monitor.validate_url(query)
            access='Ler texto de uma página HTTPS pública, sem sessão nem redirecionamentos. O site recebe o IP.\n'+config['url']
    else:
        source=files._parts(d.get('path') or '.',True)
        with files._directory(root,source) as (_,chain):config['chain']=chain
        config['source']=source
        access=('Ler documentos diretamente nesta pasta, até 50 por execução e 20 MiB por ficheiro. '
                'Extensões permitidas · '+', '.join(sorted(EXTS))+'.\n'+str(Path(root).joinpath(*source)))
    extra='\nConter «'+config['condition']+'»' if config['condition'] else ''
    if config['onlyNew']:extra+='\nApenas novidades após a primeira leitura, que inclui os atuais.'
    extra+='\nGuardar registo no Orchard e avisar quando houver resultados.'
    if config['format']!='notice':
        extra+='\nCriar relatório '+config['format'].upper()+' na pasta do projeto, fora do cofre.\n'+root
    if config['organize']:
        extra+='\nCriar pastas Faturas-AAAA-MM e copiar faturas com datas reconhecidas na pasta do projeto. Preservar os originais. Sem substituir ficheiros.'
    return hub.review(app,pid,'flow',KINDS[kind]+'\n'+when+'\n'+access+extra,config,'Autorizar automatização?')


def scope(app,pid,cfg):
    root=hub.folder(app,pid)
    check(root==cfg['root'],files.CHANGED)
    with files._directory(root,[]) as (_,chain):check(cfg['rootChain']==chain,files.CHANGED)
    if 'source' in cfg:
        with files._directory(root,cfg['source']) as (_,chain):check(cfg['chain']==chain,files.CHANGED)


def activate(app,pid,cfg):
    scope(app,pid,cfg)
    check(app.db.execute('SELECT count(*) FROM orchard_rules').fetchone()[0]<24,'Limite de 24 automatizações.')
    rid=secrets.token_hex(16)
    app.db.execute("INSERT INTO orchard_rules VALUES(?,?,?,1,?,'{}',0)",(rid,pid,json.dumps(cfg),cfg.get('at',now())))
    hub.event(app,pid,'Autorização concedida',KINDS[cfg['kind']])
    return dict(message='Automatização autorizada.',rid=rid)


def _invoice(text):
    date=re.search(r'\b(\d{1,2})[./-](\d{1,2})[./-](20\d\d)\b',text)
    iso=re.search(r'\b(20\d\d)-(\d\d)-(\d\d)\b',text)
    try:
        stamp=(datetime(*map(int,date.groups()[::-1])) if date else datetime(*map(int,iso.groups())) if iso else None)
    except ValueError:stamp=None
    totals={v.replace(' ','').replace('.','') for v in re.findall(
        r'(?im)\btotal(?:\s+(?:a pagar|com iva|da fatura))?\s*[:=]?\s*(?:€\s*)?([0-9][0-9. ]*,\d\d)\s*(?:€|eur\b)',text)}
    amount=next(iter(totals)) if len(totals)==1 else 'Confirmar'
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
            state='Alterado' if key in previous and previous[key]!=digest else 'Igual' if key in previous else 'Novo'
            rows.append([state,key,files.select_context(text,condition,1050)])
        if kind=='news':
            rows.extend(['Saiu dos resultados',key,''] for key in previous if key not in values)
        return values,rows,copies
    seen={}
    volume=0
    with files._directory(cfg['root'],cfg['source']) as (fd,scope_):
        check(cfg['chain']==scope_,files.CHANGED)
        with files.os.scandir(fd) as directory:
            entries=[]
            for i,entry in enumerate(directory):
                check(i<4096,'Pasta demasiado grande. Escolhe uma subpasta.')
                name=entry.name
                if (not files._permitted(name) or name.startswith('Orchard-relatorio-') or files._kind(name) not in EXTS
                        or not entry.is_file(follow_symlinks=False)):continue
                info=entry.stat(follow_symlinks=False)
                if info.st_nlink!=1 or files._hidden(info) or not stat.S_ISREG(info.st_mode):continue
                entries.append(name)
        check(len(entries)<=50,'Escolhe uma pasta com até 50 documentos.')
        for name in sorted(entries):
            if cancel.is_set():raise ValueError('Cancelada.')
            raw,info=files._file(fd,name,files.MAX_INPUT)
            check(raw is not None,files.CHANGED)
            volume+=len(raw)
            check(volume<=100*1024**2,'O conjunto ultrapassa 100 MiB.')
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
                rows.append([name,'Ignorado','Conteúdo protegido, inválido ou sem texto legível.'])
                values.pop(name,None)
                continue
            if condition and condition not in text.casefold():continue
            if kind=='invoices':
                date,amount=_invoice(text)
                rows.append([name,date or 'Confirmar',amount])
                if date and cfg['organize'] and re.search(r'\b(?:fatura|factura|invoice|recibo)\b',text,re.I):
                    copies.append(('/'.join(cfg['source']+[name]),'Faturas-'+date[:7],name,info))
            else:
                lines=' '.join(files.select_context(text,condition or 'resumo total conclusão',740).split())
                rows.append([name,'Igual' if previous.get(name)==digest else 'Alterado' if name in previous else 'Novo',lines])
    return values,rows,copies


def _worker(inbox,rid,cfg,previous,cancel):
    try:reply=(_read(cfg,previous,cancel),None)
    except Exception as e:reply=(None,str(e)[:230] if isinstance(e,ValueError) else 'Não foi possível efetuar a leitura.')
    inbox.put(('flow',rid,cancel,*reply))


def stop(app,rid=None):
    job=getattr(app,'flow_job',None)
    if job and (not rid or job[0]==rid):job[1].set()


def project_changed(app,pid):
    for row in app.db.execute('SELECT id FROM orchard_rules WHERE pid=?',(pid,)):stop(app,row[0])
    app.db.execute('UPDATE orchard_rules SET enabled=0 WHERE pid=?',(pid,))


def tick(app):
    if getattr(app,'flow_job',None) or getattr(app,'setup_job',None):return
    row=app.db.execute('SELECT * FROM orchard_rules WHERE enabled=1 AND due<=? ORDER BY due LIMIT 1',(now(),)).fetchone()
    if not row:return
    cfg=json.loads(row['spec'])
    try:scope(app,row['pid'],cfg)
    except (OSError,ValueError):
        with app.db:
            project_changed(app,row['pid'])
            hub.event(app,row['pid'],'Automatização suspensa',files.CHANGED,'Pausada')
        return
    rid=row['id']
    cancel=threading.Event()
    following=routines._following(cfg,now())
    with app.db:app.db.execute('UPDATE orchard_rules SET due=?,enabled=? WHERE id=?',(following,int(bool(following)),rid))
    app.flow_job=(rid,cancel)
    threading.Thread(target=_worker,daemon=True,args=(app.inbox,rid,cfg,json.loads(row['previous']),cancel)).start()


def _output(app,pid,cfg,rows,copies):
    headers={'invoices':['Documento','Data','Total em EUR'],'duplicates':['Documento','Igual a','Tamanho'],
             'folder':['Documento','Estado','Excerto relevante']}.get(cfg['kind'],['Estado','Fonte','Texto'])
    report=KINDS[cfg['kind']]+' · '+datetime.now().strftime('%d/%m/%Y %H:%M')+'\n\n'+'\n\n'.join(' · '.join(r) for r in rows)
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
        hub.event(app,pid,'Criar relatório',name,undo=dict(op='export',root=cfg['root'],path=name,source=name,stamp=hub.stamp(cfg['root'],name)))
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
            paths.append('Sem cópia · '+name+' (destino existente ou acesso recusado)')
    return ('\n'.join(paths)+'\n\n' if paths else '')+report


def completed(app,rid,cancel,data,error):
    if getattr(app,'flow_job',None)!=(rid,cancel):return
    app.flow_job=None
    if cancel.is_set() or app.db is None:return
    row=app.db.execute('SELECT * FROM orchard_rules WHERE id=?',(rid,)).fetchone()
    if not row:return
    pid,cfg=row['pid'],json.loads(row['spec'])
    report='Sem novidades.'
    with app.db:
        if not error:
            previous,rows,copies=data
            try:
                scope(app,pid,cfg)
                if rows:report=_output(app,pid,cfg,rows,copies)
            except (ValueError,OSError) as exc:error=str(exc) if isinstance(exc,ValueError) else 'Erro ao criar o relatório.'
        if error:
            report='Falha · '+error
            app.db.execute('UPDATE orchard_rules SET failures=failures+1, enabled=CASE WHEN failures>=2 THEN 0 ELSE enabled END WHERE id=?',(rid,))
            if row['failures']>=2:report+=' · Pausa após três falhas.'
        else:
            app.db.execute('UPDATE orchard_rules SET previous=?,failures=0 WHERE id=?',(json.dumps(previous),rid))
        unread=int(bool(error or rows))
        app.db.execute('INSERT INTO orchard_jobs(rule,created,report,unread) VALUES(?,?,?,?)',(rid,now(),report[:24000],unread))
        app.db.execute('DELETE FROM orchard_jobs WHERE rule=? AND id NOT IN (SELECT id FROM orchard_jobs WHERE rule=? ORDER BY id DESC LIMIT 10)',(rid,rid))
        hub.event(app,pid,KINDS[cfg['kind']],report.splitlines()[0],'Erro' if error else 'Concluída')
    if unread:app.notice_extension('flowNotice',message='Há novidades em Ferramentas → Automatizações.')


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
            result.append(dict(rid=row['id'],label=KINDS[cfg['kind']],enabled=bool(row['enabled']),due=row['due'],
                source=source,format=cfg['format'],condition=cfg['condition'],organize=cfg['organize'],history=history,
                running=bool(getattr(app,'flow_job',None) and app.flow_job[0]==row['id'])))
        return result
    rid=d['rid']
    row=app.db.execute('SELECT * FROM orchard_rules WHERE id=? AND pid=?',(rid,pid)).fetchone()
    check(row and d.get('confirmed') is True)
    if op=='flowRead':app.db.execute('UPDATE orchard_jobs SET unread=0 WHERE rule=?',(rid,))
    elif op=='flowRun':
        check(row['enabled'],'Cria uma nova autorização para retomar esta regra.')
        app.db.execute('UPDATE orchard_rules SET due=? WHERE id=?',(now(),rid))
    else:
        stop(app,rid)
        if op=='flowRemove':app.db.execute('DELETE FROM orchard_rules WHERE id=?',(rid,))
        elif op=='flowPause':app.db.execute('UPDATE orchard_rules SET enabled=0 WHERE id=?',(rid,))
        hub.event(app,pid,'Revogar automatização',KINDS[json.loads(row['spec'])['kind']])
    return True
