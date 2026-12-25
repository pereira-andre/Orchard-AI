"""Leitores em memória para ficheiros escolhidos no navegador.

Texto, Markdown, código, CSV, DOCX, XLSX, PPTX, OpenDocument, EPUB, EML,
IPYNB e outros formatos de texto de files.READABLE. Os PDF precisam de
texto selecionável e cópia permitida. RTF e OCR dependem do leitor macOS.
"""
import base64
import binascii
from io import BytesIO

from pypdf import PdfReader

import citations
import files


def _upload(d, library):
    if not isinstance(d, dict) or set(d) - {'name', 'data', 'action', 'id', 'pid'}:
        raise ValueError('Escolhe o ficheiro no navegador.')
    if library and (not isinstance(d.get('pid'), str) or not 1 <= len(d['pid']) <= 128):
        raise ValueError('Escolhe um projeto para a biblioteca.')
    name = d.get('name')
    if not (isinstance(name, str) and 0 < len(name) <= 255 and name.strip() == name
            and files._permitted(name) and not files.CREDENTIAL.search(name)):
        raise ValueError('Escolhe um documento visível sem credenciais nem caminhos no nome.')
    kind = files._kind(name)
    if kind not in files.READABLE or kind == 'rtf':
        raise ValueError('Formato indisponível. Experimenta PDF com texto, DOCX, XLSX, PPTX ou texto simples.')
    data = d.get('data')
    if not isinstance(data, str) or not data or len(data) % 4:
        raise ValueError('O ficheiro está vazio ou incompleto.')
    # Limitar antes de descodificar e conferir o último grupo de Base64.
    if len(data) > 4 * ((files.MAX_INPUT + 2) // 3):
        raise ValueError('O ficheiro ultrapassa 20 MiB.')
    try:
        raw = base64.b64decode(data, validate=True)
    except (binascii.Error, ValueError):
        raise ValueError('O ficheiro chegou incompleto. Escolhe-o novamente.') from None
    if len(raw) > files.MAX_INPUT:
        raise ValueError('O ficheiro ultrapassa 20 MiB.')
    return name, kind, raw


class _InvalidPDF(ValueError):
    """Mensagens seguras para apresentar diretamente na interface."""


def _pdf(raw):
    pages = []
    total = 0
    try:
        with PdfReader(BytesIO(raw), strict=True) as reader:
            if reader.is_encrypted:
                raise _InvalidPDF('Escolhe um PDF sem proteção e com cópia permitida.')
            if not 0 < len(reader.pages) <= 600:
                raise _InvalidPDF('Escolhe um PDF com uma a 600 páginas.')
            for number, page in enumerate(reader.pages, 1):
                text = page.extract_text().replace('\r\n', '\n').replace('\r', '\n')
                total += len(text)
                if total > files.MAX_TEXT:
                    raise _InvalidPDF(files.TOO_LONG)
                if text.strip():
                    pages.append(dict(page=number, text=text.strip(), ocr=False))
    except _InvalidPDF:
        raise
    except Exception:
        # Não expor conteúdo do PDF ou detalhes do leitor através das mensagens.
        raise ValueError('Não consegui ler este PDF. Verifica o formato e as permissões de cópia.') from None
    if not pages:
        raise ValueError('O PDF não tem texto selecionável. Aplica OCR antes de o importar.')
    return pages


def extract(d, *, library: bool):
    """Trata apenas bytes recebidos. Nunca usa um caminho ou paginação do cliente."""
    name, kind, raw = _upload(d, library)
    if kind == 'pdf':
        pages = _pdf(raw)
    else:
        pages = [dict(page=0, text=files._extract(raw, kind), ocr=False)]
    for page in pages:
        text = page['text']
        if files.CONTROL.search(text) or files.CREDENTIAL.search(text) or files.UNSAFE_CONTENT.search(text):
            raise ValueError('O documento parece conter credenciais ou texto inseguro.')
    if library:
        return citations.Import(d['pid'], name, pages)
    if kind == 'pdf':
        content = '\n\n'.join(f"[Página {p['page']}]\n{p['text']}" for p in pages)
    else:
        content = pages[0]['text']
    if len(content) > files.MAX_TEXT:
        raise ValueError(files.TOO_LONG)
    return dict(name=name, content=content, chars=len(content))
