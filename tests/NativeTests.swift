// A partir da pasta do projeto, com build-test já criada
// xcrun swiftc -swift-version 5 -target arm64-apple-macosx26.0 -parse-as-library -D ORCHARD_MEDIA_TESTS Mac.swift tests/NativeTests.swift -o build-test/NativeTests
// build-test/NativeTests
import AppKit
import CoreText
import Foundation
import ImageIO
import PDFKit
import UniformTypeIdentifiers

// Sem iniciar a aplicação, usar a área de transferência ou aceder ao histórico.
@main private struct NativeTests {
    static func main() throws {
        let w = 1152, h = 448
        let image = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w * 4,
                              space: CGColorSpace(name: CGColorSpace.sRGB)!,
                              bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)!
        image.setFillColor(red: 1, green: 1, blue: 1, alpha: 1)
        image.fill(CGRect(x: 0, y: 0, width: w, height: h))
        image.setFillColor(red: 0, green: 0, blue: 1, alpha: 1)
        image.fill(CGRect(x: 0, y: 0, width: 72, height: 72))
        image.setFillColor(red: 1, green: 0, blue: 0, alpha: 1)
        image.fill(CGRect(x: 0, y: h - 72, width: 72, height: 72))
        image.setFillColor(red: 0, green: 0, blue: 0, alpha: 1)
        image.textPosition = CGPoint(x: 80, y: 187)
        let font = CTFontCreateWithName("Helvetica" as CFString, 80, nil)
        let label = NSAttributedString(string: "ORCHARD FINAL TESTE",
                                       attributes: [NSAttributedString.Key(kCTFontAttributeName as String): font])
        CTLineDraw(CTLineCreateWithAttributedString(label), image)
        let pic = image.makeImage()!
        let buf = NSMutableData()
        let dst = CGImageDestinationCreateWithData(buf, UTType.png.identifier as CFString, 1, nil)!
        CGImageDestinationAddImage(dst, pic, nil)
        precondition(CGImageDestinationFinalize(dst))
        let bytes = buf as Data
        let fields = try Media.picture(bytes)
        let width = fields["rgbWidth"] as! Int, height = fields["rgbHeight"] as! Int
        let rgb = Data(base64Encoded: fields["rgb"] as! String)!
        precondition((fields["nativeText"] as! String).contains("ORCHARD"))
        precondition(width == 640 && height == 256 && rgb.count == width * height * 3)
        precondition(rgb[0] > 240 && rgb[2] < 15 && rgb[rgb.count - width * 3 + 2] > 240)
        let thumb = Data(base64Encoded: fields["thumb"] as! String)!
        let source = CGImageSourceCreateWithData(thumb as CFData, nil)!
        precondition(CGImageSourceCreateImageAtIndex(source, 0, nil)!.width == 180)
        let png = try DocumentExport.data(["image": bytes.base64EncodedString()], format: "png")
        precondition(png == bytes)
        precondition((try? Media.picture(Data("inválida".utf8))) == nil)
        precondition((try? DocumentExport.data(["image": "YQ=="], format: "png")) == nil)
        print("PASS · Imagem, OCR, RGB, miniatura e PNG")

        let dir = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: false)
        defer { try? FileManager.default.removeItem(at: dir) }
        let url = dir.appendingPathComponent("imagem.png")
        try bytes.write(to: url)
        let read = try Media.read(url.path)
        precondition((try? Media.read(url.path, limit: 1)) == nil)
        let circuit = "{\"format\":\"orchard-mesa\",\"name\":\"Reunião\"}"
        let exported = try DocumentExport.data(["text": circuit], format: "json")
        precondition(exported == Data(circuit.utf8))
        precondition(read == bytes)
        let link = dir.appendingPathComponent("atalho.png")
        try FileManager.default.createSymbolicLink(at: link, withDestinationURL: url)
        precondition((try? Media.read(link.path)) == nil)
        precondition((try? Media.read(dir.path)) == nil)
        let shelfBytes = try Media.read(url.path, library: true)
        precondition(shelfBytes == bytes)
        let hidden = dir.appendingPathComponent(".oculta.png")
        try bytes.write(to: hidden)
        precondition((try? Media.read(hidden.path, library: true)) == nil)
        precondition((try? Media.read(link.path, library: true)) == nil)
        let duplicate = dir.appendingPathComponent("ligacao.png")
        try FileManager.default.linkItem(at: url, to: duplicate)
        precondition((try? Media.read(duplicate.path, library: true)) == nil)
        print("PASS · Seleção de ficheiros regulares")

        let shelfImage = try Media.shelf(bytes, pdf: false)
        let ocr = shelfImage["nativePages"] as! [Message]
        precondition(shelfImage.count == 1 && ocr.count == 1 && ocr[0].count == 3)
        precondition(ocr[0]["page"] as? Int == 0 && ocr[0]["ocr"] as? Bool == true)
        precondition((ocr[0]["text"] as! String).contains("ORCHARD"))
        precondition((try? Media.shelf(bytes, pdf: false, cancelled: { true })) == nil)
        precondition((try? Media.shelf(Data("inválida".utf8), pdf: false)) == nil)
        print("PASS · Biblioteca com OCR sem guardar os píxeis")

        let scan = NSMutableData()
        var page = CGRect(x: 0, y: 0, width: w, height: h)
        let context = CGContext(consumer: CGDataConsumer(data: scan as CFMutableData)!, mediaBox: &page, nil)!
        context.beginPDFPage(nil)
        context.draw(pic, in: page)
        context.endPDFPage()
        context.closePDF()
        let scans = try Media.pdf(scan as Data)!
        precondition(scans["ocr"] as? Bool == true)
        precondition((scans["nativeText"] as! String).contains("ORCHARD"))
        print("PASS · PDF digitalizado")

        let input = "# Rotina 💻\n\n## Utilizador\n\n"
            + String(repeating: "Uma mensagem com acentos em português.\n\n", count: 190)
            + "FIM_ORCHARD."
        let md = try DocumentExport.data(["text": input], format: "md")
        precondition(md == Data(input.utf8))
        let pdf = try DocumentExport.data(["text": input], format: "pdf")
        let document = PDFDocument(data: pdf)!
        let parsed = try Media.pdf(pdf)!
        let original = parsed["nativeText"] as! String
        precondition(document.pageCount > 2 && parsed["ocr"] as? Bool == false)
        precondition(original.contains("FIM_ORCHARD."))
        precondition(original.components(separatedBy: "português").count == 191)
        print("PASS · Markdown e PDF de \(document.pageCount) páginas")

        let ordered = try Media.shelf(pdf, pdf: true)["nativePages"] as! [Message]
        precondition(ordered.count == document.pageCount)
        for (i, section) in ordered.enumerated() {
            precondition(section["page"] as? Int == i+1 && section["ocr"] as? Bool == false)
            precondition(section["text"] as? String == document.page(at: i)?.string?
                .trimmingCharacters(in: .whitespacesAndNewlines))
        }
        var checks = 0
        let cancelled = try? Media.shelf(pdf, pdf: true, cancelled: { checks += 1; return checks > 2 })
        precondition(cancelled == nil && checks == 3)
        precondition((try? Media.shelf(Data("inválido".utf8), pdf: true)) == nil)

        // Página 1 com um rótulo falso no texto. Página 2 vazia e página 3 digitalizada.
        let mixed = NSMutableData()
        let writer = CGContext(consumer: CGDataConsumer(data: mixed as CFMutableData)!, mediaBox: &page, nil)!
        writer.beginPDFPage(nil)
        writer.textPosition = CGPoint(x: 80, y: 180)
        let marker = NSAttributedString(string: "[Página 57]", attributes: [NSAttributedString.Key(kCTFontAttributeName as String): font])
        CTLineDraw(CTLineCreateWithAttributedString(marker), writer)
        writer.endPDFPage()
        writer.beginPDFPage(nil)
        writer.endPDFPage()
        writer.beginPDFPage(nil)
        writer.draw(pic, in: page)
        writer.endPDFPage()
        writer.closePDF()
        let scanned = try Media.shelf(mixed as Data, pdf: true)["nativePages"] as! [Message]
        precondition(scanned.count == 2 && scanned[0]["page"] as? Int == 1)
        precondition((scanned[0]["text"] as! String).contains("[Página 57]"))
        precondition(scanned[0]["ocr"] as? Bool == false)
        precondition(scanned[1]["page"] as? Int == 3 && scanned[1]["ocr"] as? Bool == true)
        precondition((scanned[1]["text"] as! String).contains("ORCHARD"))
        print("PASS · Página física, rótulo no texto, página em branco e digitalização")
    }
}
