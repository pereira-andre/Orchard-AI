"""Centro de ferramentas. As revisões expiram, pertencem a um projeto e têm uso único."""
import base64
import hashlib
import json
import os
from pathlib import Path
import secrets
import stat
import time

import files
import operations as ops
import orchard_docs
import recycle

from orchard_language import tr

SCHEMA="""
CREATE TABLE IF NOT EXISTS orchard_events(
 id INTEGER PRIMARY KEY, pid TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
 created INTEGER NOT NULL, label TEXT NOT NULL, detail TEXT NOT NULL, state TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS orchard_undo(
 event INTEGER PRIMARY KEY REFERENCES orchard_events(id) ON DELETE CASCADE, data TEXT NOT NULL);
"""
ACTIONS={'hubList','hubReview','hubApply','hubDiscard','hubSearch','hubClear'}


def check(condition,text=None):
    if not condition:
        raise ValueError(text if text is not None else tr('Revê a proposta antes de continuar.', 'Review the proposal before continuing.'))


def event(app,pid,label,detail='',state=None,undo=None):
    if state is None:state=tr('Concluída', 'Completed')
    db=app.db
    ident=db.execute('INSERT INTO orchard_events(pid,created,label,detail,state) VALUES(?,?,?,?,?)',
        (pid,int(time.time()*1000),label,str(detail)[:340],state)).lastrowid
    db.execute('DELETE FROM orchard_events WHERE id NOT IN (SELECT id FROM orchard_events ORDER BY id DESC LIMIT 200)')
    if undo:
        db.execute('INSERT INTO orchard_undo VALUES(?,?)',(ident,json.dumps(undo,ensure_ascii=False)))
        db.execute('DELETE FROM orchard_undo WHERE event NOT IN (SELECT event FROM orchard_undo ORDER BY event DESC LIMIT 20)')
    return ident


def folder(app,pid):
    root=app.get('projects',pid)['folder']
    check(root and os.path.realpath(root)==root,tr('Associa uma pasta local ao projeto.', 'Link a local folder to the project.'))
    return root


def stamp(root,path):
    parts=files._parts(path)
    with files._directory(root,parts[:-1]) as (fd,scope):
        info=files.os.stat(parts[-1],dir_fd=fd,follow_symlinks=False)
        check(not files._hidden(info) and not stat.S_ISLNK(info.st_mode),files.CHANGED)
        return [scope,files._stamp(info)]


def before_write(root,proposal):
    if proposal['name']!=ops.WRITE or not proposal['view']['exists']:return None
    parts=files._parts(proposal['view']['path'])
    with files._directory(root,parts[:-1]) as (fd,scope):
        data,info=files._file(fd,parts[-1],files.MAX_WRITE)
        check(info==proposal['private']['stamp'] and scope==proposal['private']['chain'],files.CHANGED)
        return data


def apply_local(app,active,proposal):
    root,view=active['root'],proposal['view']
    previous=before_write(root,proposal)
    result=ops.apply_local(root,proposal)
    op=view.get('operation',proposal['name'])
    source=view['path']
    target=view.get('destination') or source
    detail=source if target==source else source+' → '+target
    undo=None
    if op!=ops.TRASH:
        try:
            undo=dict(op=op,root=root,source=source,path=target,stamp=stamp(root,target))
            if previous is not None:
                # A via de reposição do editor usa UTF-8 e guarda uma cópia antes da troca.
                old=previous.decode('utf-8-sig')
                if not old.strip() or len(previous)>100000:undo=None
                else:
                    reverse=files.prepare_write(root,dict(path=source,content=old))
                    if reverse['result']!=hashlib.sha256(previous).hexdigest():undo=None
                    else:undo.update(old=old,digest=proposal['private']['result'])
        except (ValueError,OSError,UnicodeError):undo=None
    event(app,active['pid'],ops.action_labels()[op],detail,undo=undo)
    return result


def undo_plan(app,pid,ident):
    row=app.db.execute('''SELECT u.data FROM orchard_undo u JOIN orchard_events e ON u.event=e.id
                         WHERE e.pid=? AND e.id=?''',(pid,ident)).fetchone()
    check(row,tr('Esta ação já não pode ser desfeita.', 'This action can no longer be undone.'))
    data=json.loads(row[0])
    root=folder(app,pid)
    dest=data['path']
    check(root==data['root'] and stamp(root,dest)==data['stamp'],files.CHANGED)
    if 'old' in data:
        plan=files.prepare_write(root,dict(path=dest,content=data['old']))
        check(plan['original']==data['digest'],files.CHANGED)
        title=tr('Repor a versão anterior de ', 'Restore the previous version of ')+dest
    elif data['op']=='move':
        plan=recycle.prepare_manage(root,'move',dest,data['source'])
        title=tr('Mover ', 'Move ')+dest+tr(' para ', ' to ')+data['source']
    elif data['op']=='mkdir':
        plan=None
        title=tr('Remover a pasta vazia ', 'Remove the empty folder ')+dest
    else:
        plan=recycle.prepare_trash(root,dest)
        title=tr('Mover para o Lixo · ', 'Move to Trash · ')+dest
    return title,data,plan


def undo(app,pid,ident):
    title,data,plan=undo_plan(app,pid,ident)
    if 'old' in data:files.apply_write(data['root'],plan)
    elif data['op']=='move':recycle.apply_manage(plan)
    elif data['op']=='mkdir':
        parts=files._parts(data['path'])
        with files._directory(data['root'],parts[:-1]) as (fd,scope):
            info=files.os.stat(parts[-1],dir_fd=fd,follow_symlinks=False)
            check(data['stamp']==[scope,files._stamp(info)] and stat.S_ISDIR(info.st_mode),files.CHANGED)
            if os.name=='nt':os.rmdir(fd/parts[-1])
            else:os.rmdir(parts[-1],dir_fd=fd)
    else:recycle.apply_trash(plan)
    app.db.execute('DELETE FROM orchard_undo WHERE event=?',(ident,))
    app.db.execute("UPDATE orchard_events SET state=? WHERE id=?",(tr('Desfeita','Undone'),ident))
    event(app,pid,tr('Desfazer', 'Undo'),title)


def prepare_file(root,name,fmt,text):
    parts=files._parts(name)
    check(len(parts)==1 and len(name)<=144 and name.lower().endswith('.'+fmt),tr('Escolhe um nome simples com a extensão correta.',
                                     'Choose a simple file name with the correct extension.'))
    check(not files.CREDENTIAL.search(text),tr('Retira as credenciais antes de exportar.',
                                     'Remove credentials before exporting.'))
    data=orchard_docs.export(fmt,text)
    with files._directory(root,[]) as (fd,scope):
        recycle._vacant(fd,name)
        return dict(root=root,name=name,scope=scope,data=data)


def save_file(plan):
    with files._directory(plan['root'],[]) as (fd,scope):
        check(plan['scope']==scope,files.CHANGED)
        recycle._vacant(fd,plan['name'])
        files._create(fd,plan['name'],plan['data'])


def review(app,pid,kind,detail,payload,title):
    token=secrets.token_urlsafe(24)
    app.hub_pending=(token,time.monotonic()+180,pid,kind,payload)
    return dict(token=token,title=title,detail=detail)


def take(app,d):
    pending=getattr(app,'hub_pending',None)
    app.hub_pending=None
    check(pending and pending[0]==d.get('token') and pending[1]>time.monotonic() and pending[2]==d.get('pid'),
          tr('A autorização expirou ou já foi utilizada. Revê novamente a proposta.',
             'Permission expired or was already used. Review the proposal again.'))
    check(d.get('confirmed') is True)
    return pending[3:]


def action(app,d):
    op,pid=d['action'],d.get('pid')
    app.get('projects',pid)
    if op=='hubList':
        return app.rows('''SELECT e.*,u.event IS NOT NULL AS reversible FROM orchard_events e
            LEFT JOIN orchard_undo u ON u.event=e.id WHERE pid=? ORDER BY e.id DESC LIMIT 200''',pid)
    if op=='hubSearch':
        term=d.get('term')
        check(isinstance(term,str) and 2<=len(term.strip())<=120,tr('Indica pelo menos duas letras.',
                                     'Enter at least two letters.'))
        # Sem replicar o conteúdo dos anexos num índice fora do cofre.
        rows=app.db.execute('''SELECT c.id,c.title,t.id AS mid,d.name,d.content FROM docs d
          JOIN turns t ON t.id=d.mid JOIN chats c ON c.id=t.cid WHERE c.pid=? ORDER BY t.rowid DESC''',(pid,))
        matches=[]
        for row in rows:
            pos=row['content'].casefold().find(term.casefold())
            if pos<0 and term.casefold() not in row['name'].casefold():continue
            matches.append(dict(cid=row['id'],title=row['title'],mid=row['mid'],name=row['name'],
                                text=row['content'][max(0,pos-60):pos+170]))
            if len(matches)==30:break
        return matches
    if op=='hubClear':
        check(d.get('confirmed') is True)
        app.db.execute('DELETE FROM orchard_events WHERE pid=?',(pid,))
        return True
    if op=='hubDiscard':
        app.hub_pending=None
        return True
    if op=='hubReview':
        if d.get('kind')=='undo':
            title,data,plan=undo_plan(app,pid,d.get('event'))
            return review(app,pid,'undo',data['root']+'\n'+title+'\n'+(plan or {}).get('diff',''),d['event'],tr('Desfazer operação?',
                                     'Undo operation?'))
        fmt=d.get('format')
        check(fmt in orchard_docs.FORMATS)
        if d.get('choose') is True:
            name,text=d['name'],d.get('text','')
            check(len(files._parts(name))==1 and len(name)<=144 and name.lower().endswith('.'+fmt),tr('Confirma o nome e a extensão do ficheiro.',
                                     'Check the file name and extension.'))
            check(not files.CREDENTIAL.search(text),tr('Retira as credenciais antes de exportar.',
                                     'Remove credentials before exporting.'))
            data=orchard_docs.export(fmt,text)
            details=name+' · '+str(len(data))+tr(' bytes. Escolhe o destino na janela do sistema. Sem reversão automática.',
                                     ' bytes. Choose the destination in the system dialog. No automatic undo.')
            if fmt in ('html','svg'):details+=tr(' Revê o código antes de o abrir noutro programa.',
                                     ' Review the code before opening it in another application.')
            return review(app,pid,'choose',details,dict(choose=True,name=name,bytes=base64.b64encode(data).decode('ascii')),tr('Exportar o documento?',
                                     'Export document?'))
        root=folder(app,pid)
        item=prepare_file(root,d['name'],fmt,d.get('text',''))
        detail=str(Path(root)/item['name'])+'\n'+str(len(item['data']))+tr(' bytes · Criar sem substituir ficheiros.',
                                     ' bytes · Create without overwriting files.')
        if fmt in ('html','svg'):detail+=tr('\nRevê o código antes de o abrir noutro programa. Pode conter conteúdo ativo.',
                                     '\nReview the code before opening it in another application. It may contain active content.')
        return review(app,pid,'export',detail,item,tr('Guardar o documento?', 'Save document?'))
    kind,plan=take(app,d)
    if kind=='undo':
        undo(app,pid,plan)
        return dict(message=tr('Operação desfeita.', 'Operation undone.'))
    if kind=='choose':
        event(app,pid,tr('Exportar pelo sistema', 'Export with system dialog'),plan['name'],tr('Autorizada', 'Allowed'))
        return plan
    if kind=='flow':
        import orchard_flows
        return orchard_flows.activate(app,pid,plan)
    check(kind=='export' and folder(app,pid)==plan['root'])
    save_file(plan)
    name=plan['name']
    event(app,pid,tr('Guardar documento', 'Save document'),name,undo=dict(op='export',root=plan['root'],source=name,path=name,stamp=stamp(plan['root'],name)))
    return dict(message=tr('Guardado · ', 'Saved · ')+name)
