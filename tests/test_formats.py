"""Leitores em modo de só leitura, sem rede e com ficheiros descartáveis."""
from email.message import EmailMessage
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZIP_DEFLATED

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import files


class Formats(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def document(self, kind, data):
        path = self.root / (("Exemplo." if kind.isupper() else "Amostra.") + kind)
        if isinstance(data, dict):
            with ZipFile(path, "w", compression=ZIP_DEFLATED) as z:
                for name, value in data.items():
                    z.writestr(name, value)
        else:
            path.write_bytes(data)
        return path

    def read(self, kind, data):
        path = self.document(kind, data)
        result = files.extract(path)
        root = str(self.root)
        self.assertIn(path.name, files.run_tool(root, "list_files", {}))
        self.assertEqual(files.run_tool(root, "read_file", {"path": path.name}), result)
        self.assertRaises(ValueError, files.prepare_write, root, {"path": path.name, "content": "Novo"})
        return result

    def test_pptx_slide_order(self):
        data = {
            "ppt/slides/slide2.xml": '<slide><p><t>Fim</t></p></slide>',
            "ppt/slides/slide10.xml": '<slide><p><t>Porto</t><br/><t>2026</t></p></slide>',
            "ppt/presentation.xml": '<slides xmlns:r="rels"><sldId r:id="a"/><sldId r:id="b"/></slides>',
            "ppt/_rels/presentation.xml.rels": '<Relationships>'
                '<Relationship Id="b" Target="/ppt/slides/slide2.xml"/>'
                '<Relationship Id="a" Target="slides/slide10.xml"/></Relationships>',
            "ppt/notesSlides/notesSlide1.xml": '<notes><p><t>Notas privadas</t></p></notes>',
        }
        self.assertEqual(self.read("pptx", data), "[Diapositivo 1]\nPorto\n2026\n[Diapositivo 2]\nFim\n")
        del data["ppt/presentation.xml"]
        self.assertTrue(self.read("PPTX", data).startswith("[Diapositivo 1]\nFim"))

    def test_opendocument(self):
        for kind, body, expected in (
            ("odt", "<text:p>Olá <text:span>mundo</text:span>!</text:p>", "Olá mundo!"),
            ("odp", "<page><frame><text:p>Ideias<line-break/>Notas</text:p></frame></page>", "Ideias\nNotas"),
            ("ods", '<table-row><table-cell><text:p>Preço</text:p></table-cell>'
                    '<table-cell formula="IGNORAR" value="45"/></table-row>', "Preço\t45"),
        ):
            with self.subTest(kind=kind):
                xml = '<document xmlns:text="text"><body><scripts>IGNORAR</scripts>' + body + '</body></document>'
                self.assertEqual(self.read(kind, {"content.xml": xml}).strip(), expected)

    def test_epub_reading_order(self):
        data = {
            "META-INF/container.xml": '<container><rootfile full-path="Book/Content.opf"/></container>',
            "Book/Content.opf": '<package><manifest>'
                '<item id="a" href="cap%201.xhtml" media-type="application/xhtml+xml"/>'
                '<item id="b" href="cap2.xhtml" media-type="text/html"/>'
                '<item id="c" href="https://example.invalid/a" media-type="text/html"/>'
                '</manifest><spine><itemref idref="b"/><itemref idref="c"/><itemref idref="a"/></spine></package>',
            "Book/cap 1.xhtml": '<html><body><p>Final.</p></body></html>',
            "Book/cap2.xhtml": '<!DOCTYPE html><html><head><title>Metadados</title></head>'
                              '<body><script>IGNORAR</script><p>A &amp; B.</p></body></html>',
        }
        self.assertEqual(self.read("epub", data).split(), ["A", "&", "B.", "Final."])

    def test_mail_excludes_attachments(self):
        message = EmailMessage()
        message["Subject"] = "Próxima reunião"
        message.set_content("Às 11 horas.")
        message.add_alternative("<p>Versão alternativa</p>", subtype="html")
        message.add_attachment("Não incluir", filename="notas.txt")
        self.assertEqual(self.read("eml", message.as_bytes()).strip(), "Assunto: Próxima reunião\nÀs 11 horas.")
        html = EmailMessage()
        html.set_content('<html><style>css</style><img src="https://example.invalid/pixel"><p>Oi!</p></html>',
                         subtype="html")
        self.assertEqual(self.read("eml", html.as_bytes()).strip(), "Oi!")

    def test_notebook_and_more_text(self):
        book = {"cells": [{"cell_type": "code", "source": ["print(", "123)"], "outputs": ["IGNORAR"]},
                          {"cell_type": "markdown", "source": "Conclusão"}]}
        text = self.read("ipynb", json.dumps(book).encode())
        self.assertIn("print(123)", text)
        self.assertIn("Conclusão", text)
        self.assertNotIn("IGNORAR", text)
        for extension in ("ASs", "ics", "jsonc", "gpx", "mdown", "zig", "astro", "tf"):
            self.assertEqual(self.read(extension, "Exemplo".encode("utf-16")), "Exemplo")

    def test_rtf(self):
        self.assertEqual(self.read("rtf", rb"{\rtf1\ansi Bom dia\par Porto \'e7}"), "Bom dia\nPorto ç")
        self.assertRaises(ValueError, files.extract, self.document("rtf", b"texto"))

    def test_boundaries(self):
        self.assertRaises(ValueError, files.extract, self.document("ipynb", b'{"cells": null}'))
        self.assertRaises(ValueError, files.extract, self.document("tab", b"\x00\x01\x02"))
        self.assertRaises(ValueError, files.extract, self.document("jsonc", b"password=" + b"m" * 25))
        for xml in ["<!DOCTYPE doc><doc/>", "<!ENTITY data>", "<broken>",
                    "<doc>" * 200 + "</doc>" * 200]:
            self.assertRaises(ValueError, files.extract, self.document("ods", {"content.xml": xml}))
        doc = self.document("odt", {"content.xml": "<body><p>" + ("T" * 2048) + "</p></body>"})
        with patch.object(files, "MAX_XML", 1024):
            self.assertRaisesRegex(ValueError, "descomprimido", files.extract, doc)
        with patch.object(files, "MAX_TEXT", 1024):
            self.assertRaisesRegex(ValueError, "600 000", files.extract, doc)

if __name__ == "__main__":
    unittest.main()
