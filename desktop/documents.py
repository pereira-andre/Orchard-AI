"""Leitores em memória para documentos e imagens escolhidos na janela."""
from orchard_language import tr
import base64
import binascii
from contextlib import closing
from io import BytesIO
import math
import threading

from pypdf import PdfReader
import pypdfium2 as pdfium
from striprtf.striprtf import rtf_to_text

import citations
import files
import pc_media

_PDF_LOCK = threading.Lock()  # PDFium não permite chamadas simultâneas.
_SIGNATURES = {'rtf': b'{\\rt', 'png': b'\x89PNG\r\n\x1a\n', 'jpg': b'\xff\xd8\xff'}
_SIGNATURES.update(jpeg=_SIGNATURES['jpg'], jpe=_SIGNATURES['jpg'])


def _upload(d, library):
    if not isinstance(d, dict) or set(d) - {'name', 'data', 'action', 'id', 'pid'}:
        raise ValueError(tr('Escolhe o ficheiro na janela do Orchard.', 'Choose the file in the Orchard window.'))
    if library and (not isinstance(d.get('pid'), str) or not 1 <= len(d['pid']) <= 128):
        raise ValueError(tr('Escolhe um projeto para a biblioteca.', 'Choose a project for the library.'))
    name = d.get('name')
    if not (isinstance(name, str) and 0 < len(name) <= 255 and name.strip() == name
            and files._permitted(name) and not files.CREDENTIAL.search(name)):
        raise ValueError(tr('Escolhe um documento visível sem credenciais nem caminhos no nome.', 'Choose a visible document with no credentials or paths in its name.'))
    kind = files._kind(name)
    if kind not in files.READABLE and kind not in pc_media.FORMATS:
        raise ValueError(tr('Formato indisponível. Experimenta PDF, RTF, DOCX, XLSX, PPTX, texto simples ou imagem.', 'Unsupported format. Try PDF, RTF, DOCX, XLSX, PPTX, plain text or an image.'))
    data = d.get('data')
    if not isinstance(data, str) or not data or len(data) % 4:
        raise ValueError(tr('O ficheiro está vazio ou incompleto.', 'The file is empty or incomplete.'))
    if len(data) > 4 * ((files.MAX_INPUT + 2) // 3):
        raise ValueError(tr('O ficheiro ultrapassa 20 MiB.', 'The file is larger than 20 MiB.'))
    signature = _SIGNATURES.get(kind)
    if signature and not data.startswith(base64.b64encode(signature[:3]).decode('ascii')):
        raise ValueError(tr('O formato do ficheiro não corresponde à extensão.', 'The file format does not match the extension.'))
    try:
        raw = base64.b64decode(data, validate=True)
    except (binascii.Error, ValueError):
        raise ValueError(tr('O ficheiro chegou incompleto. Escolhe-o novamente.', 'The file was incomplete. Choose it again.')) from None
    if len(raw) > files.MAX_INPUT:
        raise ValueError(tr('O ficheiro ultrapassa 20 MiB.', 'The file is larger than 20 MiB.'))
    return name, kind, raw


def _check(text):
    if len(text) > files.MAX_TEXT:
        raise ValueError(files.TOO_LONG)
    if files.CONTROL.search(text) or files.CREDENTIAL.search(text) or files.UNSAFE_CONTENT.search(text):
        raise ValueError(tr('O documento parece conter credenciais ou texto inseguro.', 'The document appears to contain credentials or unsafe text.'))
    return text


def rtf_text(raw):
    """Ler formatação e escapes Unicode sem abrir objetos ou ligações externas."""
    if not raw.startswith(b'{\\rtf') or not raw.rstrip().endswith(b'}'):
        raise ValueError(tr('O ficheiro não é um documento RTF válido.', 'This file is not a valid RTF document.'))
    try:
        text = rtf_to_text(raw.decode('cp1252', errors='replace'))
        # O RTF representa caracteres fora do BMP como dois escapes UTF-16.
        text = text.encode('utf-16-le', 'surrogatepass').decode('utf-16-le')
    except Exception:
        raise ValueError(tr('Não consegui ler este RTF. Verifica o formato do documento.', 'Could not read this RTF. Check the document format.')) from None
    if not text.strip():
        raise ValueError(tr('O documento RTF não contém texto legível.', 'The RTF document has no readable text.'))
    return _check(text.replace('\r\n', '\n').replace('\r', '\n'))


class _InvalidPDF(ValueError):
    """Mensagens seguras para apresentar diretamente na interface."""


def _render(doc, number):
    with closing(doc[number - 1]) as page:
        size = page.get_size()
        if not all(math.isfinite(n) and n > 0 for n in size):
            raise _InvalidPDF(tr('Dimensão de página inválida.', 'Invalid page size.'))
        with closing(page.render(scale=2000 / max(size))) as bitmap:
            return bitmap.to_pil().copy()


def _pdf(raw):
    pages, scans = [], []
    total = 0
    try:
        with PdfReader(BytesIO(raw), strict=True) as reader:
            if reader.is_encrypted:
                raise _InvalidPDF(tr('Escolhe um PDF sem proteção e com cópia permitida.', 'Choose an unprotected PDF that allows copying.'))
            count = len(reader.pages)
            if not 0 < count <= 600:
                raise _InvalidPDF(tr('Escolhe um PDF com uma a 600 páginas.', 'Choose a PDF with 1 to 600 pages.'))
            for number, page in enumerate(reader.pages, 1):
                text = page.extract_text().replace('\r\n', '\n').replace('\r', '\n')
                total += len(text)
                if total > files.MAX_TEXT:
                    raise _InvalidPDF(files.TOO_LONG)
                if text.strip():
                    pages.append(dict(page=number, text=text.strip(), ocr=False))
                elif page.get('/Contents'):
                    scans.append(number)
        if len(scans) > 32:
            raise _InvalidPDF(tr('O PDF tem mais de 32 páginas digitalizadas. Divide-o em partes para usar OCR.', 'This PDF has over 32 scanned pages. Split it into parts to use OCR.'))
        if scans:
            with _PDF_LOCK, pdfium.PdfDocument(raw) as doc:
                if len(doc) != count:
                    raise _InvalidPDF(tr('Não consegui confirmar a paginação do PDF.', 'Could not verify the page numbers in this PDF.'))
                for number in scans:
                    image = _render(doc, number)
                    if image.convert('L').getextrema() == (255, 255):
                        continue
                    text = pc_media.ocr(image)
                    total += len(text)
                    if total > files.MAX_TEXT:
                        raise _InvalidPDF(files.TOO_LONG)
                    if text:
                        pages.append(dict(page=number, text=text, ocr=True))
    except (_InvalidPDF, pc_media.OCRError):
        raise
    except Exception:
        # Não expor conteúdo do PDF ou detalhes do leitor através das mensagens.
        raise ValueError(tr('Não consegui ler este PDF. Verifica o formato e as permissões de cópia.', 'Could not read this PDF. Check its format and copying permissions.')) from None
    if not pages:
        raise ValueError(tr('Não encontrei texto selecionável ou reconhecível por OCR no PDF.', 'No selectable or recognizable text found in this PDF.'))
    for page in pages:
        _check(page['text'])
    return sorted(pages, key=lambda p: p['page'])


def _sections(pages):
    return _check('\n\n'.join(tr(f"[Página {p['page']}]\n{p['text']}", f"[Page {p['page']}]\n{p['text']}") for p in pages))


def pdf_text(raw):
    """Leitor de ficheiros dentro da pasta autorizada do projeto."""
    return _sections(_pdf(raw))


def extract(d, *, library: bool):
    """Trata apenas bytes recebidos. Nunca usa um caminho ou paginação do cliente."""
    name, kind, raw = _upload(d, library)
    if kind in pc_media.FORMATS:
        image = pc_media.decode(raw, kind)
        try:
            text = _check(pc_media.ocr(image))
        except pc_media.OCRError:
            if library:
                raise
            text = ''  # Um modelo com visão pode analisar os píxeis sem OCR.
        if not library:
            return pc_media.attach(name, image, text)
        if not text:
            raise ValueError(tr('Não encontrei texto na imagem para a biblioteca.', 'No text found in this image for the library.'))
        pages = [dict(page=0, text=text, ocr=True)]
    elif kind == 'pdf':
        pages = _pdf(raw)
    else:
        text = rtf_text(raw) if kind == 'rtf' else _check(files._extract(raw, kind))
        pages = [dict(page=0, text=text, ocr=False)]
    if library:
        return citations.Import(d['pid'], name, pages)
    content = _sections(pages) if kind == 'pdf' else pages[0]['text']
    doc = dict(name=name, content=content, chars=len(content))
    if any(page['ocr'] for page in pages):
        doc['ocr'] = True
    return doc
