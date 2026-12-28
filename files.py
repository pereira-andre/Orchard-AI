"""Orchard AI. Leitura de documentos e ferramentas limitadas à pasta autorizada."""
from orchard_language import tr
import codecs
import difflib
import email.errors
import hashlib
import io
import math
import os
from pathlib import Path
import re
import secrets
import selectors
import stat
import subprocess
import tempfile
import time
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
import zlib
from collections import Counter
from contextlib import contextmanager

import document_readers as readers

MAX_INPUT = 20 * 1024**2
MAX_XML = 32 * 1024**2
MAX_TEXT = 600_000
MAX_WRITE = 256 * 1024
MAX_READ = 8_000
BACKUPS = Path.home() / "Library/Application Support/Orchard AI/Backups"
TEXT = set("""
txt text md markdown mdx rst csv tsv log org tex latex srt vtt
json jsonl ndjson plist yaml yml toml ini xml svg html htm css scss less
js ts jsx tsx mjs cjs vue svelte py pyi rb php go rs java kt kts c cc cpp h hpp m mm
swift sh bash zsh fish sql r lua pl scala dart cs fs f90 graphql conf cfg gradle
""".split())
DOCS = {"pdf", "rtf", "docx", "xlsx"} | readers.ARCHIVES | readers.SINGLE
READABLE = TEXT | DOCS | readers.READ_TEXT
PLAIN = {"readme", "license", "licence", "changelog", "authors", "makefile", "dockerfile"}
SENSITIVE = re.compile(
    r"(?:^|[^a-z0-9])(?:env|secrets?|segredos?|privad[oa]s?|privates?|confidential|confidencial|"
    r"passwords?|senhas?|passwds?|palavra[-_ ]?passe|credentials?|credencia(?:is|l)|"
    r"tokens?|chaves?|keys?|api[-_ ]?key[s]?|auth|oauth|keychains?|id_rsa|id_ed25519|"
    r"cookies|sessions?|wallets?|certificates?|certificados?|keyrings?)(?:[^a-z0-9]|$)"
)
CREDENTIAL = re.compile(
    r"-----BEGIN [^\n-]*PRIVATE KEY-----|"
    r"(?<!\w)(?:gh[pousr]_[\w-]{25,}|github_pat_[\w-]{30,}|sk-[A-Za-z0-9_-]{20,}|AKIA[A-Z0-9]{16})|"
    r"(?i:\b(?:api[_-]?key|client[_-]?secret|access[_-]?token|password|private[_-]?key)"
    r"""["']?\s*[:=]\s*["']?[A-Za-z0-9+/_.-]{10,})"""
)
CONTROL = re.compile(r"[\x00-\x08\x0b\x0e-\x1f\x7f-\x9f]")
HIDDEN = re.compile(r"[\x00-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]")
UNSAFE_CONTENT = re.compile(r"[\u202a-\u202e\u2066-\u2069]")
SKIP = {"node_modules", "__pycache__", "venv", "site-packages", "vendor", "keychains",
        "backups", "orchard ai"}


def _too_long_message():
    return tr('O documento ultrapassa o limite de 600 000 caracteres. Escolhe um excerto mais curto.',
              'This document exceeds 600,000 characters. Choose a shorter excerpt.')


def _changed_message():
    return tr('A pasta ou o ficheiro mudou desde a pré-visualização. Volta a pedir a alteração.',
              'The folder or file changed after the preview. Request the change again.')


def __getattr__(name):
    """Keep existing callers in sync with live language changes."""
    if name == 'TOO_LONG':
        return _too_long_message()
    if name == 'CHANGED':
        return _changed_message()
    raise AttributeError(name)


def _fold(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold())
                   if not unicodedata.combining(c))


def _permitted(name):
    norm = _fold(name)
    return (norm not in SKIP and not norm.startswith(".") and not norm.endswith((".", " "))
            and name.isprintable()
            and not any(c in norm for c in ("/", "\\", ":")) and not HIDDEN.search(norm)
            and not SENSITIVE.search(norm) and not norm.endswith((".app", ".bundle", ".framework")))


def _kind(name):
    lower = name.casefold()
    return "txt" if lower in PLAIN else Path(lower).suffix[1:]


def _decode(data):
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return data.decode("utf-16")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252")


def _pdf(data):
    binary = next((p for p in ("/opt/homebrew/bin/pdftotext", "/usr/local/bin/pdftotext")
                   if os.access(p, os.X_OK)), None)
    if not binary:
        raise ValueError(tr("Não encontrei o pdftotext neste Mac. Podes colar o texto do PDF.", "pdftotext was not found on this computer. You can paste text from the PDF."))
    return _convert(data, [binary, "-enc", "UTF-8", "-nopgbrk", "-", "-"], "PDF")


def _rtf(data):
    if not data.startswith(b"{\\rtf"):
        raise ValueError(tr("O ficheiro não é um documento RTF válido.", "This file is not a valid RTF document."))
    return _convert(data, ["/usr/bin/textutil", "-format", "rtf", "-convert", "txt",
                           "-encoding", "UTF-8", "-noload", "-nostore", "-stdin", "-stdout"], "RTF")


def _convert(data, command, kind):
    # Sem abrir URLs ou passar nomes fornecidos pelo modelo ao conversor.
    with tempfile.TemporaryFile() as temp:
        temp.write(data)
        temp.seek(0)
        with subprocess.Popen(command,
                              stdin=temp, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
            try:
                end = time.monotonic() + 20
                result = bytearray()
                with selectors.DefaultSelector() as selector:
                    selector.register(proc.stdout, selectors.EVENT_READ)
                    while True:
                        if not selector.select(max(0, end - time.monotonic())):
                            raise subprocess.TimeoutExpired(command[0], 20)
                        chunk = os.read(proc.stdout.fileno(), 65536)
                        if not chunk:
                            break
                        result.extend(chunk)
                        if len(result) > MAX_TEXT * 4:
                            raise ValueError(_too_long_message())
                if proc.wait(timeout=max(0, end - time.monotonic())):
                    raise ValueError(tr(f"Não consegui ler este {kind}. Verifica se está protegido ou danificado.", f"Unable to read this {kind} file. Check whether it is protected or damaged."))
                return result.decode("utf-8")
            except subprocess.TimeoutExpired:
                raise ValueError(tr(f"A leitura do {kind} demorou demasiado. Experimenta um excerto.", f"Reading the {kind} file took too long. Try an excerpt.")) from None
            finally:
                if proc.poll() is None:
                    proc.kill()


def _document(data, kind):
    """Extrai texto sem descompactar no disco, seguir relações externas ou executar fórmulas."""
    output = io.StringIO()

    def add(text):
        if output.tell() + len(text) > MAX_TEXT:
            raise ValueError(_too_long_message())
        output.write(text)

    if kind in readers.SINGLE:
        readers.single(data, kind, add)
        return output.getvalue()

    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        if len(names) > 4096 or len(names) != len(set(names)):
            raise ValueError(tr("A estrutura deste documento é demasiado complexa ou ambígua.", "This document has an overly complex or ambiguous structure."))
        remaining = MAX_XML
        nodes = 0

        def read(path):
            nonlocal remaining
            info = archive.getinfo(path)
            if info.flag_bits & 1 or info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                raise ValueError(tr("Documento protegido ou compressão não suportada.", "Protected document or unsupported compression."))
            remaining -= info.file_size
            if remaining < 0:
                raise ValueError(tr("O conteúdo descomprimido do documento ultrapassa 32 MiB.", "The uncompressed document exceeds 32 MiB."))
            return archive.read(info)

        def elements(path, tags):
            nonlocal nodes
            xml = read(path)
            if b"\x00" in xml or b"<!DOCTYPE" in xml or b"<!ENTITY" in xml:
                raise ValueError(tr("O documento contém XML não suportado.", "This document contains unsupported XML."))
            tags = {tags} if isinstance(tags, str) else tags
            depth = 0
            for event, item in ET.iterparse(io.BytesIO(xml), events=("start", "end")):
                if event == "start":
                    nodes += 1
                    depth += 1
                    if depth > 128 or nodes > 500_000:
                        raise ValueError(tr("O documento contém XML demasiado complexo.", "The XML in this document is too complex."))
                    continue
                depth -= 1
                if item.tag.split("}")[-1] in tags:
                    yield item
                    item.clear()

        def strings(item):
            return "".join(el.text or "" for el in item.iter() if el.tag.split("}")[-1] == "t")

        if kind in readers.ARCHIVES:
            readers.archive(kind, names, elements, read, add)
        elif kind == "docx":
            for p in elements("word/document.xml", "p"):
                for el in p.iter():
                    tag = el.tag.split("}")[-1]
                    if tag == "t":
                        add(el.text or "")
                    elif tag in ("br", "cr", "tab"):
                        add("\t" if tag == "tab" else "\n")
                add("\n")
        else:
            shared = []
            if "xl/sharedStrings.xml" in names:
                for item in elements("xl/sharedStrings.xml", "si"):
                    if len(shared) >= 300_000:
                        raise ValueError(_too_long_message())
                    shared.append(strings(item))
            titles = {}
            if "xl/workbook.xml" in names and "xl/_rels/workbook.xml.rels" in names:
                targets = {rel.get("Id"): rel.get("Target", "").lstrip("/").removeprefix("xl/")
                           for rel in elements("xl/_rels/workbook.xml.rels", "Relationship")}
                for sheet in elements("xl/workbook.xml", "sheet"):
                    relid = next((v for k, v in sheet.attrib.items() if k.endswith("}id")), "")
                    titles["xl/" + targets.get(relid, "")] = sheet.get("name", "")
            sheets = sorted(n for n in names if re.fullmatch(r"xl/worksheets/[^/]+\.xml", n))
            for sheet in sheets:
                if output.tell():
                    add("\n")
                label = titles.get(sheet) or Path(sheet).stem
                start = output.tell()
                for row in elements(sheet, "row"):
                    has_value = False
                    for cell in row:
                        if cell.tag.split("}")[-1] != "c":
                            continue
                        value = next((el.text or "" for el in cell if el.tag.split("}")[-1] == "v"), "")
                        kind_cell = cell.get("t")
                        if kind_cell == "s" and value.isdigit() and int(value) < len(shared):
                            value = shared[int(value)]
                        elif kind_cell == "inlineStr":
                            value = strings(cell)
                        elif kind_cell == "b":
                            value = "VERDADEIRO" if value == "1" else "FALSO"
                        if not value:
                            formula = next((el.text for el in cell if el.tag.split("}")[-1] == "f"), "")
                            if formula:
                                value = "=" + formula
                        if value:
                            if start == output.tell():
                                add(tr(f"[Folha {label}]\n", f"[Sheet {label}]\n"))
                            add(("\t" if has_value else "") + cell.get("r", "?") + "=")
                            add(value)
                            has_value = True
                    if has_value:
                        add("\n")
    return output.getvalue()


def _read(fd, cap):
    before = os.fstat(fd)
    if not stat.S_ISREG(before.st_mode):
        raise ValueError(tr("Só posso abrir ficheiros regulares.", "Only regular files can be opened."))
    if before.st_size > cap:
        raise ValueError(tr(f"O ficheiro ultrapassa {cap // 1024**2} MiB.", f"The file exceeds {cap // 1024 ** 2} MiB.") if cap == MAX_INPUT
                         else tr("Só posso substituir ficheiros até 256 KiB.", "Only files up to 256 KiB can be replaced."))
    with os.fdopen(os.dup(fd), "rb") as stream:
        raw = stream.read(cap + 1)
    after = os.fstat(fd)
    if len(raw) != before.st_size or _stamp(before) != _stamp(after):
        raise ValueError(_changed_message())
    return raw


def _extract(raw, kind):
    try:
        if kind in TEXT or kind in readers.READ_TEXT:
            text = _decode(raw)
        elif kind == "pdf":
            text = _pdf(raw)
        elif kind == "rtf":
            text = _rtf(raw)
        elif kind in DOCS:
            text = _document(raw, kind)
        else:
            raise ValueError(tr("Formato não suportado. Experimenta texto, código, PDF, RTF, DOCX, XLSX, PPTX, OpenDocument, EPUB ou EML.", "Unsupported format. Try text, code, PDF, RTF, DOCX, XLSX, PPTX, OpenDocument, EPUB or EML."))
    except (UnicodeError, ET.ParseError, KeyError, zipfile.BadZipFile, RuntimeError,
            LookupError, OverflowError, NotImplementedError, zlib.error, EOFError, email.errors.MessageError):
        raise ValueError(tr("Não consegui ler o documento. Verifica o formato e se está protegido.", "Unable to read the document. Check the format and whether it is protected.")) from None
    if len(text) > MAX_TEXT:
        raise ValueError(_too_long_message())
    if CONTROL.search(text):
        raise ValueError(tr("O conteúdo parece ser binário. Escolhe um documento de texto.", "This appears to be binary data. Choose a text document."))
    if CREDENTIAL.search(text):
        raise ValueError(tr("Este documento parece conter credenciais. Remove-as antes de o partilhares.", "This document appears to contain credentials. Remove them before sharing it."))
    if not text.strip():
        if kind == "pdf":
            raise ValueError(tr("O PDF não tem texto selecionável. Podes usar OCR antes de o anexar.", "This PDF has no selectable text. You can use OCR before attaching it."))
        raise ValueError(tr("O documento está vazio ou não contém texto legível.", "The document is empty or contains no readable text."))
    return text.replace("\r\n", "\n").replace("\r", "\n")


def extract(path: str) -> str:
    """Anexo selecionado manualmente, livre da pasta autorizada para o agente."""
    try:
        name = os.path.basename(path)
        if not _permitted(name):
            raise ValueError(tr("Escolhe um documento visível sem credenciais nem dados secretos.", "Choose a visible document without credentials or secrets."))
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        try:
            return _extract(_read(fd, MAX_INPUT), _kind(name))
        finally:
            os.close(fd)
    except OSError:
        raise ValueError(tr("Não consegui abrir o anexo. Verifica se existe e se tens acesso.", "Unable to open the attachment. Check that the file exists and you have access.")) from None


STOP = set("""de do da as os um uma em para no na nos nas por que com dos das
ao aos se ha esta este esse essa mais como qual quais onde quem sobre me meu minha
uns umas quero gostaria fazer faz diz tem documento ficheiro texto analisa
resume resumo explica please for the and of to an this in is what how file document
which where who does would could can your from about with its have has
summarize summarise explain analyze analyse summary documents files""".split())


def select_context(text: str, query: str, budget: int) -> str:
    """Seleciona excertos por frequência inversa dos termos, preservando a ordem original."""
    if budget <= 0:
        return ""
    if len(text) <= budget:
        return text
    if budget < 32:
        return text[:budget]
    terms = {w for w in re.findall(r"\w+", _fold(query[:4000])) if w not in STOP and (len(w) > 1 or w.isdigit())}
    size = min(1450, max(180, budget // 4), budget - 6)
    parts, freq = [], Counter()
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            split = text.rfind("\n", start + size // 2, end)
            if split == -1:
                split = text.rfind(" ", start + size // 2, end)
            if split != -1:
                end = split + 1
        counts = Counter(w for w in re.findall(r"\w+", _fold(text[start:end])) if w in terms) if terms else {}
        freq.update(counts.keys())
        parts.append((start, end, counts))
        start = end

    def score(i):
        counts = parts[i][2]
        return sum((1 + math.log(count)) * math.log(1 + len(parts) / freq[w]) for w, count in counts.items())

    ranked = sorted((i for i in range(len(parts)) if parts[i][2]), key=score, reverse=True)
    # Sem termos específicos, distribuir a amostra pelo início, meio e fim.
    n = max(1, budget // (size + 5))
    ranked.extend(round(k * (len(parts) - 1) / max(1, n - 1)) for k in range(n))
    selected, free = set(), budget
    for i in ranked:
        if i in selected:
            continue
        length = parts[i][1] - parts[i][0] + (5 if selected else 0)
        if length <= free:
            selected.add(i)
            free -= length
        if free <= 5:
            break
    return "\n[…]\n".join(text[parts[i][0]:parts[i][1]] for i in sorted(selected))[:budget]


def _parts(path, folder=False):
    if not isinstance(path, str) or not path or len(path) > 1024:
        raise ValueError(tr("Indica um caminho relativo à pasta do projeto.", "Enter a path relative to the project folder."))
    if folder and path in (".", "./"):
        return []
    path = path.removeprefix("./")
    if folder:
        path = path.removesuffix("/")
    parts = path.split("/")
    if len(parts) > 32 or any(not p or p != p.strip() or not _permitted(p) for p in parts):
        raise ValueError(tr("Caminho inválido, privado ou fora da pasta do projeto.", "Invalid or private path, or outside the project folder."))
    return parts


def _identity(fd):
    info = os.fstat(fd)
    return [info.st_dev, info.st_ino]


def _stamp(info):
    return [info.st_dev, info.st_ino, info.st_mode, info.st_size,
            info.st_ctime_ns, info.st_mtime_ns, info.st_nlink]


def _hidden(info):
    return bool(getattr(info, "st_flags", 0) & getattr(stat, "UF_HIDDEN", 0))


def _open_dir(root):
    if not isinstance(root, (str, Path)) or not os.path.isabs(root):
        raise ValueError(tr("Escolhe primeiro a pasta do projeto.", "Choose a project folder first."))
    # No Mac, /tmp e /var são aliases do sistema, inclusive para pastas temporárias.
    root = os.fspath(root)
    if os.uname().sysname == "Darwin" and root.startswith(("/var/", "/tmp/")):
        root = "/private" + root
    if ".." in Path(root).parts or Path(root) == Path("/") or Path(root).is_relative_to(BACKUPS.parent):
        raise ValueError(tr("Escolhe uma pasta de trabalho para o projeto.", "Choose a working folder for the project."))
    return os.open(root, os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_NOFOLLOW_ANY", os.O_NOFOLLOW))


@contextmanager
def _directory(root, folders):
    """Mantém descritores abertos durante cada operação. Nunca segue atalhos."""
    try:
        fd = _open_dir(root)
        try:
            chain = [_identity(fd)]
            for folder in folders:
                new = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                os.close(fd)
                fd = new
                if _hidden(os.fstat(fd)):
                    raise ValueError(tr("Não posso abrir pastas ocultas.", "Hidden folders cannot be opened."))
                chain.append(_identity(fd))
            yield fd, chain
        finally:
            os.close(fd)
    except FileNotFoundError:
        raise ValueError(tr("O ficheiro ou a pasta não existe. Escolhe uma pasta já existente.", "The file or folder does not exist. Choose an existing folder.")) from None
    except PermissionError:
        raise ValueError(tr("O Orchard AI não tem acesso a este ficheiro ou pasta.", "Orchard AI does not have access to this file or folder.")) from None
    except OSError:
        raise ValueError(tr("Não foi possível aceder ao caminho em segurança. Verifica a pasta e os atalhos.", "Unable to access this path safely. Check the folder and any shortcuts.")) from None


def _file(fd, name, limit):
    try:
        f = os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=fd)
    except FileNotFoundError:
        return None, None
    try:
        info = os.fstat(f)
        if _hidden(info):
            raise ValueError(tr("Não posso abrir ficheiros ocultos.", "Hidden files cannot be opened."))
        if info.st_nlink != 1 or info.st_dev != os.fstat(fd).st_dev:
            raise ValueError(tr("Não posso abrir um ficheiro com ligações adicionais.", "Files with additional links cannot be opened."))
        return _read(f, limit), _stamp(info)
    finally:
        os.close(f)


def _listing(fd):
    entries = []
    with os.scandir(fd) as directory:
        for index, item in enumerate(directory):
            if index >= 5000 or len(entries) >= 300:
                entries.append(tr("… (listagem parcial)", "… (partial listing)"))
                break
            name = item.name
            if not _permitted(name) or name.strip() != name:
                continue
            try:
                info = item.stat(follow_symlinks=False)
            except OSError:
                continue
            if _hidden(info):
                continue
            if stat.S_ISDIR(info.st_mode):
                entries.append(name + "/")
            elif (stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and
                  (_kind(name) in READABLE and info.st_size <= MAX_INPUT or _kind(name) == "zip")):
                entries.append(name)
    if not entries:
        return tr("Não encontrei ficheiros ou subpastas legíveis nesta pasta.", "No readable files or subfolders found in this folder.")
    result = "\n".join(sorted(entries, key=str.casefold))
    if len(result) > MAX_READ:
        result = result[:MAX_READ - 30].rsplit("\n", 1)[0] + tr("\n… (listagem parcial)", "\n… (partial listing)")
    return result


def run_tool(root: str, name: str, arguments: dict) -> str:
    if not isinstance(arguments, dict):
        raise ValueError(tr("Faltam os dados do pedido.", "Request details are missing."))
    if name == "list_files":
        parts = _parts(arguments.get("path", "."), folder=True)
        with _directory(root, parts) as (fd, _):
            return _listing(fd)
    if name != "read_file":
        raise ValueError(tr("Essa ferramenta não está disponível para leitura.", "This tool is unavailable for reading."))
    parts = _parts(arguments.get("path"))
    start = arguments.get("start_line", 1)
    if type(start) is not int or start < 1:
        raise ValueError(tr("O número da primeira linha deve ser um inteiro positivo.", "The starting line must be a positive integer."))
    with _directory(root, parts[:-1]) as (fd, _):
        data, _ = _file(fd, parts[-1], MAX_INPUT)
    if data is None:
        raise ValueError(tr("Não encontrei o ficheiro na pasta do projeto.", "File not found in the project folder."))
    text = _extract(data, _kind(parts[-1]))
    lines = text.splitlines(keepends=True)
    if start > len(lines):
        raise ValueError(tr(f"O ficheiro contém apenas {len(lines)} linhas.", f"This file has only {len(lines)} lines."))
    end = start - 1
    used = 0
    while end < len(lines) and used + len(lines[end]) <= MAX_READ - 140:
        used += len(lines[end])
        end += 1
    if end == start - 1:
        return tr(f"[A linha {start} é demasiado longa. Mostro só o início.]\n", f"[Line {start} is too long. Showing only the beginning.]\n") + lines[end][:MAX_READ-140]
    if start == 1 and end == len(lines):
        return text
    note = tr(f" Continua com start_line={end + 1}.", f" Continue with start_line={end + 1}.") if end < len(lines) else ""
    return tr(f"[Linhas {start} a {end} de {len(lines)}.{note}]\n", f"[Lines {start} to {end} of {len(lines)}.{note}]\n") + "".join(lines[start-1:end])


def _change(raw, content):
    if not isinstance(content, str) or CONTROL.search(content) or UNSAFE_CONTENT.search(content):
        raise ValueError(tr("Só posso escrever texto sem caracteres de controlo.", "Only text without control characters can be written."))
    if not content.strip():
        raise ValueError(tr("Não posso apagar o conteúdo do ficheiro. Indica o texto a escrever.", "Clearing a file is not supported. Provide the text to write."))
    if CREDENTIAL.search(content):
        raise ValueError(tr("O texto parece conter credenciais. Remove-as antes de guardar.", "This text appears to contain credentials. Remove them before saving."))
    try:
        old = (raw or b"").decode("utf-8-sig")
    except UnicodeError:
        raise ValueError(tr("Só posso alterar ficheiros de texto em UTF-8.", "Only UTF-8 text files can be edited.")) from None
    if CONTROL.search(old) or CREDENTIAL.search(old):
        raise ValueError(tr("O original contém dados binários ou credenciais.", "The original contains binary data or credentials."))
    new = content.replace("\r\n", "\n").replace("\r", "\n")
    if old and "\r\n" in old and old.count("\r\n") == old.count("\n"):
        new = new.replace("\n", "\r\n")
    data = new.encode("utf-8-sig" if raw and raw.startswith(codecs.BOM_UTF8) else "utf-8")
    if len(data) > MAX_WRITE:
        raise ValueError(tr("A alteração ultrapassa 256 KiB. Divide o texto em ficheiros mais pequenos.", "This change exceeds 256 KiB. Split the text into smaller files."))
    if data == raw:
        raise ValueError(tr("O ficheiro já tem este conteúdo. Não há alterações a guardar.", "This file already has that content. There are no changes to save."))
    return old, new, data


def _diff(path, old, new, exists):
    left, right = old.splitlines(keepends=True), new.splitlines(keepends=True)
    before, after = ("a/" + path if exists else "/dev/null"), "b/" + path
    if len(left) + len(right) > 7000:
        # Para ficheiros com muitas linhas repetidas, evitar comparações quadráticas.
        changes = [f"--- {before}\n", f"+++ {after}\n", f"@@ -{int(bool(left))},{len(left)} +1,{len(right)} @@\n"]
        changes.extend("-" + line for line in left)
        changes.extend("+" + line for line in right)
    else:
        changes = difflib.unified_diff(left, right, before, after)
    return "".join(line if line.endswith("\n") else line + tr("\n\\ Sem quebra de linha final\n", "\n\\ No newline at end of file\n") for line in changes)


def prepare_write(root: str, arguments: dict) -> dict:
    """Prepara dados para a pré-visualização. Não faz alterações."""
    if not isinstance(arguments, dict):
        raise ValueError(tr("Faltam os dados da alteração.", "Missing change details."))
    parts = _parts(arguments.get("path"))
    if _kind(parts[-1]) not in TEXT:
        raise ValueError(tr("Só posso criar ou editar texto e código. Escolhe, por exemplo, um ficheiro .md ou .txt.", "Only text and code files can be created or edited. Choose a file such as .md or .txt."))
    with _directory(root, parts[:-1]) as (fd, chain):
        raw, stamp = _file(fd, parts[-1], MAX_WRITE)
    if stamp and not (stamp[2] & 0o200):
        raise ValueError(tr("O ficheiro é só de leitura.", "The file is read-only."))
    old, new, data = _change(raw, arguments.get("content"))
    path = "/".join(parts)
    return {"path": path, "content": new, "exists": raw is not None, "diff": _diff(path, old, new, raw is not None),
            "chain": chain, "stamp": stamp, "original": hashlib.sha256(raw).hexdigest() if raw is not None else None,
            "result": hashlib.sha256(data).hexdigest()}


def _create(fd, name, data, mode=0o600):
    out = os.open(name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd)
    try:
        with os.fdopen(out, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fchmod(out, mode)
            os.fsync(out)
    except BaseException:
        os.unlink(name, dir_fd=fd)
        raise


def _backup(name, original):
    BACKUPS.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(BACKUPS, os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_NOFOLLOW_ANY", os.O_NOFOLLOW))
    try:
        timestamp = time.strftime("%Y%m%d-%H%M%S")
        saved = f"{timestamp}-{secrets.token_hex(5)}-{name[-50:]}"
        _create(fd, saved, original)
        return saved
    finally:
        os.close(fd)


def apply_write(root: str, proposal: dict) -> str:
    """Usar exclusivamente a proposta guardada pelo processo local e aprovada na interface."""
    if not isinstance(proposal, dict) or prepare_write(root, proposal) != proposal:
        raise ValueError(_changed_message())
    parts = _parts(proposal["path"])
    name = parts[-1]
    with _directory(root, parts[:-1]) as (fd, chain):
        if chain != proposal["chain"]:
            raise ValueError(_changed_message())
        original, stamp = _file(fd, name, MAX_WRITE)
        if stamp != proposal["stamp"] or (original is not None and hashlib.sha256(original).hexdigest() != proposal["original"]):
            raise ValueError(_changed_message())
        _, _, data = _change(original, proposal["content"])
        if hashlib.sha256(data).hexdigest() != proposal["result"]:
            raise ValueError(_changed_message())
        tmp = ".orchard-" + secrets.token_hex(16)
        _create(fd, tmp, data, (stamp[2] & 0o777) if stamp else 0o600)
        try:
            saved = _backup(name, original) if original is not None else None
            # Reabrir o caminho evita alterações se uma pasta tiver sido trocada durante a gravação.
            with _directory(root, parts[:-1]) as (_, current):
                if current != chain:
                    raise ValueError(_changed_message())
                if stamp:
                    if _stamp(os.stat(name, dir_fd=fd, follow_symlinks=False)) != stamp:
                        raise ValueError(_changed_message())
                    os.replace(tmp, name, src_dir_fd=fd, dst_dir_fd=fd)
                else:
                    # A criação falha se entretanto tiver aparecido um ficheiro neste caminho.
                    os.link(tmp, name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            try:
                os.unlink(tmp, dir_fd=fd)
            except FileNotFoundError:
                pass
    if saved:
        return tr(f"Alterei {proposal['path']}. Guardei o original em Backups/{saved}.", f"Updated {proposal['path']}. The original is saved in Backups/{saved}.")
    return tr(f"Criei {proposal['path']}.", f"Created {proposal['path']}.")
