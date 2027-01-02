"""Biblioteca por projeto. Passagens, índice e metadados no mesmo SQLite do cofre."""
from collections import Counter, defaultdict
from hashlib import sha256
import math
import re
import time
import unicodedata
import uuid
import zlib

import files

from orchard_language import tr

SCHEMA = """
CREATE TABLE IF NOT EXISTS shelf_books(
    id TEXT PRIMARY KEY, pid TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    name TEXT NOT NULL, name_key TEXT NOT NULL, digest BLOB NOT NULL,
    chars INTEGER NOT NULL, parts INTEGER NOT NULL, pages INTEGER NOT NULL,
    ocr INTEGER NOT NULL, enabled INTEGER NOT NULL, added INTEGER NOT NULL,
    terms BLOB NOT NULL, UNIQUE(pid,name_key), UNIQUE(pid,digest)
);
CREATE TABLE IF NOT EXISTS shelf_parts(
    book TEXT NOT NULL REFERENCES shelf_books(id) ON DELETE CASCADE,
    part INTEGER NOT NULL, page INTEGER NOT NULL, ocr INTEGER NOT NULL, text TEXT NOT NULL,
    PRIMARY KEY(book,part)
) WITHOUT ROWID;
"""
MAX_BOOKS = 128
MAX_CHARS = 8_000_000
PART_SIZE = 1050
MAX_PARTS = 2048
MAX_INDEX = 8 * 1024**2
_IMAGES = set("png jpg jpeg jpe gif webp heic heif tiff tif bmp avif ico icns".split())
RESULTS = 30
_FIELDS = 'id,name,chars,parts,pages,ocr,enabled,added'
_MISSING = ('O documento não está disponível nesta biblioteca.', 'This document is unavailable in this library.')
_ACCENTS = re.compile(r'[\u0300-\u036f]')
_WORD = re.compile(r'[^\W_]+')
_PAGE = re.compile(r'\b(?:pag(?:ina|\.)?|page)\s+(\d{1,3})\b')
_STOP = files.STOP | set("""
a o e i u ou eu nos vos ele ela eles elas estes estas seus suas meus minhas nosso
nossa teus tua disso neste nesta desse desta daquele deste pelos pelas pelo pela
sao foi ser estou estao ate entre te lhe usa usar dizer dizeres podes pode podia
favor sff ajuda ajudar ajudares saber sabes mostrar mostra le ler responde indica diga
procura procurar encontra encontrar consulte consulta consultar compara comparar
comparacao sintetiza resumir documentos ficheiros biblioteca textos projecto projeto
fontes fonte passagem pagina paginas so mesmo sim ola obrigado obrigada quando quanto
quantos quanta quantas daqui ja hoje tenho contem ver dar preciso segundo tambem aqueles
apresentar apresenta partir forma alguma algum algo with show tell give which does
from find compare documents about are when many pdf docx xlsx txt pptx
""".split())


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _fold(text):
    return _ACCENTS.sub('', unicodedata.normalize('NFD', text.casefold()))


def _words(text, *, literal=False):
    # Flexões comuns, sem truncar números, siglas ou identificadores.
    for term in _WORD.findall(_fold(text)):
        if (not literal and term in _STOP) or len(term) > 80:
            continue
        if term.isalpha() and term.endswith('s') and len(term) >= 4:
            if term.endswith(('oes','aes')):
                term = term[:-3] + 'ao'
            elif term.endswith(('ais','eis')) and len(term) >= 6:
                term = term[:-2] + 'l'
            elif term.endswith(('res','zes','ses')) and len(term) >= 5:
                term = term[:-2]
            elif term.endswith(('as','os','es')):
                term = term[:-1]
        yield term


def _split(text):
    """Manter a ordem e os caracteres do original. Nunca misturar páginas."""
    start = 0
    while start < len(text):
        end = min(start + PART_SIZE, len(text))
        if end < len(text):
            for boundary in ('\n\n','\n','. ',' '):
                pos = text.rfind(boundary, start + PART_SIZE // 2, end)
                if pos != -1:
                    end = pos + len(boundary)
                    break
        section = text[start:end]
        if section.strip():
            yield section
        start = end


def _index(chunks):
    # Uma lista invertida por documento. Cada linha contém um termo, a tabulação
    # e as ocorrências por passagem. Fica comprimida e é eliminada com o documento.
    entries = defaultdict(list)
    for part, (_, _, text) in enumerate(chunks, 1):
        for word, count in Counter(_words(text,literal=True)).items():
            entries[word].append(f'{part}:{count}')
    lines = (word + '\t' + ','.join(entries[word]) for word in sorted(entries))
    raw = ('\n' + '\n'.join(lines) + '\n').encode()
    _check(len(raw) <= MAX_INDEX,tr('O índice é demasiado grande. Divide o documento em partes.',
                                    'The index is too large. Split the document into parts.'))
    packed = zlib.compress(raw)
    _check(len(packed) <= MAX_INDEX,tr('O índice é demasiado grande.', 'The index is too large.'))
    return packed


def _expand(packed):
    message = tr('O índice está danificado. Remove e volta a adicionar o documento.',
                 'This index is damaged. Remove and add the document again.')
    _check(len(packed) <= MAX_INDEX,message)
    inflater = zlib.decompressobj()
    try:
        index = inflater.decompress(packed,MAX_INDEX+1)
    except zlib.error:
        raise ValueError(message) from None
    _check(inflater.eof and len(index) <= MAX_INDEX,message)
    return index


def _occurrences(index, word):
    token = b'\n' + word.encode() + b'\t'
    start = index.find(token)
    if start >= 0:
        start += len(token)
        for pair in index[start:index.index(b'\n',start)].split(b','):
            part, count = pair.split(b':')
            yield int(part), int(count)


def _project(db, pid):
    _check(isinstance(pid,str) and db.execute('SELECT 1 FROM projects WHERE id=?',(pid,)).fetchone(),
           tr('Escolhe um projeto disponível.', 'Choose an available project.'))


def _book(db,pid,book):
    _check(isinstance(book,str), tr(*_MISSING))
    row = db.execute(f'SELECT {_FIELDS} FROM shelf_books WHERE pid=? AND id=?',(pid,book)).fetchone()
    _check(row, tr(*_MISSING))
    return dict(dict(row), ocr=bool(row['ocr']), enabled=bool(row['enabled']))


def _list(db,pid):
    rows = db.execute(f'SELECT {_FIELDS} FROM shelf_books WHERE pid=? ORDER BY added DESC,rowid DESC',(pid,))
    items = [dict(dict(row),ocr=bool(row['ocr']),enabled=bool(row['enabled'])) for row in rows]
    return dict(items=items, chars=sum(b['chars'] for b in items),maxBooks=MAX_BOOKS,maxChars=MAX_CHARS)


def add(db, pid, name, pages):
    """Recebe só o nome e as páginas já extraídas pelo leitor local."""
    _project(db,pid)
    _check(isinstance(name,str) and 0 < len(name) <= 255 and name.strip() == name
           and files._permitted(name) and not files.CREDENTIAL.search(name),
           tr('Escolhe um documento visível sem credenciais nem caminhos no nome.',
              'Choose a visible document without credentials or paths in its name.'))
    kind = files._kind(name)
    _check(kind in files.READABLE or kind in _IMAGES,tr('O formato do ficheiro não é suportado.', 'Unsupported file format.'))
    _check(isinstance(pages,list) and 0 < len(pages) <= 600,tr('Documento sem páginas legíveis ou demasiado longo.',
                                     'The document has no readable pages or is too long.'))
    chunks = []
    chars = numbered = last = 0
    digest = sha256()
    for entry in pages:
        _check(isinstance(entry,dict),tr('Página inválida.', 'Invalid page.'))
        page, text, ocr = entry.get('page'), entry.get('text'), entry.get('ocr')
        _check(type(page) is int and (page == 0 and len(pages) == 1 or
               kind == 'pdf' and last < page <= 600),tr('Paginação inválida.', 'Invalid page numbering.'))
        last = page
        _check(isinstance(text,str) and type(ocr) is bool,tr('Texto ou indicação de OCR inválidos.',
                                     'Invalid text or OCR flag.'))
        _check(kind not in _IMAGES or ocr,tr('É preciso reconhecer o texto da imagem.',
                                     'Text recognition is required for this image.'))
        chars += len(text)
        _check(chars <= files.MAX_TEXT,files.TOO_LONG)
        _check(not (files.CONTROL.search(text) or files.CREDENTIAL.search(text) or
                    files.UNSAFE_CONTENT.search(text)), tr('O documento parece conter credenciais ou texto inseguro.',
                                     'The document appears to contain credentials or unsafe text.'))
        if not text.strip():
            continue
        numbered += int(page > 0)
        digest.update(unicodedata.normalize('NFC',text.strip()).encode())
        digest.update(b'\x00')
        chunks.extend((page,int(ocr),value) for value in _split(text))
    _check(len(chunks)<=MAX_PARTS,tr('Demasiadas passagens. Divide o documento em partes.',
                                     'Too many passages. Split the document into parts.'))
    _check(chunks,tr('O documento não tem texto legível.', 'The document has no readable text.'))
    key = unicodedata.normalize('NFC',name.casefold())
    fingerprint = digest.digest()
    _check(not db.execute('SELECT 1 FROM shelf_books WHERE pid=? AND digest=?',(pid,fingerprint)).fetchone(),
           tr('Este conteúdo já existe na biblioteca do projeto.', 'This content is already in the project library.'))
    _check(not db.execute('SELECT 1 FROM shelf_books WHERE pid=? AND name_key=?',(pid,key)).fetchone(),
           tr('Já existe um documento com este nome. Muda o nome da nova versão ou remove a anterior.',
              'A document with this name already exists. Rename the new version or remove the previous one.'))
    current = _list(db,pid)
    _check(len(current['items']) < MAX_BOOKS, tr(f'A biblioteca admite até {MAX_BOOKS} documentos por projeto.',
                                     f'The library allows up to {MAX_BOOKS} documents per project.'))
    _check(current['chars'] + chars <= MAX_CHARS, tr('A biblioteca admite até 8 milhões de caracteres por projeto.',
                                     'The library allows up to 8 million characters per project.'))
    book = uuid.uuid4().hex
    db.execute('''INSERT INTO shelf_books(id,pid,name,name_key,digest,chars,parts,pages,ocr,enabled,added,terms)
                  VALUES(?,?,?,?,?,?,?,?,?,1,?,?)''',
               (book,pid,name,key,fingerprint,chars,len(chunks),numbered,
                int(any(chunk[1] for chunk in chunks)),int(time.time()*1000),_index(chunks)))
    db.executemany('INSERT INTO shelf_parts(book,part,page,ocr,text) VALUES(?,?,?,?,?)',
                   ((book,i,*chunk) for i,chunk in enumerate(chunks,1)))
    return _book(db,pid,book)


def _read(db,pid,book,part):
    _check(isinstance(book,str) and type(part) is int and 1 <= part <= MAX_PARTS,tr('Passagem inválida.', 'Invalid passage.'))
    row = db.execute('''SELECT p.book,b.name,p.part,b.parts,p.page,p.ocr,p.text
                        FROM shelf_parts p JOIN shelf_books b ON b.id=p.book
                        WHERE b.pid=? AND p.book=? AND p.part=?''',(pid,book,part)).fetchone()
    _check(row,tr('A passagem não está disponível nesta biblioteca.', 'This passage is unavailable in this library.'))
    return dict(dict(row),ocr=bool(row['ocr']))


def action(db,d):
    op, pid, book = d.get('action'), d.get('pid'), d.get('book')
    _project(db,pid)
    if op == 'shelfRead':
        return _read(db,pid,book,d.get('part'))
    if op == 'shelfSearch':
        query = d.get('query')
        _check(isinstance(query,str) and len(query)<=250, tr('Pesquisa com até 250 caracteres.',
                                     'Search using up to 250 characters.'))
        return _search(db,pid,query,manual=True)
    if op == 'shelfToggle':
        _book(db,pid,book)
        enabled = d.get('enabled')
        _check(type(enabled) is bool,tr('Escolhe se queres usar o documento nas conversas.',
                                     'Choose whether to use the document in chats.'))
        db.execute('UPDATE shelf_books SET enabled=? WHERE pid=? AND id=?',(int(enabled),pid,book))
    elif op == 'shelfDelete':
        _book(db,pid,book)
        db.execute('DELETE FROM shelf_books WHERE pid=? AND id=?',(pid,book))
    elif op != 'shelfList':
        raise ValueError(tr('Operação da biblioteca desconhecida.', 'Unknown library operation.'))
    return _list(db,pid)


def counts(db):
    return dict(db.execute('''SELECT pid,sum(enabled) FROM shelf_books GROUP BY pid'''))


def _sample(count):
    # Para uma pergunta genérica sobre um documento explicitamente selecionado.
    return sorted({round(1 + i*(count-1)/3) for i in range(4)})


def _search(db,pid,query,*,book=None,manual=False,limit=4):
    """Ranking de termos raros, proximidade e correspondência ao nome do ficheiro."""
    folded = _fold(query[:4000]).strip()
    if not folded and not book:
        return []
    if book:
        requested = _PAGE.findall(folded)
        if len(requested) == 1:
            # Só as páginas reais medidas pelo leitor de PDF podem servir de destino.
            ids = db.execute('''SELECT part FROM shelf_parts WHERE book=? AND page=? AND page>0
                                ORDER BY part''',(book,int(requested[0]))).fetchall()
            return [_read(db,pid,book,ids[i-1][0]) for i in _sample(len(ids))] if ids else []
    words = list(dict.fromkeys(_words(folded,literal=manual)))[:24]
    terms = set(words)
    counts_by_part = {}
    frequency = Counter()
    names = {}
    total = 0
    sql = 'SELECT id,name,parts,terms FROM shelf_books WHERE pid=?'
    args = [pid]
    if book:
        sql += ' AND id=?'
        args.append(book)
    if not manual:
        sql += ' AND enabled=1'
    for row in db.execute(sql+' ORDER BY added DESC,rowid DESC',args):
        bid, name, size, packed = row
        total += size
        stem = name.rsplit('.',1)[0]
        title = terms.intersection(_words(stem,literal=manual))
        exact = bool(folded and (_fold(name) in folded or manual and folded in _fold(name)))
        names[bid] = (title,exact)
        # Processar um único índice de cada vez. O texto só é lido para os candidatos.
        if terms:
            index = _expand(packed)
            for word in words:
                for part, count in _occurrences(index,word):
                    counts_by_part.setdefault((bid,part),{})[word] = count
                    frequency[word] += 1
        if title or exact or book and not counts_by_part:
            for part in _sample(size) if book or (title and terms == title) else [1]:
                counts_by_part.setdefault((bid,part),{})
    if not counts_by_part:
        return []

    weights = {word: 1 + math.log((1+total)/(1+frequency[word])) for word in words}
    candidates = []
    for key, hits in counts_by_part.items():
        bid, part = key
        title, exact = names[bid]
        body = sum(weights[w]*(1+0.18*math.log(min(n,6))) for w,n in hits.items())
        score = body + sum(weights[w]*0.7 for w in title) + 1.5*exact
        score *= 1 + 0.3*len(title.union(hits))
        candidates.append((score,bid,part))

    limit = RESULTS if manual else limit
    candidates.sort(key=lambda c:(-c[0],c[2]))
    # A proximidade resolve empates a favor de expressões completas. Usar só os
    # melhores candidatos limita o custo mesmo para termos presentes em toda a coleção.
    ranked = []
    for score,bid,part in candidates[:max(60,limit*3)]:
        row = _read(db,pid,bid,part)
        if len(words) > 1:
            tokens = list(_words(row['text'],literal=manual))
            pairs = set(zip(tokens,tokens[1:]))
            close = sum((x,y) in pairs for x,y in zip(words,words[1:]))
            score *= 1 + 0.6*close/(len(words)-1)
        ranked.append((score,row))
    ranked.sort(key=lambda result:-result[0])
    if manual:
        return [row for _,row in ranked[:limit]]

    # Conservar passagens de fontes diferentes para perguntas de comparação.
    # Eliminar coincidências isoladas muito distantes do melhor resultado.
    best = ranked[0][0]
    seen, first, rest = set(), [], []
    for score,row in ranked:
        if score < best * 0.32:
            continue
        bid = row['book']
        (rest if bid in seen else first).append(row)
        seen.add(bid)
    return (first + rest)[:limit]


def retrieve(db,pid,query,book=None,*,limit=4):
    """A seleção expressa vale para uma pergunta e não modifica a inclusão automática."""
    _project(db,pid)
    _check(isinstance(query,str),tr('Pergunta inválida.', 'Invalid question.'))
    if book is not None:
        row = _book(db,pid,book)
        _check(row['enabled'],tr('O documento está suspenso. Ativa-o na biblioteca antes de perguntar.',
                                 'This document is paused. Enable it in the library before asking a question.'))
    return _search(db,pid,query,book=book,limit=limit)
