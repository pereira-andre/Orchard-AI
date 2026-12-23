"""Executar com python -I -B tests/test_files.py. Usa apenas dados temporários."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import files


def pdf():
    text = b"BT /F1 14 Tf 10 100 Td (Orchard teste PDF) Tj ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(text), text),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    content = b"%PDF-1.4\n"
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(content))
        content += b"%d 0 obj\n%s\nendobj\n" % (i, obj)
    xref = len(content)
    content += b"xref\n0 6\n0000000000 65535 f \n"
    content += b"".join(b"%010d 00000 n \n" % x for x in offsets)
    return content + b"trailer << /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % xref


class Files(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        home = Path(temp.name).resolve()
        self.root = home / "Trabalho"
        self.root.mkdir()
        self.backups = home / "App" / "Backups"
        self.enterContext(patch.object(files, "BACKUPS", self.backups))
        self.outside = home / "amostra.txt"
        self.outside.write_text("exterior áé", encoding="utf-8")

    def read(self, path, start=1):
        return files.run_tool(str(self.root), "read_file", {"path": path, "start_line": start})

    def prepare(self, path, content="alteração"):
        return files.prepare_write(str(self.root), {"path": path, "content": content})

    def apply(self, proposal):
        return files.apply_write(str(self.root), proposal)

    def test_extract_docx(self):
        path = self.root / "texto.docx"
        with ZipFile(path, "w") as archive:
            archive.writestr("word/document.xml", '<w:document xmlns:w="x"><w:p><w:r><w:t>Olá </w:t></w:r>'
                             '<w:r><w:t>Mac</w:t><w:br/><w:t>M1</w:t></w:r></w:p></w:document>')
        self.assertEqual(self.read("texto.docx"), "Olá Mac\nM1\n")
        self.assertRaises(ValueError, self.prepare, "texto.docx")

    def test_extract_xlsx(self):
        path = self.root / "tabela.xlsx"
        with ZipFile(path, "w") as archive:
            archive.writestr("xl/workbook.xml", '<workbook xmlns:r="x"><sheets><sheet name="Despesa" r:id="r1"/></sheets></workbook>')
            archive.writestr("xl/_rels/workbook.xml.rels", '<Relationships><Relationship Id="r1" Target="/xl/worksheets/sheet1.xml"/></Relationships>')
            archive.writestr("xl/sharedStrings.xml", '<sst><si><t>Depósito</t></si></sst>')
            archive.writestr("xl/worksheets/sheet1.xml", '<worksheet><sheetData><row><c r="A1" t="s"><v>0</v></c>'
                             '<c r="B1"><v>23</v></c><c r="C1" t="inlineStr"><is><t>sim</t></is></c>'
                             '<c r="D1"><f>B1+1</f><v>24</v></c></row></sheetData></worksheet>')
        self.assertEqual(files.extract(path), "[Folha Despesa]\nA1=Depósito\tB1=23\tC1=sim\tD1=24\n")

    def test_extract_pdf(self):
        path = self.root / "amostra.pdf"
        path.write_bytes(pdf())
        self.assertIn("Orchard teste PDF", files.extract(path))
        path.write_bytes(b"PDF ilegivel")
        self.assertRaises(ValueError, files.extract, path)

    def test_csv_and_outside(self):
        self.assertEqual(files.extract(self.outside), "exterior áé")
        path = self.root / "frota.csv"
        path.write_bytes("Verão;Ação\r\nSim;Não".encode("cp1252"))
        self.assertEqual(files.extract(path), "Verão;Ação\nSim;Não")

    def test_malformed_office(self):
        path = self.root / "relatorio.docx"
        for xml in ["<mal", b"\x00", "<!DOCTYPE a><root/>", "<!ENTITY data>"]:
            with ZipFile(path, "w") as archive:
                archive.writestr("word/document.xml", xml)
            self.assertRaises(ValueError, files.extract, path)
        path.write_text("falso")
        self.assertRaises(ValueError, files.extract, path)

    def test_lexical(self):
        text = ("Outra informação sobre o mar.\n" * 550 +
                "Em Setúbal há exatamente 42 rebocadores.\n" + "Mais observações.\n" * 300)
        for size in (280, 720, 1275, 8000):
            excerpt = files.select_context(text, "Quantos rebocadores em Setubal?", size)
            self.assertIn("42", excerpt)
            self.assertLessEqual(len(excerpt), size)
        self.assertEqual(files.select_context("abc", "", 4), "abc")
        self.assertEqual(files.select_context(text, "", 0), "")
        excerpt = files.select_context("inicio" + "A" * 8000 + "fim", "resume o documento", 1000)
        self.assertIn("inicio", excerpt)
        self.assertIn("fim", excerpt)
        sentence = "Relatório semanal. " * 152 + "alfândega" + " Saldo diário." * 255
        self.assertIn("alfândega", files.select_context(sentence, "ALFANDEGA", 8000 // 2))

    def test_bounds(self):
        path = self.root / "grande.txt"
        path.write_bytes(b"x" * (files.MAX_TEXT + 1))
        self.assertRaises(ValueError, self.read, "grande.txt")
        self.assertRaises(ValueError, self.prepare, "grande.txt")
        self.assertRaises(ValueError, self.prepare, "novo.txt", "a" * (files.MAX_WRITE + 1))
        path.write_bytes(b"\x00\x01bin")
        self.assertRaises(ValueError, self.read, "grande.txt")
        self.assertRaises(ValueError, self.prepare, "grande.txt")
        path.write_text("\n".join(f"linha{i:05}" for i in range(1500)))
        self.assertLessEqual(len(self.read("grande.txt")), files.MAX_READ)
        self.assertIn("linha01499", self.read("grande.txt", 1500))
        self.assertRaises(ValueError, self.read, "grande.txt", 1501)
        self.assertRaises(ValueError, self.read, "grande.txt", 0)

    def test_create_and_update(self):
        (self.root / "Projeto").mkdir()
        path = self.root / "Projeto" / "Notas.txt"
        create = self.prepare("Projeto/Notas.txt", "Olá\n")
        self.assertFalse(path.exists())
        self.assertFalse(create["exists"])
        self.assertIn("+Olá", create["diff"])
        self.apply(json.loads(json.dumps(create)))
        self.assertEqual(path.read_text(), "Olá\n")
        self.assertRaises(ValueError, self.apply, create)
        path.chmod(0o640)
        update = self.prepare("Projeto/Notas.txt", "Bom dia\n")
        self.assertIn("-Olá", update["diff"])
        self.assertIn("+Bom dia", update["diff"])
        self.assertTrue(update["exists"])
        self.assertFalse(self.backups.exists())
        self.apply(update)
        self.assertEqual(path.stat().st_mode & 0o777, 0o640)
        self.assertEqual(self.read("Projeto/Notas.txt"), "Bom dia\n")
        self.assertEqual([p.read_text() for p in self.backups.iterdir()], ["Olá\n"])
        self.assertEqual(list(path.parent.glob(".orchard-*")), [])

    def test_content_and_encoding(self):
        path = self.root / "anotacao.md"
        path.write_bytes(b"\xef\xbb\xbfAntes\r\n")
        self.apply(self.prepare("anotacao.md", "Depois\n"))
        self.assertEqual(path.read_bytes(), b"\xef\xbb\xbfDepois\r\n")
        self.assertRaises(ValueError, self.prepare, "anotacao.md", "\n")
        self.assertRaises(ValueError, self.prepare, "anotacao.md", "abc\x00")
        self.assertRaises(ValueError, self.prepare, "anotacao.md", "Depois\n")
        self.assertRaises(ValueError, self.prepare, "anotacao.md", "key=sk-" + "0" * 48)
        path.chmod(0o400)
        self.assertRaises(ValueError, self.prepare, "anotacao.md")

    def test_conflict(self):
        path = self.root / "texto.md"
        create = self.prepare("texto.md")
        path.write_text("UMA")
        self.assertRaises(ValueError, self.apply, create)
        update = self.prepare("texto.md")
        self.assertRaises(ValueError, self.apply, dict(update, content="outra"))
        path.write_text("DUAS")
        self.assertRaises(ValueError, self.apply, update)
        self.assertEqual(path.read_text(), "DUAS")
        self.assertFalse(self.backups.exists())

    def test_folder_replaced(self):
        parent = self.root / "projeto"
        parent.mkdir()
        change = self.prepare("projeto/novo.md")
        parent.rename(self.root / "anterior")
        parent.mkdir()
        self.assertRaises(ValueError, self.apply, change)
        parent.rmdir()
        parent.symlink_to(self.root.parent)
        self.assertRaises(ValueError, self.apply, change)
        self.assertFalse((parent / "novo.md").exists())

    def test_backup_failure(self):
        path = self.root / "escrito.md"
        path.write_text("Manter o texto")
        original = self.prepare("escrito.md")
        with patch.object(files, "_backup", side_effect=PermissionError):
            self.assertRaises(ValueError, self.apply, original)
        self.assertEqual(path.read_text(), "Manter o texto")
        self.assertEqual(list(self.root.iterdir()), [path])

    def test_shortcut_replaced(self):
        path = self.root / "em-curso.md"
        path.write_text("Original")
        change = self.prepare("em-curso.md")
        path.unlink()
        path.symlink_to(self.outside)
        self.assertRaises(ValueError, self.apply, change)
        self.assertEqual(self.outside.read_text(), "exterior áé")

    def test_private_paths(self):
        for hidden in [".env", ".htaccess", "secrets.txt", "id_rsa", "chaves.txt", "privado",
                       ".git", "service-credentials.json", "API_Key.txt", "word.xlsx.lnk", "dados.bin"]:
            (self.root / hidden).write_bytes(b"123")
            self.assertRaises(ValueError, self.read, hidden)
            self.assertRaises(ValueError, self.prepare, hidden)
        path = self.root / "visivel.txt"
        path.write_text("a")
        (self.root / "atalho.txt").symlink_to(self.outside)
        os.link(self.outside, self.root / "ligacao.txt")
        os.mkfifo(self.root / "cano.txt")
        (self.root / "ponte").symlink_to(self.root.parent)
        self.assertEqual(files.run_tool(str(self.root), "list_files", {}), "visivel.txt")
        for invalid in ["../amostra.txt", "/etc/passwd", str(self.outside), "ponte/amostra.txt",
                        "atalho.txt", "ligacao.txt", "cano.txt", "x//file.md", "x/../file.md",
                        "./.git/test.md", "abc\\def.txt", "", "a\nb.txt", "a\u202eb.txt", " .env"]:
            self.assertRaises(ValueError, self.read, invalid)
            self.assertRaises(ValueError, self.prepare, invalid)
        self.assertEqual(self.outside.read_text(), "exterior áé")
        self.assertRaises(ValueError, files.run_tool, str(self.root), "write_file", {})


if __name__ == "__main__":
    unittest.main()
