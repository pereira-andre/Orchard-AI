import AppKit
import AVFoundation
import Foundation
import Speech
import WebKit

private typealias Message = [String: Any]
private let resources = Bundle.main.resourceURL!
private let indexPage = resources.appendingPathComponent("ui/index.html")

// A janela mantém o evento original enquanto o WebKit processa o mousedown.
@MainActor private final class OrchardWindow: NSWindow {
    private var initialClick: NSEvent?
    override func sendEvent(_ event: NSEvent) {
        if event.type == .leftMouseDown { initialClick = event }
        if event.type == .leftMouseUp { initialClick = nil }
        super.sendEvent(event)
    }
    func startDrag() {
        guard let click = initialClick, NSEvent.pressedMouseButtons & 1 != 0 else { return }
        initialClick = nil
        performDrag(with: click)
    }
}

// Entrega caminhos escolhidos no Finder, impedindo a navegação ao largar um ficheiro.
@MainActor private final class OrchardView: WKWebView {
    var onDrop: (([String]) -> Void)?
    private func accepts(_ sender: NSDraggingInfo) -> Bool {
        sender.draggingPasteboard.availableType(from: [.fileURL]) != nil
    }
    override func draggingEntered(_ sender: NSDraggingInfo) -> NSDragOperation {
        accepts(sender) ? .copy : []
    }
    override func draggingUpdated(_ sender: NSDraggingInfo) -> NSDragOperation {
        accepts(sender) ? .copy : []
    }
    override func prepareForDragOperation(_ sender: NSDraggingInfo) -> Bool {
        accepts(sender)
    }
    override func performDragOperation(_ sender: NSDraggingInfo) -> Bool {
        guard let files = sender.draggingPasteboard.readObjects(
            forClasses: [NSURL.self], options: [.urlReadingFileURLsOnly: true]
        ) as? [URL], !files.isEmpty else { return false }
        onDrop?(files.filter(\.isFileURL).map(\.path))
        return true
    }
}

// Protocolo JSON por linhas em pipes privados. A interface e a escrita no pipe
// têm filas separadas para continuarem a responder durante pedidos grandes.
@MainActor private final class Service {
    private var process: Process?
    private var pipe: FileHandle?
    private let writer = DispatchQueue(label: "local.orchardworks.orchard-ai.input")
    private var pending: [String: Any] = [:]
    private var isClosing = false
    var emit: ((Message) -> Void)?
    private static let unavailable = "Não foi possível iniciar o serviço local. Verifica a instalação do MLX."

    private func start() throws {
        let p = Process()
        let input = Pipe(), output = Pipe()
        let base = FileManager.default.homeDirectoryForCurrentUser
            .appendingPathComponent("Library/Application Support/Orchard Works/Pilotagem/v4")
        p.executableURL = base.appendingPathComponent("mlx/bin/python")
        p.arguments = ["-I", "-B", "-u", resources.appendingPathComponent("service.py").path]
        p.currentDirectoryURL = resources
        p.standardInput = input
        p.standardOutput = output
        var env = [
            "PATH": "/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin",
            "HOME": NSHomeDirectory(), "LANG": "pt_PT.UTF-8",
            "TMPDIR": NSTemporaryDirectory(), "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1",
            "TOKENIZERS_PARALLELISM": "false"
        ]
        #if DEBUG
        for (k, v) in ProcessInfo.processInfo.environment where k.hasPrefix("ORCHARD_") {
            env[k] = v
        }
        #endif
        p.environment = env
        try p.run()
        process = p
        pipe = input.fileHandleForWriting
        let reader = output.fileHandleForReading
        DispatchQueue.global(qos: .userInitiated).async { [weak self] in
            var buffer = Data()
            // Só descodificar ao receber a linha toda, mesmo quando um carácter
            // UTF-8 atravessa duas leituras do pipe.
            while true {
                let data = reader.availableData
                if data.isEmpty { break }
                buffer.append(data)
                while let end = buffer.firstIndex(of: 10) {
                    let line = buffer[..<end]
                    if let obj = try? JSONSerialization.jsonObject(with: line) as? Message {
                        DispatchQueue.main.async { [weak self] in self?.receive(obj, from: p) }
                    }
                    buffer.removeSubrange(...end)
                }
                if buffer.count > 128 * 1024 * 1024 { break }
            }
            try? reader.close()
            DispatchQueue.main.async { [weak self] in self?.disconnected(p) }
        }
    }

    private func receive(_ obj: Message, from p: Process) {
        guard process === p, !isClosing else { return }
        if let id = obj["id"], obj["event"] == nil {
            pending.removeValue(forKey: String(describing: id))
        }
        emit?(obj)
    }

    private func disconnected(_ p: Process) {
        guard process === p, !isClosing else { return }
        if p.isRunning { p.terminate() }
        process = nil
        pipe = nil
        let error = "O serviço local parou. Volta a tentar."
        for id in pending.values { emit?(["id": id, "error": error]) }
        pending.removeAll()
        emit?(["event": "backendError", "error": error])
    }

    func send(_ obj: Message) {
        guard !isClosing else { return }
        let id = obj["id"] ?? NSNull()
        do {
            var data = try JSONSerialization.data(withJSONObject: obj)
            data.append(10)
            if process == nil { try start() }
            guard let p = process, let handle = pipe else { throw CocoaError(.fileNoSuchFile) }
            if obj["id"] != nil { pending[String(describing: id)] = id }
            let bytes = data
            writer.async { [weak self] in
                do { try handle.write(contentsOf: bytes) }
                catch { DispatchQueue.main.async { [weak self] in self?.disconnected(p) } }
            }
        } catch { emit?(["id": id, "error": Self.unavailable]) }
    }

    func close() {
        isClosing = true
        guard let p = process else { return }
        let handle = pipe
        writer.async { try? handle?.close() }
        // O serviço encerra também o motor MLX ao receber o fim do pipe.
        for _ in 0..<50 where p.isRunning { usleep(20_000) }
        if p.isRunning { p.terminate() }
        // A rotina de encerramento aguarda o motor até dois segundos.
        for _ in 0..<130 where p.isRunning { usleep(20_000) }
        if p.isRunning { kill(p.processIdentifier, SIGKILL) }
    }
}

// O áudio só existe na memória desta aplicação. A conversão é feita no fim,
// sem escrever no disco ou usar um reconhecedor de voz remoto.
private final class Recording: @unchecked Sendable {
    private let capture = AVAudioEngine()
    private let lock = NSLock()
    private var samples = [Float]()
    private var rate: Double = 0

    func start() throws {
        let node = capture.inputNode
        let format = node.outputFormat(forBus: 0)
        guard format.channelCount > 0, format.sampleRate > 0,
              format.commonFormat == .pcmFormatFloat32, !format.isInterleaved else {
            throw CocoaError(.fileReadUnsupportedScheme)
        }
        rate = format.sampleRate
        let maximum = Int(rate * 29)
        samples.reserveCapacity(maximum)
        node.installTap(onBus: 0, bufferSize: 4096, format: format) { [weak self] buffer, _ in
            guard let self, let channel = buffer.floatChannelData?[0] else { return }
            self.lock.lock()
            let n = min(maximum - self.samples.count, Int(buffer.frameLength))
            if n > 0 { self.samples.append(contentsOf: UnsafeBufferPointer(start: channel, count: n)) }
            self.lock.unlock()
        }
        do { try capture.start() }
        catch { node.removeTap(onBus: 0); throw error }
    }

    func stop() {
        capture.stop()
        capture.inputNode.removeTap(onBus: 0)
    }

    func transcript() async throws -> String {
        let pcm = lock.withLock { samples }
        guard pcm.count > Int(rate / 10),
              let inputFormat = AVAudioFormat(standardFormatWithSampleRate: rate, channels: 1),
              let outputFormat = AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: 16_000,
                                               channels: 1, interleaved: false),
              let source = AVAudioPCMBuffer(pcmFormat: inputFormat, frameCapacity: AVAudioFrameCount(pcm.count)),
              let destination = AVAudioPCMBuffer(pcmFormat: outputFormat, frameCapacity: 480_000),
              let converter = AVAudioConverter(from: inputFormat, to: outputFormat) else { return "" }
        source.frameLength = source.frameCapacity
        pcm.withUnsafeBufferPointer { values in
            source.floatChannelData![0].update(from: values.baseAddress!, count: values.count)
        }
        var error: NSError?
        let input = AudioInput(source)
        let result = converter.convert(to: destination, error: &error) { requested, status in
            input.next(requested, status)
        }
        guard result != .error, destination.frameLength > 0 else { return "" }
        let transcriber = SpeechTranscriber(locale: Locale(identifier: "pt_PT"), preset: .transcription)
        let analyzer = SpeechAnalyzer(modules: [transcriber])
        let output = Task {
            var text = ""
            for try await part in transcriber.results where part.isFinal {
                text += String(part.text.characters)
            }
            return text.trimmingCharacters(in: .whitespacesAndNewlines)
        }
        do {
            let stream = AsyncStream<AnalyzerInput> { values in
                values.yield(AnalyzerInput(buffer: destination))
                values.finish()
            }
            _ = try await analyzer.analyzeSequence(stream)
            try await analyzer.finalizeAndFinishThroughEndOfInput()
            return try await output.value
        } catch {
            output.cancel()
            throw error
        }
    }

    private final class AudioInput: @unchecked Sendable {
        private let buffer: AVAudioPCMBuffer
        private var position: AVAudioFrameCount = 0
        init(_ value: AVAudioPCMBuffer) { buffer = value }
        func next(_ count: AVAudioPacketCount, _ status: UnsafeMutablePointer<AVAudioConverterInputStatus>) -> AVAudioBuffer? {
            let frames = min(count, buffer.frameLength - position)
            guard frames > 0, let chunk = AVAudioPCMBuffer(pcmFormat: buffer.format, frameCapacity: frames) else {
                status.pointee = .endOfStream
                return nil
            }
            chunk.frameLength = frames
            chunk.floatChannelData![0].update(from: buffer.floatChannelData![0] + Int(position), count: Int(frames))
            position += frames
            status.pointee = .haveData
            return chunk
        }
    }
}

@main @MainActor private final class OrchardApp: NSObject, NSApplicationDelegate, NSWindowDelegate,
        WKScriptMessageHandler, WKNavigationDelegate, @preconcurrency AVSpeechSynthesizerDelegate {
    private var window: OrchardWindow!
    private var web: OrchardView!
    private let service = Service()
    private let speaker = AVSpeechSynthesizer()
    private var reading: AVSpeechUtterance?
    private var recording: Recording?
    private var microphonePending = false
    private var chosenFiles = Set<String>()
    private var sourceLinks = Set<String>()
    private func registerSources(_ message: Message) {
        if let rows = message["sources"] as? [Message] {
            for row in rows {
                if let url = row["url"] as? String { sourceLinks.insert(url) }
            }
        }
        if let turn = message["turn"] as? Message, let meta = turn["meta"] as? Message { registerSources(meta) }
        if let records = message["records"] as? Message { registerSources(records) }
        if let turns = message["result"] as? [Message] {
            for turn in turns { if let meta = turn["meta"] as? Message { registerSources(meta) } }
        }
    }
    private var chosenFolder: String?
    private var projectFolders = [String: String]()

    static func main() {
        signal(SIGPIPE, SIG_IGN)
        let app = NSApplication.shared
        let delegate = OrchardApp()
        app.delegate = delegate
        #if DEBUG
        app.setActivationPolicy(ProcessInfo.processInfo.environment["ORCHARD_TEST_HIDDEN"] == "1" ? .prohibited : .regular)
        #else
        app.setActivationPolicy(.regular)
        #endif
        withExtendedLifetime(delegate) { app.run() }
    }

    private func installMenu() {
        let bar = NSMenu()
        func menu(_ title: String) -> NSMenu {
            let item = bar.addItem(withTitle: title, action: nil, keyEquivalent: "")
            item.submenu = NSMenu(title: title)
            return item.submenu!
        }
        let app = menu("Orchard AI")
        app.addItem(withTitle: "Acerca do Orchard AI", action: #selector(NSApplication.orderFrontStandardAboutPanel(_:)), keyEquivalent: "")
        app.addItem(.separator())
        app.addItem(withTitle: "Definições…", action: #selector(settings), keyEquivalent: ",").target = self
        app.addItem(.separator())
        app.addItem(withTitle: "Ocultar Orchard AI", action: #selector(NSApplication.hide(_:)), keyEquivalent: "h")
        app.addItem(withTitle: "Sair do Orchard AI", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        let file = menu("Ficheiro")
        file.addItem(withTitle: "Nova conversa", action: #selector(newConversation), keyEquivalent: "n").target = self
        file.addItem(withTitle: "Fechar janela", action: #selector(NSWindow.performClose(_:)), keyEquivalent: "w")
        let edit = menu("Edição")
        edit.addItem(withTitle: "Desfazer", action: NSSelectorFromString("undo:"), keyEquivalent: "z")
        edit.addItem(withTitle: "Refazer", action: NSSelectorFromString("redo:"), keyEquivalent: "Z")
        edit.addItem(.separator())
        edit.addItem(withTitle: "Cortar", action: #selector(NSText.cut(_:)), keyEquivalent: "x")
        edit.addItem(withTitle: "Copiar", action: #selector(NSText.copy(_:)), keyEquivalent: "c")
        edit.addItem(withTitle: "Colar", action: #selector(NSText.paste(_:)), keyEquivalent: "v")
        edit.addItem(withTitle: "Selecionar tudo", action: #selector(NSText.selectAll(_:)), keyEquivalent: "a")
        let windows = menu("Janela")
        windows.addItem(withTitle: "Minimizar", action: #selector(NSWindow.performMiniaturize(_:)), keyEquivalent: "m")
        windows.addItem(withTitle: "Ampliar", action: #selector(NSWindow.performZoom(_:)), keyEquivalent: "")
        windows.addItem(withTitle: "Ecrã completo", action: #selector(NSWindow.toggleFullScreen(_:)), keyEquivalent: "f")
            .keyEquivalentModifierMask = [.command, .control]
        NSApp.windowsMenu = windows
        NSApp.mainMenu = bar
    }

    @objc private func newConversation() { showWindow(); emit(["event": "new"]) }
    @objc private func settings() { showWindow(); emit(["event": "settings"]) }

    func applicationDidFinishLaunching(_ notification: Notification) {
        installMenu()
        speaker.delegate = self
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .nonPersistent()
        config.preferences.javaScriptCanOpenWindowsAutomatically = false
        config.userContentController.add(self, name: "orchard")
        #if DEBUG
        config.userContentController.add(self, name: "test")
        #endif
        let screen = NSScreen.main?.visibleFrame.size ?? NSSize(width: 1160, height: 780)
        let frame = NSRect(x: 0, y: 0, width: min(1160, screen.width - 20), height: min(780, screen.height - 16))
        window = OrchardWindow(contentRect: frame,
            styleMask: [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView],
            backing: .buffered, defer: false)
        window.title = "Orchard AI"
        window.titleVisibility = .hidden
        window.titlebarAppearsTransparent = true
        window.isReleasedWhenClosed = false
        window.delegate = self
        window.tabbingMode = .disallowed
        window.contentMinSize = NSSize(width: 790, height: 550)
        window.backgroundColor = NSColor(srgbRed: 243/255, green: 244/255, blue: 242/255, alpha: 1)
        window.center()
        window.setFrameAutosaveName("OrchardAI")
        web = OrchardView(frame: frame, configuration: config)
        web.underPageBackgroundColor = window.backgroundColor
        web.navigationDelegate = self
        web.registerForDraggedTypes([.fileURL])
        web.onDrop = { [weak self] paths in
            self?.chosenFiles.formUnion(paths)
            self?.emit(["event": "drop", "paths": paths])
        }
        service.emit = { [weak self] message in
            if let result = message["result"] as? Message, let projects = result["projects"] as? [Message] {
                var existing = [String: String]()
                for item in projects {
                    if let id = item["id"] as? String { existing[id] = item["folder"] as? String }
                }
                self?.projectFolders = existing
            }
            self?.registerSources(message)
            self?.emit(message)
        }
        window.contentView = web
        web.loadFileURL(indexPage, allowingReadAccessTo: indexPage.deletingLastPathComponent())
        showWindow()
    }

    private func showWindow() {
        #if DEBUG
        if NSApp.activationPolicy() == .prohibited { window.orderOut(nil); return }
        #endif
        if window.isMiniaturized { window.deminiaturize(nil) }
        window.makeKeyAndOrderFront(nil)
        NSApp.activate()
    }

    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        showWindow()
        return true
    }

    func windowWillClose(_ notification: Notification) {
        stopVoice()
        if let mic = recording {
            mic.stop()
            recording = nil
        }
    }

    func applicationWillTerminate(_ notification: Notification) {
        stopVoice()
        recording?.stop()
        service.close()
    }

    private func isPage(_ url: URL?) -> Bool {
        guard let url, url.isFileURL else { return false }
        return url.standardizedFileURL.path == indexPage.standardizedFileURL.path
    }

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        let allowed = action.targetFrame?.isMainFrame == true && isPage(action.request.url)
        decisionHandler(allowed ? .allow : .cancel)
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        stopVoice()
        recording?.stop()
        recording = nil
        web.loadFileURL(indexPage, allowingReadAccessTo: indexPage.deletingLastPathComponent())
    }

    private func emit(_ obj: Message) {
        // Os dados nunca são inseridos no código JavaScript.
        web.callAsyncJavaScript("window.receive(payload)", arguments: ["payload": obj],
                                in: nil, in: .page, completionHandler: nil)
    }

    private func ok(_ id: Any, _ value: Any = true) { emit(["id": id, "result": value]) }
    private func fail(_ id: Any, _ message: String) { emit(["id": id, "error": message]) }

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        guard message.frameInfo.isMainFrame, isPage(message.frameInfo.request.url) else { return }
        #if DEBUG
        if message.name == "test" { test(message.body); return }
        #endif
        guard let obj = message.body as? Message, let action = obj["action"] as? String else { return }
        let id = obj["id"] ?? NSNull()
        let text = obj["text"] as? String ?? ""
        switch action {
        case "drag": window.startDrag()
        case "pickFiles", "pickFolder": choose(folder: action == "pickFolder", id: id)
        case "copy":
            let pasteboard = NSPasteboard.general
            pasteboard.clearContents()
            if pasteboard.setString(text, forType: .string) { ok(id) }
            else { fail(id, "Não consegui copiar o texto.") }
        case "openSource":
            guard let raw = obj["url"] as? String, sourceLinks.contains(raw),
                  let url = URL(string: raw), url.scheme == "https", url.host != nil,
                  url.user == nil, url.password == nil, url.port == nil || url.port == 443,
                  NSWorkspace.shared.open(url) else {
                fail(id,"Não foi possível abrir esta fonte no navegador.")
                return
            }
            ok(id)
        case "speak": speak(text, id: id)
        case "stopSpeak": stopVoice(); ok(id)
        case "record": startRecording(id)
        case "stopRecord": stopRecording(id)
        case "attach":
            #if !DEBUG
            guard let path = obj["path"] as? String, chosenFiles.remove(path) != nil else {
                fail(id, "Escolhe o anexo no Finder ou arrasta-o para esta janela.")
                return
            }
            #endif
            service.send(obj)
        case "project":
            #if !DEBUG
            if let folder = obj["folder"] as? String, !folder.isEmpty {
                let previous = (obj["pid"] as? String).flatMap { projectFolders[$0] }
                guard folder == folder.trimmingCharacters(in: .whitespacesAndNewlines),
                      folder == previous || folder == chosenFolder else {
                    fail(id, "Escolhe a pasta do projeto no Finder.")
                    return
                }
            }
            #endif
            service.send(obj)
        default: service.send(obj)
        }
    }

    private func choose(folder: Bool, id: Any) {
        let panel = NSOpenPanel()
        panel.canChooseDirectories = folder
        panel.canChooseFiles = !folder
        panel.allowsMultipleSelection = !folder
        panel.canCreateDirectories = folder
        panel.prompt = folder ? "Escolher pasta" : "Anexar"
        panel.beginSheetModal(for: window) { [weak self] response in
            let paths = response == .OK ? panel.urls.map(\.path) : []
            if folder {
                if let path = paths.first { self?.chosenFolder = path }
                self?.ok(id, paths.first ?? "")
            } else {
                self?.chosenFiles.formUnion(paths)
                self?.ok(id, paths)
            }
        }
    }

    private func speak(_ text: String, id: Any) {
        guard !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
              let voice = AVSpeechSynthesisVoice(identifier: "com.apple.voice.compact.pt-PT.Joana")
                ?? AVSpeechSynthesisVoice(language: "pt-PT") else {
            fail(id, "A voz portuguesa está indisponível.")
            return
        }
        stopVoice()
        let utterance = AVSpeechUtterance(string: text)
        utterance.voice = voice
        reading = utterance
        speaker.speak(utterance)
        ok(id)
    }

    private func stopVoice() {
        reading = nil
        speaker.stopSpeaking(at: .immediate)
    }

    func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didFinish utterance: AVSpeechUtterance) {
        if utterance === reading {
            reading = nil
            emit(["event": "speechEnded"])
        }
    }

    private func startRecording(_ id: Any) {
        guard !microphonePending, recording == nil else {
            fail(id, "Já está a decorrer uma gravação.")
            return
        }
        microphonePending = true
        Task { [self] in
            defer { microphonePending = false }
            let granted = await AVCaptureDevice.requestAccess(for: .audio)
            guard granted else {
                fail(id, "Ativa o microfone para o Orchard AI em Definições do Sistema → Privacidade e segurança → Microfone.")
                return
            }
            guard window.isVisible else { fail(id, "Gravação cancelada."); return }
            if reading != nil { stopVoice(); emit(["event": "speechEnded"]) }
            let mic = Recording()
            do {
                try mic.start()
                recording = mic
                ok(id)
                // Limite independente do temporizador da interface.
                DispatchQueue.main.asyncAfter(deadline: .now() + 29) { [weak self, weak mic] in
                    if let mic, self?.recording === mic {
                        mic.stop()
                        self?.recording = nil
                    }
                }
            } catch {
                fail(id, "Não foi possível iniciar o microfone. Verifica a entrada de som do Mac.")
            }
        }
    }

    private func stopRecording(_ id: Any) {
        guard let mic = recording else { fail(id, "Não há gravação em curso."); return }
        recording = nil
        mic.stop()
        Task {
            do {
                let text = try await mic.transcript()
                if text.isEmpty { fail(id, "Não percebi a frase. Volta a ditá-la.") }
                else { ok(id, text) }
            } catch {
                fail(id, "A transcrição local está indisponível. Verifica o ditado em português de Portugal no Mac.")
            }
        }
    }

    #if DEBUG
    private func reportTest(_ line: String) {
        FileHandle.standardOutput.write(Data((line + "\n").utf8))
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        guard let path = ProcessInfo.processInfo.environment["ORCHARD_TEST_JS"] else { return }
        do {
            let script = try String(contentsOfFile: path, encoding: .utf8)
            webView.evaluateJavaScript(script) { [weak self] _, error in
                if let error { self?.reportTest("Erro ao iniciar o teste: \(error)") }
            }
        } catch { reportTest("Não foi possível ler o teste local.") }
    }

    private func test(_ body: Any) {
        if let m = body as? Message, let ms = m["ms"] as? Int, let id = m["timer"] as? Int {
            DispatchQueue.main.asyncAfter(deadline: .now() + Double(ms)/1000.0) { [weak self] in
                self?.web.callAsyncJavaScript("window.testWake(timer)", arguments: ["timer": id], in: nil, in: .page, completionHandler: nil)
            }
            return
        }
        switch body as? String {
        case "QUIT": NSApp.terminate(nil)
        case "SCREENSHOT":
            guard let path = ProcessInfo.processInfo.environment["ORCHARD_TEST_SHOT"] else {
                reportTest("Falta ORCHARD_TEST_SHOT")
                return
            }
            let config = WKSnapshotConfiguration()
            config.afterScreenUpdates = true
            config.snapshotWidth = NSNumber(value: Double(web.bounds.width))
            web.takeSnapshot(with: config) { [weak self] image, _ in
                guard let bytes = image?.tiffRepresentation,
                      let bitmap = NSBitmapImageRep(data: bytes),
                      let png = bitmap.representation(using: .png, properties: [:]),
                      (try? png.write(to: URL(fileURLWithPath: path))) != nil else {
                    self?.reportTest("SCREENSHOT_ERROR")
                    return
                }
                self?.reportTest("SCREENSHOT_OK")
            }
        default: reportTest(String(describing: body))
        }
    }
    #endif
}
