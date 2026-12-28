"""Galeria local. O PNG completo só sai do SQLite quando a pessoa o abre."""
import base64
import binascii
import json
import struct
import time
import uuid

import files
from orchard_language import english, tr


SCHEMA = """
CREATE TABLE IF NOT EXISTS generated_art(
    id TEXT PRIMARY KEY REFERENCES turns(id) ON DELETE CASCADE,
    request_id TEXT NOT NULL REFERENCES turns(id) ON DELETE CASCADE,
    image BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS generated_requests ON generated_art(request_id);
"""
MAX_PNG = 6 * 1024 * 1024
MAX_JPEG = 96 * 1024


def _bytes(value, limit):
    if not isinstance(value, str) or not value or len(value) > ((limit + 2) // 3) * 4:
        raise ValueError(tr('Imagem em falta ou demasiado grande.', 'Image missing or too large.'))
    try:
        data = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error):
        raise ValueError(tr('A imagem está incompleta.', 'Incomplete image.')) from None
    if len(data) > limit:
        raise ValueError(tr('A imagem ultrapassa o limite permitido.', 'This image exceeds the size limit.'))
    return data


def _text(value, limit):
    if (not isinstance(value, str) or not value.strip() or len(value) > limit
            or files.CONTROL.search(value) or files.UNSAFE_CONTENT.search(value)):
        raise ValueError((f'Enter valid text up to {limit} characters.' if english() else f'Indica um texto válido com até {limit} caracteres.'))
    return value.strip()


def _add(app, request):
    pid, cid = request['pid'], request.get('cid')
    app.get('projects', pid)
    if cid is not None and app.get('chats', cid)['pid'] != pid:
        raise ValueError(tr('Conversa de outro projeto.', 'This chat belongs to another project.'))
    prompt = _text(request.get('prompt'), 2400)
    style = _text(request.get('style'), 100)
    width, height = request.get('width'), request.get('height')
    image = _bytes(request.get('image'), MAX_PNG)
    if (not all(type(n) is int and 0 < n <= 4096 for n in (width, height))
            or len(image) < 57 or not image.startswith(b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR')
            or struct.unpack_from('>II', image, 16) != (width, height)
            or not image.endswith(b'\0\0\0\0IEND\xaeB\x60\x82')):
        raise ValueError(tr('O PNG ou as dimensões da imagem são inválidos.', 'Invalid PNG or image dimensions.'))
    thumb = _bytes(request.get('thumb'), MAX_JPEG)
    if len(thumb) < 32 or not thumb.startswith(b'\xff\xd8\xff') or not thumb.endswith(b'\xff\xd9'):
        raise ValueError(tr('A miniatura JPEG é inválida.', 'Invalid JPEG thumbnail.'))

    # Os dois turnos e o PNG são gravados na transação do pedido, como uma unidade.
    db = app.db
    stamp = int(time.time() * 1000)
    if cid is None:
        cid = uuid.uuid4().hex
        title = ' '.join(prompt.split())[:68]
        db.execute('INSERT INTO chats VALUES(?,?,?,?)', (cid, pid, title, stamp))
    else:
        db.execute('UPDATE chats SET updated=? WHERE id=?', (stamp, cid))
    rid, mid = uuid.uuid4().hex, uuid.uuid4().hex
    art = dict(id=mid, style=style, width=width, height=height, thumb=request['thumb'])
    # written impede que Repetir apague a imagem nas versões que precedem a galeria.
    meta = json.dumps(dict(written=True, art=art), ensure_ascii=False)
    db.executemany('INSERT INTO turns VALUES(?,?,?,?,?)', [
        (rid, cid, 'user', prompt, '{}'),
        (mid, cid, 'assistant', tr('Imagem criada.', 'Image created.'), meta)
    ])
    db.execute('INSERT INTO generated_art VALUES(?,?,?)', (mid, rid, image))
    return dict(state=app.snapshot(), cid=cid, turns=app.turns(cid))


def _gallery(db, offset, limit):
    if type(offset) is not int or offset < 0 or offset > 2147483647 or type(limit) is not int or not 1 <= limit <= 30:
        raise ValueError(tr('Página da galeria inválida.', 'Invalid gallery page.'))
    rows = db.execute("""
        SELECT t.cid, c.pid, m.text AS prompt, t.meta
        FROM generated_art a
        JOIN turns t ON t.id=a.id
        JOIN turns m ON m.id=a.request_id
        JOIN chats c ON c.id=t.cid
        ORDER BY a.rowid DESC LIMIT ? OFFSET ?
    """, (limit, offset))
    return [dict(json.loads(row['meta'])['art'], cid=row['cid'], pid=row['pid'], prompt=row['prompt'])
            for row in rows]


def action(app, request):
    op = request['action']
    if op == 'gallery':
        return _gallery(app.db, request.get('offset', 0), request.get('limit', 24))
    if op == 'addArt':
        if app.active:
            raise ValueError(tr('Termina primeiro a resposta.', 'Finish the reply first.'))
        return _add(app, request)
    art_id = request['artId']
    if op == 'art':
        row = app.db.execute('SELECT image FROM generated_art WHERE id=?', (art_id,)).fetchone()
        if not row:
            raise ValueError(tr('A imagem já não está disponível.', 'Image no longer available.'))
        return dict(image=base64.b64encode(row['image']).decode('ascii'))
    if op != 'deleteArt':
        raise ValueError(tr('Pedido de galeria desconhecido.', 'Unknown gallery request.'))
    turn = app.get('turns', art_id)
    if app.active and app.active['cid'] == turn['cid']:
        raise ValueError(tr('Termina primeiro a resposta.', 'Finish the reply first.'))
    meta = json.loads(turn['meta'])
    if not meta.pop('art', None) or not app.db.execute('DELETE FROM generated_art WHERE id=?', (art_id,)).rowcount:
        raise ValueError(tr('A imagem já não está disponível.', 'Image no longer available.'))
    meta['artDeleted'] = True
    app.db.execute('UPDATE turns SET text=?,meta=? WHERE id=?',
                   (tr('Imagem removida da galeria.', 'Image removed from the gallery.'), json.dumps(meta, ensure_ascii=False), art_id))
    return app.snapshot()
