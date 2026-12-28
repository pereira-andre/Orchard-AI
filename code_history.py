"""Lotes de código. Só se promovem propostas revistas cujos originais ainda coincidem."""
from orchard_language import tr
import base64
import hashlib
import json
import os
from pathlib import Path
import secrets
import time

import files


def checksum(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None


def _save(path, value):
    tmp = path.with_name('.'+secrets.token_hex(16))
    try:
        with tmp.open('x',encoding='utf-8') as out:
            os.fchmod(out.fileno(),0o600)
            json.dump(value,out,ensure_ascii=False)
            out.flush()
            os.fsync(out.fileno())
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def _records(base):
    directory=base/'CodeHistory'
    if directory.is_dir():
        yield from sorted(directory.glob('*.json'), reverse=True)


def _latest(base):
    path=next(_records(base),None)
    if path:
        return path,json.loads(path.read_text(encoding='utf-8'))
    return None,None


def previous(base):
    try:
        _,record=_latest(base)
        if record:
            paths=record['items']
            return '%s · %s · %s' % (record['when'],record['root'],', '.join(i['path'] for i in paths))
    except (ValueError, KeyError, TypeError, OSError):
        return ''
    return ''


def _check(root,item):
    parts=files._parts(item['path'])
    with files._directory(root,parts[:-1]) as (fd,chain):
        if chain!=item['chain']:
            raise ValueError(files.CHANGED)
        raw,stamp=files._file(fd,parts[-1],files.MAX_WRITE)
        h=checksum(raw)
        if h not in (item['original'],item['result']):
            raise ValueError(tr('O ficheiro ', "The file ")+item['path']+tr(' mudou depois da gravação. Mantive a tua versão.', " changed after it was saved. Your version was kept."))
        return h==item['result'], stamp


def _original(item):
    original=base64.b64decode(item['data'], validate=True)
    if checksum(original)!=item['original']:
        raise ValueError(tr('A cópia do original está danificada.', "The backup of the original is damaged."))
    return original


def _undo(root,item):
    changed,stamp=_check(root,item)
    if not changed:
        return
    parts=files._parts(item['path'])
    with files._directory(root,parts[:-1]) as (fd,chain):
        name=parts[-1]
        if chain!=item['chain'] or files._stamp(os.stat(name,dir_fd=fd,follow_symlinks=False))!=stamp:
            raise ValueError(files.CHANGED)
        if item['original'] is None:
            os.unlink(name,dir_fd=fd)
            return
        original=_original(item)
        tmp='.orchard-'+secrets.token_hex(16)
        files._create(fd,tmp,original,item['mode'])
        try:
            if files._stamp(os.stat(name,dir_fd=fd,follow_symlinks=False))!=stamp:
                raise ValueError(files.CHANGED)
            os.replace(tmp,name,src_dir_fd=fd,dst_dir_fd=fd)
        finally:
            try:
                os.unlink(tmp,dir_fd=fd)
            except FileNotFoundError:
                pass


def restore(base):
    path,record=_latest(base)
    if not record:
        raise ValueError(tr('Não há alterações de código para repor.', "No code changes to restore."))
    root=record['root']
    for item in record['items']:
        _check(root,item)
        if item['original'] is not None:
            _original(item)
    for item in reversed(record['items']):
        _undo(root,item)
    path.unlink()
    return tr('Reposto o código anterior em ', "Restored previous code in ")+root+tr('. A app instalada mantém-se.', ". The installed app remains unchanged.")


def apply(base,root,proposals):
    """Um diário durável precede a primeira substituição. A reposição é idempotente."""
    if not proposals:
        raise ValueError(tr('Não há alterações para guardar.', "No changes to save."))
    items=[]
    for p in proposals:
        if files.prepare_write(root,p)!=p:
            raise ValueError(files.CHANGED)
        parts=files._parts(p['path'])
        with files._directory(root,parts[:-1]) as (fd,chain):
            data,stamp=files._file(fd,parts[-1],files.MAX_WRITE)
            if chain!=p['chain'] or stamp!=p['stamp'] or checksum(data)!=p['original']:
                raise ValueError(files.CHANGED)
        items.append(dict(path=p['path'],chain=chain,original=p['original'],result=p['result'],
                          mode=stamp[2]&0o777 if stamp else 0o600,
                          data=base64.b64encode(data or b'').decode('ascii')))
    directory=base/'CodeHistory'
    directory.mkdir(mode=0o700,parents=True,exist_ok=True)
    path=directory/(str(time.time_ns())+'-'+secrets.token_hex(8)+'.json')
    _save(path,dict(root=str(root),items=items,when=time.strftime('%d/%m/%Y %H:%M')))
    done=[]
    try:
        for p,item in zip(proposals,items):
            files.apply_write(root,p)
            done.append(item)
    except Exception as exc:
        try:
            for item in reversed(done):
                _undo(root,item)
            path.unlink()
        except Exception:
            raise ValueError(tr('Gravação interrompida. Revê o projeto e usa Repor código nas definições. ', "Saving was interrupted. Check the project and use Restore code in Settings. ")+str(path)) from exc
        raise
    for earlier in list(_records(base))[10:]:
        try:
            earlier.unlink()
        except OSError:
            pass
