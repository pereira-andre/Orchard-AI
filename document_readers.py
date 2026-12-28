"""Leitores de documentos para anexos e Agente. Só produzem texto, sem executar conteúdo."""
from email import policy
from email.parser import BytesParser
from html.parser import HTMLParser
import json
import posixpath
import re
from urllib.parse import unquote, urlsplit

from orchard_language import tr

# Extensões adicionais só de leitura. Não entram na lista de edição do Programador.
READ_TEXT = set("""
mdown mkd adoc asciidoc bib texi textile patch diff strings stringsdict xcconfig
psv tab jsonc json5 geojson gpx kml ics xhtml opml rss atom xsd xsl xslt
ass ssa sbv sub lrc ttml cue m3u m3u8
astro sass styl pug ejs handlebars hbs erb jsp twig gql mts cts ipy pyw pyx pxd
zig nim jl ex exs erl hrl hs elm clj cljs cljc edn ml mli fsx fsi f fp for f95 f03
pas d groovy vb ps1 psm1 bat cmd awk tcl hx hxx cxx hh asm s v sv
cu cuh metal glsl vert frag wgsl proto thrift cmake mk properties tf hcl
ron manifest editorconfig
""".split())
ARCHIVES = {"pptx", "odt", "ods", "odp", "epub"}
SINGLE = {"eml", "ipynb"}


class _HTML(HTMLParser):
    """Lê o texto do corpo de uma mensagem ou capítulo sem abrir ligações ou recursos."""
    def __init__(self, add):
        super().__init__(convert_charrefs=True)
        self.add = add
        self.hidden = []

    def handle_starttag(self, tag, attrs):
        if tag in {"head", "script", "style", "template", "noscript", "svg", "iframe", "object"}:
            self.hidden.append(tag)
        elif not self.hidden and tag in {"br", "p", "li", "div", "tr", "h1", "h2", "h3", "h4", "h5", "h6"}:
            self.add("\n")

    def handle_endtag(self, tag):
        if self.hidden and self.hidden[-1] == tag:
            self.hidden.pop()
        elif not self.hidden and tag in {"td", "th"}:
            self.add("\t")

    def handle_data(self, data):
        if not self.hidden:
            self.add(data)


def _html(text, add):
    reader = _HTML(add)
    reader.feed(text)
    reader.close()


def single(raw, kind, add):
    if kind == "eml":
        # Limitar MIME antes de construir a árvore. Não extrair anexos nem mensagens anexas.
        if raw.lower().count(b"content-type:") > 256 or raw.count(b"\n") > 500_000:
            raise ValueError(tr("A mensagem tem demasiadas partes ou linhas.", 'The message has too many parts or lines.'))
        msg = BytesParser(policy=policy.default).parsebytes(raw)
        part = msg.get_body(preferencelist=("plain", "html"))
        if part is None:
            raise ValueError(tr("A mensagem não contém texto legível.", 'The message contains no readable text.'))
        if msg.get("Subject"):
            add(tr("Assunto: ", 'Subject: ') + str(msg["Subject"]) + "\n")
        body = part.get_content()
        if part.get_content_type() == "text/html":
            _html(body, add)
        else:
            add(body)
        return
    # Nos notebooks interessam as células, sem executar código ou interpretar saídas.
    book = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(book, dict) or not isinstance(book.get("cells"), list):
        raise ValueError(tr("O ficheiro não é um notebook Jupyter válido.", 'This file is not a valid Jupyter notebook.'))
    for cell in book["cells"]:
        if not isinstance(cell, dict) or cell.get("cell_type") not in {"markdown", "code", "raw"}:
            continue
        source = cell.get("source", "")
        if isinstance(source, list) and all(isinstance(s, str) for s in source):
            source = "".join(source)
        if isinstance(source, str) and source.strip():
            add("[" + cell["cell_type"] + "]\n")
            add(source)
            add("\n")


def _member(base, href):
    # Resolver referências apenas no índice do ZIP, sem acesso ao sistema de ficheiros.
    url = urlsplit(href)
    path = unquote(url.path)
    if not path or url.scheme or url.netloc or "\\" in path:
        return None
    joined = posixpath.normpath(posixpath.join(posixpath.dirname(base), path)).lstrip("/")
    if joined.startswith("../") or joined == "..":
        return None
    return joined


def _epub(elements, read, add):
    package = next((e.get("full-path") for e in elements("META-INF/container.xml", "rootfile")
                    if e.get("full-path")), None)
    if not package:
        raise ValueError(tr("Não encontrei o índice deste EPUB.", 'Could not find the table of contents in this EPUB.'))
    chapters = {}
    spine = []
    for item in elements(package, {"item", "itemref"}):
        if item.get("idref"):
            spine.append(item.get("idref"))
        elif item.get("media-type") in {"application/xhtml+xml", "text/html"}:
            chapters[item.get("id")] = _member(package, item.get("href", ""))
    # A ordem de leitura é a do 'spine', não a dos ficheiros no ZIP.
    for ref in dict.fromkeys(spine):
        path = chapters.get(ref)
        if path:
            _html(read(path).decode("utf-8-sig"), add)
            add("\n")


def _slides(names, elements, add):
    slides = {n for n in names if re.fullmatch(r"ppt/slides/slide[0-9]+\.xml", n)}
    main = "ppt/presentation.xml"
    rels = "ppt/_rels/presentation.xml.rels"
    if main in names and rels in names:
        targets = {r.get("Id"): _member(main, r.get("Target", ""))
                   for r in elements(rels, "Relationship") if r.get("TargetMode") != "External"}
        order = []
        for slide in elements(main, "sldId"):
            rel = next((v for k, v in slide.attrib.items() if k.endswith("}id")), "")
            if targets.get(rel) in slides:
                order.append(targets[rel])
    else:
        order = sorted(slides, key=lambda n: int(n.removeprefix("ppt/slides/slide").removesuffix(".xml")))
    for number, path in enumerate(dict.fromkeys(order), 1):
        first = True
        for line in elements(path, "p"):
            text = "".join((el.text or "") if el.tag.split("}")[-1] == "t" else "\n"
                           for el in line.iter() if el.tag.split("}")[-1] in {"t", "br"})
            if text.strip():
                if first:
                    add(tr(f"[Diapositivo {number}]\n", f"[Slide {number}]\n"))
                    first = False
                add(text + "\n")


def _odf(elements, add):
    # Percorrer só o corpo. Ignorar estilos, scripts e metadados. Não calcular
    # fórmulas nem expandir linhas/colunas repetidas das folhas de cálculo.
    def emit(el, in_cell=False):
        tag = el.tag.split("}")[-1]
        if tag in {"scripts", "script", "annotation", "tracked-changes", "binary-data", "object"}:
            return
        if tag == "table-cell":
            in_cell = True
            if not len(el):
                value = next((v for k, v in el.attrib.items() if k.split("}")[-1] in
                              {"value", "boolean-value", "string-value", "date-value", "time-value"}), "")
                add(value)
        if tag in {"p", "h", "span", "a", "ruby-base"} and el.text:
            add(el.text)
        if tag in {"tab", "line-break", "s"}:
            add({"tab": "\t", "line-break": "\n", "s": " "}[tag])
        for i, child in enumerate(el):
            if tag == "table-cell" and i and child.tag.split("}")[-1] == "p":
                add(" ")
            emit(child, in_cell)
            if child.tail and tag in {"p", "h", "span", "a"}:
                add(child.tail)
        if tag in {"page", "table-row"} or (tag in {"p", "h"} and not in_cell):
            add("\n")
        elif tag == "table-cell":
            add("\t")

    for node in elements("content.xml", "body"):
        emit(node)


def archive(kind, names, elements, read, add):
    if kind == "epub":
        _epub(elements, read, add)
    elif kind == "pptx":
        _slides(names, elements, add)
    else:
        _odf(elements, add)
