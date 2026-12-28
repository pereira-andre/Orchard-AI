import AppKit
import AVFoundation
import Carbon
import EventKit
import CoreText
import Foundation
import ImageIO
import PDFKit
import Speech
import UniformTypeIdentifiers
import UserNotifications
import Vision
import WebKit

typealias Message = [String: Any]
private let resources = Bundle.main.resourceURL!
private let indexPage = resources.appendingPathComponent("ui/index.html")

// The app keeps one non-sensitive language preference, including while the vault is locked.
private enum OrchardLanguage {
    private static let key = "OrchardUILanguage"
    private static let choices = ["system", "en", "pt"]
    static var system: String {
        (Locale.preferredLanguages.first ?? "en").lowercased().split(separator: "-").first == "pt" ? "pt" : "en"
    }
    #if DEBUG
    private static var testChoice = ProcessInfo.processInfo.environment["ORCHARD_LANGUAGE"]
    #endif
    static var choice: String {
        #if DEBUG
        if let testChoice, choices.contains(testChoice) { return testChoice }
        #endif
        guard let value = UserDefaults.standard.string(forKey: key), choices.contains(value) else { return "system" }
        return value
    }
    static var current: String { choice == "system" ? system : choice }
    static var isEnglish: Bool { current == "en" }
    static func select(_ value: String) -> Bool {
        guard choices.contains(value) else { return false }
        #if DEBUG
        if testChoice != nil { testChoice = value; return true }
        #endif
        UserDefaults.standard.set(value, forKey: key)
        return true
    }
    static func prepare(_ controller: WKUserContentController) {
        let script = "window.orchardLanguage='\(choice)';window.orchardSystemLanguage='\(system)'"
        controller.addUserScript(WKUserScript(source: script, injectionTime: .atDocumentStart, forMainFrameOnly: true))
    }
}

private func uiText(_ pt: String, _ en: String) -> String {
    OrchardLanguage.isEnglish ? en : pt
}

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
    var onImage: ((Data) -> Void)?
    static let imageTypes: [NSPasteboard.PasteboardType] = [.png, .tiff, .init("public.jpeg")]
    private func accepts(_ sender: NSDraggingInfo) -> Bool {
        sender.draggingPasteboard.availableType(from: [.fileURL] + Self.imageTypes) != nil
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
        takeAttachment(sender.draggingPasteboard)
    }

    func takeAttachment(_ board: NSPasteboard) -> Bool {
        if board.availableType(from: [.fileURL]) != nil,
           let files = board.readObjects(forClasses: [NSURL.self],
                                         options: [.urlReadingFileURLsOnly: true]) as? [URL],
           !files.isEmpty {
            onDrop?(files.filter(\.isFileURL).map(\.path))
            return true
        }
        guard let type = board.availableType(from: Self.imageTypes),
              let data = board.data(forType: type) else { return false }
        onImage?(data)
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
    private var windowVisible = true
    var emit: ((Message) -> Void)?
    private static var unavailable: String { uiText("Não foi possível iniciar o serviço local. Verifica a instalação do MLX.", "Could not start the local service. Check the MLX installation.") }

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
            "HOME": NSHomeDirectory(), "LANG": OrchardLanguage.isEnglish ? "en_US.UTF-8" : "pt_PT.UTF-8",
            "ORCHARD_LANGUAGE": OrchardLanguage.current,
            "TMPDIR": NSTemporaryDirectory(), "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1",
            "TOKENIZERS_PARALLELISM": "false"
        ]
        #if DEBUG
        for (k, v) in ProcessInfo.processInfo.environment where k.hasPrefix("ORCHARD_") && k != "ORCHARD_LANGUAGE" {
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
        let error = uiText("O serviço local parou. Volta a tentar.", "The local service stopped. Try again.")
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
            if process == nil {
                try start()
                if !windowVisible { routineWindow(visible: false) }
            }
            guard let p = process, let handle = pipe else { throw CocoaError(.fileNoSuchFile) }
            if obj["id"] != nil { pending[String(describing: id)] = id }
            let bytes = data
            writer.async { [weak self] in
                do { try handle.write(contentsOf: bytes) }
                catch { DispatchQueue.main.async { [weak self] in self?.disconnected(p) } }
            }
        } catch { emit?(["id": id, "error": Self.unavailable]) }
    }

    // Fechar a janela antes do primeiro pedido não deve arrancar o serviço.
    func routineWindow(visible: Bool) {
        windowVisible = visible
        guard process != nil else { return }
        send(["action": "routineWindow", "visible": visible, "id": UUID().uuidString])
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
    private var measured = 0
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

    func level() -> Double {
        lock.withLock {
            let fresh = samples[measured...]
            measured = samples.count
            guard !fresh.isEmpty else { return 0 }
            return sqrt(fresh.reduce(0.0) { $0 + Double($1 * $1) } / Double(fresh.count))
        }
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
        return try await Self.words(AsyncStream<AnalyzerInput> { values in
            values.yield(AnalyzerInput(buffer: destination))
            values.finish()
        })
    }

    private static func words(_ stream: AsyncStream<AnalyzerInput>) async throws -> String {
        let transcriber = SpeechTranscriber(locale: Locale(identifier: OrchardLanguage.isEnglish ? "en_US" : "pt_PT"), preset: .transcription)
        let analyzer = SpeechAnalyzer(modules: [transcriber])
        let output = Task {
            var text = ""
            for try await part in transcriber.results where part.isFinal {
                text += String(part.text.characters)
            }
            return text.trimmingCharacters(in: .whitespacesAndNewlines)
        }
        do {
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

#if !ORCHARD_MEDIA_TESTS
@main
#endif
@MainActor private final class OrchardApp: NSObject, NSApplicationDelegate, NSWindowDelegate,
        WKScriptMessageHandler, WKNavigationDelegate, @preconcurrency AVSpeechSynthesizerDelegate,
        UNUserNotificationCenterDelegate {
    private var window: OrchardWindow!
    private var web: OrchardView!
    private let service = Service()
    private let speaker = AVSpeechSynthesizer()
    private var reading: AVSpeechUtterance?
    private var recording: Recording?
    private var microphonePending = false
    private var microphoneSession = UUID()
    private var quickWindow: NSPanel?
    private var quickWeb: WKWebView?
    private var shortcutKey: EventHotKeyRef?
    private var shortcutHandler: EventHandlerRef?
    private var serviceSelection: String?
    private var serviceFiles: [String]?
    private var transcriptionJob: Task<Void, Never>?
    private var captureJob: Process?
    private var chosenFiles = Set<String>()
    private var clipboardImages = [String: Data]()
    private let imaging = DispatchQueue(label: "local.orchardworks.orchard-ai.imaging", qos: .userInitiated)
    private var sourceLinks = Set<String>()
    private var vaultLocked = false
    private var windowClosed = false
    private var routineBackground = false
    private var routineNotifications = false
    private var agentsRequested = false
    private var interfaceReady = false
    private var statusItem: NSStatusItem?
    private var notificationCenter: UNUserNotificationCenter?
    private nonisolated static let routineNotice = "orchard.agents"
    // Identifica a sessão de leitura. Uma conclusão de OCR não pode atravessar um bloqueio.
    private var mediaSession = Progress(totalUnitCount: 0)

    private func invalidateMedia() {
        mediaSession.cancel()
        mediaSession = Progress(totalUnitCount: 0)
        chosenFiles.removeAll()
        clipboardImages.removeAll()
    }

    private func activity(_ message: Message) {
        let event = message["event"] as? String
        if let event, event != "routine", event != "backendError" { return }
        let result = message["result"] as? Message
        let state = result?["state"] as? Message ?? result
        let preferences = state?["prefs"] as? Message ?? state
        let info = message["summary"] as? Message ?? result?["summary"] as? Message ?? state?["routines"] as? Message
        guard preferences?["routineBackground"] != nil || state?["vault"] != nil ||
              info != nil || event == "backendError" else { return }
        if let background = preferences?["routineBackground"] as? Bool,
           let notifications = preferences?["routineNotifications"] as? Bool {
            routineBackground = background
            if routineNotifications && !notifications { clearNotice() }
            routineNotifications = notifications
        }
        if let protection = state?["vault"] as? Message, let locked = protection["locked"] as? Bool {
            vaultLocked = locked
            if locked {
                stopVoice()
                invalidateMedia()
                sourceLinks.removeAll()
                chosenFolder = nil
                projectFolders.removeAll()
            }
        }
        if event == "backendError" { invalidateMedia() }
        if vaultLocked || event == "backendError" {
            endAccess()
            routineBackground = false
            routineNotifications = false
            interfaceReady = false
            agentsRequested = false
            clearNotice()
            NSApp.dockTile.badgeLabel = nil
        } else if let unread = info?["unread"] as? Int {
            NSApp.dockTile.badgeLabel = unread > 0 ? String(unread) : nil
            if unread == 0 {
                clearNotice()
            } else if event == "routine", message["alert"] != nil,
                      routineNotifications, (!windowClosed || routineBackground) {
                notifyAgents()
            }
        }
        updateStatusItem()
    }

    private func updateStatusItem() {
        guard routineBackground, !vaultLocked, NSApp.activationPolicy() != .prohibited else {
            if let item = statusItem { NSStatusBar.system.removeStatusItem(item) }
            statusItem = nil
            return
        }
        if statusItem == nil {
            let item = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
            let menu = NSMenu()
            menu.addItem(withTitle: uiText("Abrir Orchard AI", "Open Orchard AI"), action: #selector(showWindow), keyEquivalent: "").target = self
            menu.addItem(withTitle: uiText("Automatizações", "Automations"), action: #selector(openAgents), keyEquivalent: "").target = self
            menu.addItem(withTitle: uiText("Segundo plano e notificações…", "Background and notifications…"), action: #selector(agentSettings), keyEquivalent: "").target = self
            menu.addItem(.separator())
            menu.addItem(withTitle: uiText("Sair do Orchard AI", "Quit Orchard AI"), action: #selector(NSApplication.terminate(_:)), keyEquivalent: "").target = NSApp
            item.menu = menu
            item.button?.image = NSImage(systemSymbolName: "leaf.fill", accessibilityDescription: "Orchard AI")
            item.button?.imagePosition = .imageLeading
            statusItem = item
        }
        let unread = NSApp.dockTile.badgeLabel
        statusItem?.button?.title = unread.map { " " + $0 } ?? ""
        statusItem?.button?.toolTip = unread.map { uiText("Orchard AI · Por ler · ", "Orchard AI · Unread · ") + $0 } ?? uiText("Orchard AI · Automatizações", "Orchard AI · Automations")
    }

    private func notificationPermission(_ id: Any) {
        guard let center = notificationCenter, window.isKeyWindow, NSApp.isActive else {
            ok(id, ["allowed": false, "message": uiText("As notificações estão indisponíveis nesta janela.", "Notifications are unavailable in this window.")])
            return
        }
        let session = mediaSession
        Task { [self] in
            do {
                let granted = try await center.requestAuthorization(options: [.alert])
                guard !session.isCancelled, !vaultLocked else {
                    fail(id, uiText("Desbloqueia o cofre para continuar.", "Unlock the vault to continue."))
                    return
                }
                let message = granted ? "" : uiText("Ativa o Orchard AI em Definições do Sistema → Notificações.", "Enable Orchard AI in System Settings → Notifications.")
                ok(id, ["allowed": granted, "message": message])
            } catch {
                ok(id, ["allowed": false, "message": uiText("O macOS não permitiu as notificações. Os avisos continuam disponíveis em Automatizações.", "macOS did not allow notifications. Alerts are still available in Automations.")])
            }
        }
    }

    private func clearNotice() {
        notificationCenter?.removePendingNotificationRequests(withIdentifiers: [Self.routineNotice])
        notificationCenter?.removeDeliveredNotifications(withIdentifiers: [Self.routineNotice])
    }

    private func notifyAgents() {
        guard let center = notificationCenter, !window.isKeyWindow else { return }
        // Um único aviso, sem nome do agente, lembrete, endereço ou excertos privados.
        let content = UNMutableNotificationContent()
        content.title = "Orchard AI"
        content.body = uiText("Tens novos avisos em Automatizações.", "You have new alerts in Automations.")
        let request = UNNotificationRequest(identifier: Self.routineNotice, content: content, trigger: nil)
        center.add(request) { [weak self] error in
            DispatchQueue.main.async {
                guard let self else { return }
                if self.vaultLocked || !self.routineNotifications || NSApp.dockTile.badgeLabel == nil {
                    self.clearNotice()
                } else if error != nil {
                    self.emit(["event": "notificationError", "message": uiText("O aviso ficou em Automatizações. Verifica as notificações do Orchard AI nas Definições do Sistema.", "Your alert is in Automations. Check Orchard AI notifications in System Settings.")])
                }
            }
        }
    }

    nonisolated func userNotificationCenter(_ center: UNUserNotificationCenter,
                           willPresent notification: UNNotification,
                           withCompletionHandler completion: @escaping (UNNotificationPresentationOptions) -> Void) {
        DispatchQueue.main.async { [weak self] in
            guard let self, self.routineNotifications, !self.vaultLocked,
                  self.window?.isKeyWindow == false else { completion([]); return }
            completion([.banner, .list])
        }
    }

    nonisolated func userNotificationCenter(_ center: UNUserNotificationCenter,
                           didReceive response: UNNotificationResponse, withCompletionHandler completion: @escaping () -> Void) {
        guard response.actionIdentifier == UNNotificationDefaultActionIdentifier,
              response.notification.request.identifier == Self.routineNotice else { completion(); return }
        DispatchQueue.main.async { [weak self] in
            self?.openAgents()
            completion()
        }
    }

    @objc private func openAgents() {
        if window != nil { showWindow() }
        guard !vaultLocked else { return }
        guard interfaceReady else { agentsRequested = true; return }
        agentsRequested = false
        emit(["event": "openRoutines"])
    }

    @objc private func agentSettings() {
        showWindow()
        if interfaceReady && !vaultLocked { emit(["event": "showRoutineSettings"]) }
    }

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
        app.addItem(withTitle: uiText("Acerca do Orchard AI", "About Orchard AI"), action: #selector(NSApplication.orderFrontStandardAboutPanel(_:)), keyEquivalent: "")
        app.addItem(.separator())
        app.addItem(withTitle: uiText("Definições…", "Settings…"), action: #selector(settings), keyEquivalent: ",").target = self
        let services = NSMenu(title: uiText("Serviços", "Services"))
        app.addItem(withTitle: uiText("Serviços", "Services"), action: nil, keyEquivalent: "").submenu = services
        app.addItem(.separator())
        app.addItem(withTitle: uiText("Ocultar Orchard AI", "Hide Orchard AI"), action: #selector(NSApplication.hide(_:)), keyEquivalent: "h")
        app.addItem(withTitle: uiText("Sair do Orchard AI", "Quit Orchard AI"), action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        let file = menu(uiText("Ficheiro", "File"))
        file.addItem(withTitle: uiText("Nova conversa", "New chat"), action: #selector(newConversation), keyEquivalent: "n").target = self
        file.addItem(withTitle: uiText("Fechar janela", "Close window"), action: #selector(NSWindow.performClose(_:)), keyEquivalent: "w")
        let edit = menu(uiText("Edição", "Edit"))
        edit.addItem(withTitle: uiText("Desfazer", "Undo"), action: NSSelectorFromString("undo:"), keyEquivalent: "z")
        edit.addItem(withTitle: uiText("Refazer", "Redo"), action: NSSelectorFromString("redo:"), keyEquivalent: "Z")
        edit.addItem(.separator())
        edit.addItem(withTitle: uiText("Cortar", "Cut"), action: #selector(NSText.cut(_:)), keyEquivalent: "x")
        edit.addItem(withTitle: uiText("Copiar", "Copy"), action: #selector(NSText.copy(_:)), keyEquivalent: "c")
        edit.addItem(withTitle: uiText("Colar", "Paste"), action: #selector(pasteItem(_:)), keyEquivalent: "v").target = self
        edit.addItem(withTitle: uiText("Selecionar tudo", "Select All"), action: #selector(NSText.selectAll(_:)), keyEquivalent: "a")
        let windows = menu(uiText("Janela", "Window"))
        windows.addItem(withTitle: uiText("Minimizar", "Minimize"), action: #selector(NSWindow.performMiniaturize(_:)), keyEquivalent: "m")
        windows.addItem(withTitle: uiText("Ampliar", "Zoom"), action: #selector(NSWindow.performZoom(_:)), keyEquivalent: "")
        windows.addItem(withTitle: uiText("Ecrã completo", "Full Screen"), action: #selector(NSWindow.toggleFullScreen(_:)), keyEquivalent: "f")
            .keyEquivalentModifierMask = [.command, .control]
        NSApp.mainMenu = bar
        NSApp.servicesMenu = services
        NSApp.windowsMenu = windows
    }

    @objc private func newConversation() { showWindow(); emit(["event": "new"]) }
    @objc private func settings() { showWindow(); emit(["event": "settings"]) }

    @objc private func pasteItem(_ sender: Any) {
        if NSApp.keyWindow === window, window.attachedSheet == nil,
           web.takeAttachment(.general) { return }
        NSApp.sendAction(#selector(NSText.paste(_:)), to: nil, from: sender)
    }

    func applicationWillFinishLaunching(_ notification: Notification) {
        guard NSApp.activationPolicy() != .prohibited, Bundle.main.bundleIdentifier != nil,
              Bundle.main.bundleURL.pathExtension == "app" else { return }
        notificationCenter = UNUserNotificationCenter.current()
        notificationCenter?.delegate = self
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        installMenu()
        NSApp.servicesProvider = self
        speaker.delegate = self
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .nonPersistent()
        config.preferences.javaScriptCanOpenWindowsAutomatically = false
        OrchardLanguage.prepare(config.userContentController)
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
        web.registerForDraggedTypes([.fileURL] + OrchardView.imageTypes)
        web.onDrop = { [weak self] paths in
            guard self?.vaultLocked == false else { return }
            self?.chosenFiles.formUnion(paths)
            self?.emit(["event": "drop", "paths": paths])
        }
        web.onImage = { [weak self] bytes in
            guard let self, !vaultLocked else { return }
            // A colagem mantém-se em memória até a interface aceitar o anexo.
            let name = uiText("Colagem-", "Pasted-") + UUID().uuidString.prefix(8) + ".png"
            if clipboardImages.count < 6 && bytes.count <= Media.maxBytes {
                clipboardImages[name] = bytes
            }
            emit(["event": "drop", "paths": [name]])
            DispatchQueue.main.asyncAfter(deadline: .now()+10) { [weak self] in
                self?.clipboardImages.removeValue(forKey: name)
            }
        }
        service.emit = { [weak self] message in
            if let result = message["result"] as? Message, let projects = result["projects"] as? [Message] {
                var existing = [String: String]()
                for item in projects {
                    if let id = item["id"] as? String { existing[id] = item["folder"] as? String }
                }
                self?.projectFolders = existing
            }
            self?.activity(message)
            self?.registerSources(message)
            self?.emit(message)
        }
        window.contentView = web
        web.loadFileURL(indexPage, allowingReadAccessTo: indexPage.deletingLastPathComponent())
        showWindow()
    }

    @objc private func showWindow() {
        if windowClosed {
            windowClosed = false
            service.routineWindow(visible: true)
        }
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
        if let panel = quickWindow, notification.object as? NSWindow === panel { hideQuick(); return }
        endAccessSession()
        windowClosed = true
        service.routineWindow(visible: false)
        stopVoice()
        clipboardImages.removeAll()
        if let mic = recording {
            mic.stop()
            recording = nil
        }
    }

    func applicationWillTerminate(_ notification: Notification) {
        endAccess()
        notificationCenter?.delegate = nil
        if let item = statusItem { NSStatusBar.system.removeStatusItem(item) }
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
        let allowed = action.targetFrame?.isMainFrame == true && (webView === web ? isPage(action.request.url) :
            (webView === quickWeb && action.request.url?.standardizedFileURL == quickPage.standardizedFileURL))
        decisionHandler(allowed ? .allow : .cancel)
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        if webView === quickWeb { hideQuick(); return }
        endAccess()
        interfaceReady = false
        stopVoice()
        invalidateMedia()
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
        if message.name == "orchardQuick" { quickMessage(message); return }
        guard message.webView === web else { return }
        guard message.frameInfo.isMainFrame, isPage(message.frameInfo.request.url) else { return }
        #if DEBUG
        if message.name == "test" { test(message.body); return }
        #endif
        guard let obj = message.body as? Message, let action = obj["action"] as? String else { return }
        let id = obj["id"] ?? NSNull()
        let text = obj["text"] as? String ?? ""
        if vaultLocked && !["drag", "init", "vaultUnlock"].contains(action) {
            fail(id,uiText("Desbloqueia o cofre para continuar.", "Unlock the vault to continue."))
            return
        }
        switch action {
        case "setLanguage":
            guard let language = obj["language"] as? String, OrchardLanguage.select(language) else {
                fail(id, uiText("Idioma inválido.", "Invalid language.")); return
            }
            hideQuick()
            let scripts = web.configuration.userContentController
            scripts.removeAllUserScripts()
            OrchardLanguage.prepare(scripts)
            installMenu()
            if let item = statusItem { NSStatusBar.system.removeStatusItem(item) }
            statusItem = nil
            updateStatusItem()
            service.send(["action": action, "id": id, "language": OrchardLanguage.current])
        case "managerFolder":
            guard window.isKeyWindow else { fail(id,uiText("Abre o gestor de modelos.", "Open the model manager.")); return }
            let folder = FileManager.default.homeDirectoryForCurrentUser
                .appendingPathComponent("Library/Application Support/Orchard AI/Models", isDirectory: true)
            do {
                try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true,
                                                        attributes: [.posixPermissions: 0o700])
                guard folder.resolvingSymlinksInPath().path == folder.path,
                      NSWorkspace.shared.open(folder) else {
                    fail(id,uiText("Não consegui abrir a pasta local de modelos.", "Could not open the local models folder.")); return
                }
                ok(id)
            } catch { fail(id,uiText("Não consegui criar a pasta local de modelos.", "Could not create the local models folder.")) }
        case "managerLocalMaxxer":
            guard window.isKeyWindow,
                  let url = URL(string:"https://github.com/LocalMaxxer/LocalMaxxer/releases/tag/v0.3.0"),
                  NSWorkspace.shared.open(url) else {
                fail(id,uiText("Não consegui abrir a página do LocalMaxxer.", "Could not open the LocalMaxxer page.")); return
            }
            ok(id)
        case "managerOllama":
            guard window.isKeyWindow, let url = URL(string:"https://ollama.com/download/mac"),
                  NSWorkspace.shared.open(url) else {
                fail(id,uiText("Não consegui abrir a página do Ollama.", "Could not open the Ollama page.")); return
            }
            ok(id)
        case "accessInfo": ok(id, ["shortcut": shortcutKey != nil])
        case "accessShortcut":
            guard let enabled = obj["enabled"] as? Bool, window.isKeyWindow else {
                fail(id,uiText("Ativa o atalho na janela do Orchard.", "Enable the shortcut in Orchard.")); return
            }
            if setShortcut(enabled) { ok(id,enabled) }
            else { fail(id,uiText("O atalho está ocupado. Podes abrir o painel pelo botão Acesso rápido.", "The shortcut is already in use. Open the panel with Quick access.")) }
        case "accessQuick": openQuick(); ok(id)
        case "accessCapture": captureRegion(id)
        case "accessTranscribe": transcribeFile(id)
        case "accessIntegration": integrate(obj, id: id)
        case "accessCancelTranscription": transcriptionJob?.cancel(); ok(id)
        case "accessLevel": ok(id,recording?.level() ?? -1)
        case "accessStop": microphoneSession = UUID(); recording?.stop(); recording = nil; stopVoice(); ok(id)
        case "routineWindow":
            fail(id, uiText("O estado da janela é gerido pelo macOS.", "macOS manages the window state."))
        case "notificationPermission":
            notificationPermission(id)
        case "healthy":
            interfaceReady = true
            service.routineWindow(visible: !windowClosed)
            service.send(obj)
            flushServices()
            if agentsRequested { openAgents() }
        case "vaultEnable", "vaultDisable", "vaultChange":
            #if !DEBUG
            let copies = NSRunningApplication.runningApplications(withBundleIdentifier: "local.orchardworks.orchard-ai")
            guard !copies.contains(where: { $0.processIdentifier != ProcessInfo.processInfo.processIdentifier }) else {
                fail(id,uiText("Fecha as outras versões do Orchard antes de alterar o cofre.", "Close other versions of Orchard before changing the vault."))
                return
            }
            #endif
            service.send(obj)
        case "drag": window.startDrag()
        case "pickFiles", "pickFolder": choose(folder: action == "pickFolder", id: id)
        case "copy":
            let pasteboard = NSPasteboard.general
            pasteboard.clearContents()
            if pasteboard.setString(text, forType: .string) { ok(id) }
            else { fail(id, uiText("Não consegui copiar o texto.", "Could not copy the text.")) }
        case "openSource":
            guard let raw = obj["url"] as? String, sourceLinks.contains(raw),
                  let url = URL(string: raw), url.scheme == "https", url.host != nil,
                  url.user == nil, url.password == nil, url.port == nil || url.port == 443,
                  NSWorkspace.shared.open(url) else {
                fail(id,uiText("Não foi possível abrir esta fonte no navegador.", "Could not open this source in a browser."))
                return
            }
            ok(id)
        case "speak": speak(text, id: id)
        case "stopSpeak": stopVoice(); ok(id)
        case "record": startRecording(id)
        case "stopRecord": stopRecording(id)
        case "exportChat", "saveImage", "saveCircuit": export(obj, id: id)
        case "pickCircuit": chooseCircuit(id: id)
        case "saveDocumentAs": saveDocumentAs(obj, id: id)
        case "attach":
            attach(obj["path"] as? String ?? "", id: id)
        case "shelfImport":
            guard let pid = obj["pid"] as? String, projectFolders[pid] != nil,
                  let path = obj["path"] as? String else {
                fail(id,uiText("Escolhe um projeto e um ficheiro.", "Choose a project and a file."))
                return
            }
            attach(path, id: id, project: pid)
        case "project":
            #if !DEBUG
            if let folder = obj["folder"] as? String, !folder.isEmpty {
                let previous = (obj["pid"] as? String).flatMap { projectFolders[$0] }
                guard folder == folder.trimmingCharacters(in: .whitespacesAndNewlines),
                      folder == previous || folder == chosenFolder else {
                    fail(id, uiText("Escolhe a pasta do projeto no Finder.", "Choose the project folder in Finder."))
                    return
                }
            }
            #endif
            service.send(obj)
        default: service.send(obj)
        }
    }

    private func choose(folder: Bool, id: Any) {
        let session = mediaSession
        let panel = NSOpenPanel()
        panel.canChooseDirectories = folder
        panel.canChooseFiles = !folder
        panel.allowsMultipleSelection = !folder
        panel.canCreateDirectories = folder
        panel.prompt = folder ? uiText("Escolher pasta", "Choose folder") : uiText("Anexar", "Attach")
        panel.beginSheetModal(for: window) { [weak self] response in
            guard !session.isCancelled, self?.vaultLocked == false else {
                self?.fail(id,uiText("Volta a escolher os ficheiros ou a pasta depois de desbloquear o cofre.", "Select the files or folder again after unlocking the vault."))
                return
            }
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
              let voice = OrchardLanguage.isEnglish ? AVSpeechSynthesisVoice(language: "en-US") : AVSpeechSynthesisVoice(identifier: "com.apple.voice.compact.pt-PT.Joana")
                ?? AVSpeechSynthesisVoice(language: "pt-PT") else {
            fail(id, uiText("A voz portuguesa está indisponível.", "The English voice is unavailable."))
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
            fail(id, uiText("Já está a decorrer uma gravação.", "Recording is already in progress."))
            return
        }
        microphonePending = true
        let session = mediaSession
        let token = microphoneSession
        Task { [self] in
            defer { microphonePending = false }
            let granted = await AVCaptureDevice.requestAccess(for: .audio)
            guard granted else {
                fail(id, uiText("Ativa o microfone para o Orchard AI em Definições do Sistema → Privacidade e segurança → Microfone.", "Allow Orchard AI to use the microphone in System Settings → Privacy & Security → Microphone."))
                return
            }
            guard window.isVisible, token == microphoneSession, !session.isCancelled, !vaultLocked, !windowClosed, window.isKeyWindow else {
                fail(id, uiText("Gravação cancelada.", "Recording canceled.")); return
            }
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
                fail(id, uiText("Não foi possível iniciar o microfone. Verifica a entrada de som do Mac.", "Could not start the microphone. Check the audio input on this Mac."))
            }
        }
    }

    private func stopRecording(_ id: Any) {
        guard let mic = recording else { fail(id, uiText("Não há gravação em curso.", "No recording in progress.")); return }
        recording = nil
        mic.stop()
        let session = mediaSession
        Task {
            do {
                let text = try await mic.transcript()
                guard !session.isCancelled, !vaultLocked else { fail(id,uiText("Gravação cancelada.", "Recording canceled.")); return }
                if text.isEmpty { fail(id, uiText("Não percebi a frase. Volta a ditá-la.", "Could not understand that. Try dictating again.")) }
                else { ok(id, text) }
            } catch {
                fail(id, uiText("A transcrição local está indisponível. Verifica o ditado em português de Portugal no Mac.", "On-device transcription is unavailable. Check English (US) dictation on this Mac."))
            }
        }
    }

    #if DEBUG
    private func reportTest(_ line: String) {
        FileHandle.standardOutput.write(Data((line + "\n").utf8))
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        guard webView === web else { return }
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
        case "CLOSE_AGENTS": window.close()
        case "REOPEN_AGENTS": showWindow()
        case "OPEN_AGENT_NOTICE": openAgents()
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

// Nenhuma operação interpreta caminhos fornecidos pelo modelo. Só chegam aqui
// ficheiros escolhidos explicitamente na janela e colagens iniciadas no Mac.
enum Media {
    static let maxBytes = 20 * 1024 * 1024
    static let images: Set<String> = ["png", "jpg", "jpeg", "jpe", "gif", "webp", "heic",
        "heif", "tiff", "tif", "bmp", "avif", "ico", "icns"]

    struct Failure: LocalizedError {
        let message: String
        init(_ value: String) { message = value }
        var errorDescription: String? { message }
    }

    static func read(_ path: String, library: Bool = false, limit: Int = maxBytes) throws -> Data {
        guard path.hasPrefix("/"), !path.utf8.contains(0) else { throw Failure(uiText("Caminho inválido.", "Invalid path.")) }
        let fd = open(path, O_RDONLY | O_NONBLOCK | O_CLOEXEC | O_NOFOLLOW)
        guard fd >= 0 else { throw Failure(uiText("Não foi possível abrir o anexo.", "Could not open the attachment.")) }
        let input = FileHandle(fileDescriptor: fd, closeOnDealloc: true)
        defer { try? input.close() }
        var before = stat(), after = stat()
        guard fstat(fd, &before) == 0, (before.st_mode & S_IFMT) == S_IFREG else {
            throw Failure(uiText("Escolhe um ficheiro regular.", "Choose a regular file."))
        }
        if library {
            guard before.st_nlink == 1, (before.st_flags & UInt32(UF_HIDDEN)) == 0,
                  !(path as NSString).lastPathComponent.hasPrefix(".") else {
                throw Failure(uiText("Escolhe um ficheiro visível sem ligações.", "Choose a visible file without links."))
            }
        }
        guard before.st_size <= limit else { throw Failure(uiText("O ficheiro ultrapassa \(limit / 1048576) MiB.", "This file exceeds \(limit / 1048576) MiB.")) }
        guard let data = try input.read(upToCount: limit + 1), data.count == before.st_size,
              fstat(fd, &after) == 0, before.st_size == after.st_size,
              before.st_mtimespec.tv_sec == after.st_mtimespec.tv_sec,
              before.st_mtimespec.tv_nsec == after.st_mtimespec.tv_nsec else {
            throw Failure(uiText("O anexo está vazio ou mudou durante a leitura.", "The attachment is empty or changed while being read."))
        }
        return data
    }

    private static func context(width: Int, height: Int) throws -> CGContext {
        let info = CGBitmapInfo.byteOrder32Big.rawValue | CGImageAlphaInfo.noneSkipLast.rawValue
        guard let space = CGColorSpace(name: CGColorSpace.sRGB),
              let ctx = CGContext(data: nil, width: width, height: height, bitsPerComponent: 8,
                                  bytesPerRow: width * 4, space: space, bitmapInfo: info) else {
            throw Failure(uiText("Não consegui preparar a imagem.", "Could not prepare the image."))
        }
        ctx.setFillColor(red: 1, green: 1, blue: 1, alpha: 1)
        ctx.fill(CGRect(x: 0, y: 0, width: width, height: height))
        ctx.interpolationQuality = .high
        return ctx
    }

    private static func scaled(_ image: CGImage, edge: Int, align: Int = 1) throws -> CGContext {
        let scale = min(1.0, Double(edge) / Double(max(image.width, image.height)))
        func length(_ dimension: Int) -> Int {
            max(1, Int((Double(dimension) * scale / Double(align)).rounded())) * align
        }
        let w = length(image.width), h = length(image.height)
        let ctx = try context(width: w, height: h)
        ctx.draw(image, in: CGRect(x: 0, y: 0, width: w, height: h))
        return ctx
    }

    private static func jpeg(_ image: CGImage, edge: Int) throws -> String {
        let bytes = NSMutableData()
        guard let bitmap = try scaled(image, edge: edge).makeImage(),
              let dest = CGImageDestinationCreateWithData(bytes, UTType.jpeg.identifier as CFString, 1, nil)
        else { throw Failure(uiText("Não consegui preparar a pré-visualização.", "Could not prepare the preview.")) }
        CGImageDestinationAddImage(dest, bitmap, [kCGImageDestinationLossyCompressionQuality: 0.82] as CFDictionary)
        guard CGImageDestinationFinalize(dest) else { throw Failure(uiText("Erro ao converter a imagem.", "Image conversion failed.")) }
        return bytes.base64EncodedString()
    }

    private static func recognize(_ image: CGImage, level: VNRequestTextRecognitionLevel) throws -> String {
        let request = VNRecognizeTextRequest()
        request.recognitionLevel = level
        request.recognitionLanguages = ["pt-BR", "en-US"]
        request.automaticallyDetectsLanguage = level == .accurate
        request.usesLanguageCorrection = false
        try VNImageRequestHandler(cgImage: image, options: [:]).perform([request])
        return (request.results ?? []).compactMap { $0.topCandidates(1).first?.string }.joined(separator: "\n")
    }

    private static func sourceImage(_ bytes: Data) throws -> CGImage {
        // ImageIO aplica a orientação, escolhe a primeira imagem e descarta os
        // metadados. O modelo recebe uma grelha RGB independente do JPEG.
        let opts: [CFString: Any] = [kCGImageSourceCreateThumbnailFromImageAlways: true,
            kCGImageSourceCreateThumbnailWithTransform: true, kCGImageSourceThumbnailMaxPixelSize: 2880]
        guard bytes.count <= maxBytes,
              let source = CGImageSourceCreateWithData(bytes as CFData, nil),
              let props = CGImageSourceCopyPropertiesAtIndex(source, 0, nil) as? [CFString: Any],
              let w = props[kCGImagePropertyPixelWidth] as? Int,
              let h = props[kCGImagePropertyPixelHeight] as? Int,
              w > 0, h > 0, w <= 80_000_000 / h,
              let image = CGImageSourceCreateThumbnailAtIndex(source, 0, opts as CFDictionary)
        else { throw Failure(uiText("Não consegui abrir esta imagem. Tenta uma versão em PNG ou JPEG até 80 megapíxeis.", "Could not open this image. Try a PNG or JPEG up to 80 megapixels.")) }
        return image
    }

    static func picture(_ bytes: Data) throws -> Message {
        let image = try sourceImage(bytes)
        let ctx = try scaled(image, edge: 640, align: 32)
        guard let src = ctx.data?.assumingMemoryBound(to: UInt8.self) else {
            throw Failure(uiText("Não foi possível obter os píxeis da imagem.", "Could not read the image pixels."))
        }
        let count = ctx.width * ctx.height
        var rgb = Data(count: count * 3)
        rgb.withUnsafeMutableBytes { (out: UnsafeMutableRawBufferPointer) in
            for i in 0..<count {
                out[i*3] = src[i*4]
                out[i*3+1] = src[i*4+1]
                out[i*3+2] = src[i*4+2]
            }
        }
        // A pré-visualização e o modelo visual não têm de esperar pela
        // preparação dos modelos de OCR de maior precisão.
        let text = (try? recognize(image, level: .fast)) ?? ""
        return ["nativeText": text, "ocr": !text.isEmpty,
                "image": try jpeg(image, edge: 1152), "thumb": try jpeg(image, edge: 180),
                "rgb": rgb.base64EncodedString(), "rgbWidth": ctx.width, "rgbHeight": ctx.height]
    }

    private static func scan(_ page: PDFPage) throws -> String {
        guard let reference = page.pageRef else { throw Failure(uiText("Página ilegível.", "Unreadable page.")) }
        let bounds = page.bounds(for: .cropBox)
        guard bounds.width.isFinite, bounds.height.isFinite, bounds.width > 0, bounds.height > 0 else {
            throw Failure(uiText("Dimensão de página inválida.", "Invalid page size."))
        }
        let longest = max(bounds.width, bounds.height)
        let w = max(1, Int((bounds.width / longest * 2000).rounded()))
        let h = max(1, Int((bounds.height / longest * 2000).rounded()))
        let ctx = try context(width: w, height: h)
        let rect = CGRect(x: 0, y: 0, width: w, height: h)
        ctx.concatenate(reference.getDrawingTransform(.cropBox, rect: rect, rotate: 0,
                                                       preserveAspectRatio: true))
        ctx.drawPDFPage(reference)
        guard let image = ctx.makeImage() else { throw Failure(uiText("Página ilegível.", "Unreadable page.")) }
        if let text = try? recognize(image, level: .accurate), !text.isEmpty { return text }
        return try recognize(image, level: .fast)
    }

    // A página vem do índice no PDFKit. Um rótulo dentro do texto tem apenas valor literal.
    private static func readPages(_ bytes: Data, library: Bool,
                                  cancelled: () -> Bool) throws -> Message? {
        guard bytes.count <= maxBytes, let doc = PDFDocument(data: bytes), !doc.isLocked,
              doc.allowsCopying, doc.pageCount <= 600 else { return nil }
        var sections: [String] = []
        var pages: [Message] = []
        var scanned = 0, length = 0
        for index in 0..<doc.pageCount {
            guard !cancelled() else { throw Failure(uiText("Leitura interrompida.", "Reading stopped.")) }
            let previous = scanned
            let item = try autoreleasepool { () throws -> String in
                guard let page = doc.page(at: index) else { throw Failure(uiText("Página ilegível.", "Unreadable page.")) }
                let text = page.string?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
                if !text.isEmpty { return text }
                scanned += 1
                guard scanned <= 32 else {
                    throw Failure(uiText("O PDF tem mais de 32 páginas sem texto. Divide-o em partes para usar OCR.", "More than 32 pages in this PDF have no text. Split it into smaller parts to use OCR."))
                }
                return try scan(page)
            }
            guard !item.isEmpty else { continue }
            if library {
                length += item.utf16.count
                pages.append(["page": index + 1, "text": item, "ocr": scanned != previous])
            } else {
                let section = uiText("[Página \(index+1)]\n", "[Page \(index+1)]\n") + item
                length += section.utf16.count + 2
                sections.append(section)
            }
            guard length <= 600_000 else { throw Failure(uiText("O PDF ultrapassa 600 000 caracteres.", "This PDF exceeds 600,000 characters.")) }
        }
        if library {
            return pages.isEmpty ? nil : ["nativePages": pages]
        }
        guard !sections.isEmpty else { return nil }
        return ["nativeText": sections.joined(separator: "\n\n"), "ocr": scanned > 0]
    }

    static func pdf(_ bytes: Data) throws -> Message? {
        // Sem resultado nativo, conserva-se a extração de PDF do serviço para os anexos.
        try readPages(bytes, library: false, cancelled: { false })
    }

    static func shelf(_ bytes: Data, pdf: Bool, cancelled: () -> Bool = { false }) throws -> Message {
        guard !cancelled() else { throw Failure(uiText("Leitura interrompida.", "Reading stopped.")) }
        if pdf {
            guard let result = try readPages(bytes, library: true, cancelled: cancelled) else {
                throw Failure(uiText("Escolhe um PDF legível, com cópia permitida e até 600 páginas.", "Choose a readable PDF with copying allowed and up to 600 pages."))
            }
            return result
        }
        let image = try sourceImage(bytes)
        let text = try recognize(image, level: .fast).trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty else { throw Failure(uiText("Não encontrei texto na imagem para a biblioteca.", "No text found in this image for the library.")) }
        guard text.utf16.count <= 600_000 else { throw Failure(uiText("A imagem ultrapassa 600 000 caracteres.", "This image exceeds 600,000 characters.")) }
        return ["nativePages": [["page": 0, "text": text, "ocr": true]]]
    }
}

private extension OrchardApp {
    func attach(_ requested: String, id: Any, project: String? = nil) {
        let pasted = project == nil ? clipboardImages.removeValue(forKey: requested) : nil
        var chosen = chosenFiles.remove(requested)
        #if DEBUG
        if project == nil {
            chosen = requested
        } else if let base = ProcessInfo.processInfo.environment["ORCHARD_TEST_DATA"],
                  ProcessInfo.processInfo.environment["ORCHARD_TEST_JS"] != nil {
            let folder = URL(fileURLWithPath: base).deletingLastPathComponent().appendingPathComponent("project")
            if folder.appendingPathComponent((requested as NSString).lastPathComponent).path == requested {
                chosen = requested
            }
        }
        #endif
        guard let path = chosen ?? (pasted == nil ? nil : requested) else {
            fail(id, requested.hasPrefix(uiText("Colagem-", "Pasted-")) ? uiText("Volta a colar a imagem. Cada anexo admite até 20 MiB.", "Paste the image again. Each attachment can be up to 20 MiB.")
                 : uiText("Escolhe o ficheiro no Finder ou arrasta-o para esta janela.", "Select the file in Finder or drag it to this window."))
            return
        }
        // Reconstruir sempre o pedido. Não aceitar texto ou páginas enviados pelo JavaScript.
        let request: Message
        if let project {
            request = ["action": "shelfImport", "path": path, "id": id, "pid": project]
        } else {
            request = ["action": "attach", "path": path, "id": id]
        }
        let ext = (path as NSString).pathExtension.lowercased()
        guard pasted != nil || ext == "pdf" || Media.images.contains(ext) else {
            service.send(request)
            return
        }
        let session = mediaSession
        imaging.async { [weak self] in
            do {
                guard !session.isCancelled else { throw Media.Failure(uiText("Leitura interrompida.", "Reading stopped.")) }
                let bytes = try pasted ?? Media.read(path, library: project != nil)
                let fields: Message
                if project != nil {
                    fields = try Media.shelf(bytes, pdf: ext == "pdf", cancelled: { session.isCancelled })
                } else if ext == "pdf" {
                    do { fields = try Media.pdf(bytes) ?? [:] }
                    catch let error as Media.Failure { throw error }
                    catch { fields = [:] }
                } else {
                    fields = try Media.picture(bytes)
                }
                let obj = request.merging(fields) { first, _ in first }
                DispatchQueue.main.async { [weak self] in
                    guard let self else { return }
                    guard !session.isCancelled, !vaultLocked else {
                        fail(id,uiText("A sessão mudou. Volta a escolher o documento.", "The session changed. Choose the document again."))
                        return
                    }
                    service.send(obj)
                }
            } catch {
                DispatchQueue.main.async { [weak self] in self?.fail(id, error.localizedDescription) }
            }
        }
    }

    func saveDocumentAs(_ obj: Message, id: Any) {
        guard window.isKeyWindow, window.attachedSheet == nil, !windowClosed else {
            fail(id, uiText("Abre a janela principal do Orchard para guardar.", "Open the main Orchard window to save.")); return
        }
        guard let name = obj["name"] as? String, let ext = DocumentExport.simpleExtension(name),
              let encoded = obj["bytes"] as? String, encoded.utf8.count <= 5_592_408,
              let data = Data(base64Encoded: encoded), (1...4_194_304).contains(data.count),
              data.base64EncodedString() == encoded else {
            fail(id,uiText("Confere o nome, o formato e o tamanho do documento (até 4 MiB).", "Check the name, format and file size (up to 4 MiB).")); return
        }
        let panel = NSSavePanel()
        panel.nameFieldStringValue = name
        panel.isExtensionHidden = false
        panel.canSelectHiddenExtension = false
        panel.canCreateDirectories = true
        panel.prompt = uiText("Guardar", "Save")
        panel.message = uiText("Guardar como novo ficheiro .\(ext). Escolhe um nome que ainda não exista.", "Save as a new .\(ext) file. Choose a name that is not already in use.")
        let session = mediaSession
        panel.beginSheetModal(for: window) { [weak self] result in
            guard let self else { return }
            guard result == .OK, let url = panel.url, !session.isCancelled,
                  !self.vaultLocked, !self.windowClosed else { self.ok(id, ["saved": false]); return }
            guard url.isFileURL, DocumentExport.simpleExtension(url.lastPathComponent) == ext else {
                self.fail(id,uiText("Escolhe um nome simples com a extensão .\(ext).", "Choose a simple name ending in .\(ext).")); return
            }
            self.imaging.async { [weak self] in
                guard !session.isCancelled else {
                    DispatchQueue.main.async { [weak self] in self?.ok(id, ["saved": false]) }
                    return
                }
                let fd = Darwin.open(url.path, O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0o600)
                guard fd >= 0 else {
                    let error = errno == EEXIST ? uiText("O ficheiro já existe. Escolhe outro nome.", "This file already exists. Choose a different name.") : uiText("Não consegui criar o ficheiro.", "Could not create the file.")
                    DispatchQueue.main.async { [weak self] in self?.fail(id, error) }
                    return
                }
                do {
                    let file = FileHandle(fileDescriptor: fd, closeOnDealloc: true)
                    try file.write(contentsOf: data)
                    try file.close()
                    DispatchQueue.main.async { [weak self] in self?.ok(id, ["saved": true]) }
                } catch {
                    DispatchQueue.main.async { [weak self] in self?.fail(id, uiText("Não consegui concluir a gravação.", "Could not finish saving.")) }
                }
            }
        }
    }

    private func chooseCircuit(id: Any) {
        guard window.attachedSheet == nil else { fail(id, uiText("Fecha o painel atual.", "Close the current panel.")); return }
        let session = mediaSession
        let panel = NSOpenPanel()
        panel.prompt = uiText("Importar JSON", "Import JSON")
        panel.allowedContentTypes = [.json]
        panel.resolvesAliases = false
        panel.allowsMultipleSelection = false
        panel.canChooseDirectories = false
        panel.beginSheetModal(for: window) { [weak self] result in
            guard let self else { return }
            guard result == .OK, let url = panel.url, !session.isCancelled,
                  !self.vaultLocked, !self.windowClosed else { self.ok(id, false); return }
            self.imaging.async { [weak self] in
                do {
                    let data = try Media.read(url.path, library: true, limit: 2 * 1024 * 1024)
                    guard let text = String(data: data, encoding: .utf8) else {
                        throw Media.Failure(uiText("Escolhe um circuito JSON em UTF-8.", "Choose a UTF-8 JSON circuit."))
                    }
                    DispatchQueue.main.async { [weak self] in
                        guard let self else { return }
                        guard !session.isCancelled, !self.vaultLocked, !self.windowClosed else {
                            self.ok(id, false); return
                        }
                        self.ok(id, ["text": text])
                    }
                } catch {
                    DispatchQueue.main.async { [weak self] in self?.fail(id, error.localizedDescription) }
                }
            }
        }
    }

    func export(_ obj: Message, id: Any) {
        guard window.attachedSheet == nil else {
            fail(id, uiText("Fecha o painel atual antes de guardar.", "Close the current panel before saving."))
            return
        }
        let session = mediaSession
        let circuit = obj["action"] as? String == "saveCircuit"
        let format = circuit ? "json" : (obj["action"] as? String == "saveImage" ? "png" : obj["format"] as? String)
        guard let format, circuit || ["png", "pdf", "md"].contains(format) else {
            fail(id, uiText("Formato de exportação inválido.", "Invalid export format."))
            return
        }
        let title = obj["title"] as? String ?? "Orchard AI"
        let safe = title.components(separatedBy: CharacterSet(charactersIn: "/:").union(.controlCharacters))
            .joined(separator: " ").trimmingCharacters(in: .whitespacesAndNewlines.union(CharacterSet(charactersIn: ".")))
        let panel = NSSavePanel()
        panel.allowedContentTypes = [UTType(filenameExtension: format) ?? .plainText]
        panel.nameFieldStringValue = String((safe.isEmpty ? "Orchard AI" : safe).prefix(50)) + "." + format
        panel.prompt = uiText("Guardar", "Save")
        panel.canCreateDirectories = true
        panel.beginSheetModal(for: window) { [weak self] result in
            guard let self else { return }
            guard result == .OK, let url = panel.url, !session.isCancelled,
                  !self.vaultLocked, !self.windowClosed else { ok(id, false); return }
            imaging.async { [weak self] in
                do {
                    let bytes = try DocumentExport.data(obj, format: format)
                    guard !session.isCancelled else { throw CancellationError() }
                    try bytes.write(to: url, options: .atomic)
                    DispatchQueue.main.async { [weak self] in self?.ok(id) }
                } catch {
                    DispatchQueue.main.async { [weak self] in self?.fail(id, error.localizedDescription) }
                }
            }
        }
    }
}

enum DocumentExport {
    static func simpleExtension(_ name: String) -> String? {
        let ext = (name as NSString).pathExtension.lowercased()
        guard name.utf8.count <= 255, !name.hasPrefix("."),
              name == name.trimmingCharacters(in: .whitespacesAndNewlines),
              name.rangeOfCharacter(from: .controlCharacters.union(.init(charactersIn: "/\\:<>\"|?*"))) == nil,
              ["docx","xlsx","pptx","pdf","md","txt","html","svg","mmd","csv"].contains(ext) else { return nil }
        return ext
    }

    static func data(_ obj: Message, format: String) throws -> Data {
        if format == "png" {
            var value = obj["image"] as? String ?? ""
            let prefix = "data:image/png;base64,"
            if value.hasPrefix(prefix) { value.removeFirst(prefix.count) }
            guard value.utf8.count <= 28_000_000, let bytes = Data(base64Encoded: value),
                  bytes.starts(with: [137, 80, 78, 71, 13, 10, 26, 10]),
                  let source = CGImageSourceCreateWithData(bytes as CFData, nil),
                  CGImageSourceGetCount(source) > 0 else {
                throw Media.Failure(uiText("A imagem PNG não é válida.", "Invalid PNG image."))
            }
            return bytes
        }
        guard let text = obj["text"] as? String, !text.isEmpty, text.utf8.count <= 8 * 1024 * 1024 else {
            throw Media.Failure(uiText("A conversa está vazia ou excede o limite de exportação de 8 MiB.", "The chat is empty or exceeds the 8 MiB export limit."))
        }
        return try format == "pdf" ? document(text) : Data(text.utf8)
    }

    private static func document(_ text: String) throws -> Data {
        let error = Media.Failure(uiText("Não consegui criar o PDF. Experimenta exportar em Markdown.", "Could not create the PDF. Try exporting as Markdown."))
        let bytes = NSMutableData()
        var paper = CGRect(x: 0, y: 0, width: 595, height: 842)
        guard let consumer = CGDataConsumer(data: bytes as CFMutableData),
              let ctx = CGContext(consumer: consumer, mediaBox: &paper, nil) else { throw error }
        let accent = CGColor(srgbRed: 0.12, green: 0.35, blue: 0.24, alpha: 1)
        let fontKey = NSAttributedString.Key(kCTFontAttributeName as String)
        let colorKey = NSAttributedString.Key(kCTForegroundColorAttributeName as String)
        let body = CTFontCreateWithName("Helvetica" as CFString, 11, nil)
        let bold = CTFontCreateWithName("Helvetica-Bold" as CFString, 13, nil)
        let title = CTFontCreateWithName("Helvetica-Bold" as CFString, 19, nil)
        let code = CTFontCreateWithName("Menlo" as CFString, 9.5, nil)
        let article = NSMutableAttributedString(string: "")
        var fenced = false
        text.enumerateLines { value, _ in
            if value.hasPrefix("```") { fenced.toggle(); return }
            let heading = !fenced && (value.hasPrefix("# ") || value.hasPrefix("## "))
            var line = value
            var attributes: [NSAttributedString.Key: Any] = [fontKey: fenced ? code : body]
            if heading {
                let primary = value.hasPrefix("# ")
                line = String(value.dropFirst(primary ? 2 : 3))
                attributes[fontKey] = primary ? title : bold
                attributes[colorKey] = accent
            }
            article.append(NSAttributedString(string: line + "\n", attributes: attributes))
        }
        let formatter = CTFramesetterCreateWithAttributedString(article)
        let rect = paper.insetBy(dx: 48, dy: 56)
        let path = CGPath(rect: rect, transform: nil)
        var at = 0, page = 1
        repeat {
            let frame = CTFramesetterCreateFrame(formatter, CFRange(location: at, length: 0), path, nil)
            let count = CTFrameGetVisibleStringRange(frame).length
            guard count > 0, page <= 2000 else { throw error }
            ctx.beginPDFPage(nil)
            ctx.textMatrix = .identity
            CTFrameDraw(frame, ctx)
            let label = NSAttributedString(string: "Orchard AI  ·  \(page)",
                                           attributes: [fontKey: body, colorKey: accent])
            ctx.textPosition = CGPoint(x: 48, y: 28)
            CTLineDraw(CTLineCreateWithAttributedString(label), ctx)
            ctx.endPDFPage()
            at += count
            page += 1
        } while at < article.length
        ctx.closePDF()
        return bytes as Data
    }
}

// Serviço de seleção, painel flutuante e atalhos. A segunda janela nunca tem acesso
// à ponte da conversa, ao histórico, a ficheiros ou às permissões do serviço.
private let quickPage = resources.appendingPathComponent("ui/accessQuick.html")
private let shortcutCode: OSType = 0x4F524348

private extension OrchardApp {
    func endAccessSession() {
        microphoneSession = UUID()
        recording?.stop()
        recording = nil
        transcriptionJob?.cancel()
        if let process = captureJob, process.isRunning { process.terminate() }
        serviceSelection = nil
        serviceFiles = nil
        hideQuick()
    }

    func endAccess() {
        endAccessSession()
        _ = setShortcut(false)
    }

    func setShortcut(_ enabled: Bool) -> Bool {
        guard enabled else {
            if let key = shortcutKey { UnregisterEventHotKey(key) }
            if let handler = shortcutHandler { RemoveEventHandler(handler) }
            shortcutKey = nil
            shortcutHandler = nil
            return true
        }
        if shortcutKey != nil { return true }
        guard NSApp.activationPolicy() != .prohibited else { return false }
        let target = GetApplicationEventTarget()
        var type = EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed))
        let status = InstallEventHandler(target, { _, event, _ in
            var id = EventHotKeyID()
            guard GetEventParameter(event, EventParamName(kEventParamDirectObject),
                      EventParamType(typeEventHotKeyID), nil, MemoryLayout<EventHotKeyID>.size, nil, &id) == noErr,
                  id.signature == shortcutCode, id.id == 1 else { return OSStatus(eventNotHandledErr) }
            Task { @MainActor in
                guard let app = NSApp.delegate as? OrchardApp, app.shortcutKey != nil else { return }
                if app.quickWindow?.isKeyWindow == true { app.hideQuick() } else { app.openQuick() }
            }
            return noErr
        }, 1, &type, nil, &shortcutHandler)
        guard status == noErr else { return false }
        let id = EventHotKeyID(signature: shortcutCode, id: 1)
        guard RegisterEventHotKey(UInt32(kVK_Space), UInt32(optionKey), id, target, 0, &shortcutKey) == noErr else {
            _ = setShortcut(false)
            return false
        }
        return true
    }

    func openQuick(text: String = "") {
        guard !vaultLocked, interfaceReady, window.attachedSheet == nil else { showWindow(); return }
        if text.isEmpty, let panel = quickWindow, panel.isVisible {
            panel.makeKeyAndOrderFront(nil)
            NSApp.activate()
            return
        }
        hideQuick()
        serviceSelection = text
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .nonPersistent()
        config.preferences.javaScriptCanOpenWindowsAutomatically = false
        OrchardLanguage.prepare(config.userContentController)
        config.userContentController.add(self, name: "orchardQuick")
        let frame = NSRect(x: 0, y: 0, width: 548, height: 259)
        let panel = NSPanel(contentRect: frame, styleMask: [.titled,.closable], backing: .buffered, defer: false)
        panel.title = "Orchard AI"
        panel.isReleasedWhenClosed = false
        panel.delegate = self
        panel.isFloatingPanel = true
        panel.level = .floating
        panel.collectionBehavior = [.moveToActiveSpace, .fullScreenAuxiliary]
        let view = WKWebView(frame: frame, configuration: config)
        quickWindow = panel
        quickWeb = view
        view.navigationDelegate = self
        panel.contentView = view
        view.loadFileURL(quickPage, allowingReadAccessTo: quickPage.deletingLastPathComponent())
        panel.center()
        panel.makeKeyAndOrderFront(nil)
        panel.makeFirstResponder(view)
        NSApp.activate()
    }

    func hideQuick() {
        quickWeb?.configuration.userContentController.removeScriptMessageHandler(forName: "orchardQuick")
        quickWeb?.navigationDelegate = nil
        quickWeb = nil
        quickWindow?.delegate = nil
        quickWindow?.orderOut(nil)
        quickWindow = nil
        serviceSelection = nil
    }

    func quickMessage(_ message: WKScriptMessage) {
        guard !vaultLocked, interfaceReady, let view = quickWeb, message.webView === view,
              message.frameInfo.isMainFrame, message.frameInfo.request.url?.standardizedFileURL == quickPage.standardizedFileURL,
              let data = message.body as? Message, let op = data["action"] as? String else { return }
        if op == "ready" {
            let text = serviceSelection ?? ""
            serviceSelection = nil
            view.callAsyncJavaScript("window.fillQuick(value)", arguments: ["value": text],
                                     in: nil, in: .page, completionHandler: nil)
        } else if op == "cancel" { hideQuick() }
        else if op == "compose", let text = data["text"] as? String, text.utf16.count <= 12000,
                !text.isEmpty, quickWindow?.isKeyWindow == true {
            hideQuick()
            showWindow()
            emit(["event":"accessText","text":text])
        }
    }

    // O Serviço é chamado pela aplicação de origem, com o conteúdo que o utilizador
    // selecionou. Não há monitorização global do teclado nem leitura do clipboard.
    @objc func orchardSelection(_ board: NSPasteboard, userData: String?, error: AutoreleasingUnsafeMutablePointer<NSString?>) {
        guard !vaultLocked, let text = board.string(forType: .string), !text.isEmpty, text.utf16.count <= 11500 else {
            error.pointee = uiText("Desbloqueia o Orchard e seleciona até 11 500 caracteres.", "Unlock Orchard and select up to 11,500 characters.") as NSString; return
        }
        if interfaceReady { openQuick(text: text) } else { serviceSelection = text }
    }

    @objc func orchardFiles(_ board: NSPasteboard, userData: String?, error: AutoreleasingUnsafeMutablePointer<NSString?>) {
        guard !vaultLocked, let files = board.readObjects(forClasses: [NSURL.self],
                options: [.urlReadingFileURLsOnly:true]) as? [URL],
              (1...6).contains(files.count), files.allSatisfy({ $0.isFileURL && ($0.host ?? "").isEmpty }) else {
            error.pointee = uiText("Desbloqueia o Orchard e seleciona entre um e seis ficheiros locais.", "Unlock Orchard and select one to six local files.") as NSString; return
        }
        serviceFiles = files.map(\.path)
        flushServices()
    }

    func flushServices() {
        guard !vaultLocked, interfaceReady else { return }
        if let paths = serviceFiles {
            serviceFiles = nil
            showWindow()
            web.onDrop?(paths)
        } else if let text = serviceSelection, quickWindow == nil {
            openQuick(text: text)
        }
    }

    func captureRegion(_ id: Any) {
        guard window.isKeyWindow, NSApp.isActive, captureJob == nil, !vaultLocked else {
            fail(id, uiText("Abre o Orchard antes de capturar uma região.", "Open Orchard before capturing a region.")); return
        }
        let session = mediaSession
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent("orchard-snap-" + UUID().uuidString)
        let file = dir.appendingPathComponent("regiao.png")
        let process = Process()
        process.executableURL = URL(fileURLWithPath: "/usr/sbin/screencapture")
        process.arguments = ["-i", "-x", "-t", "png", file.path]
        process.standardOutput = FileHandle.nullDevice
        process.standardError = FileHandle.nullDevice
        process.terminationHandler = { [weak self] task in
            let data = task.terminationStatus == 0 ? try? Media.read(file.path) : nil
            try? FileManager.default.removeItem(at: dir)
            Task { @MainActor in
                guard let self else { return }
                self.captureJob = nil
                guard !session.isCancelled, !self.vaultLocked, !self.windowClosed else {
                    self.fail(id, uiText("Captura cancelada.", "Capture canceled.")); return
                }
                self.showWindow()
                guard let data, !data.isEmpty else {
                    self.fail(id, uiText("Captura cancelada ou indisponível. Verifica a permissão de gravação do ecrã.", "Capture canceled or unavailable. Check screen recording permissions."))
                    return
                }
                self.web.onImage?(data)
                self.ok(id)
            }
        }
        do {
            try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: false, attributes: [.posixPermissions:0o700])
            window.orderOut(nil)
            captureJob = process
            try process.run()
        } catch {
            captureJob = nil
            try? FileManager.default.removeItem(at: dir)
            showWindow()
            fail(id, uiText("Não foi possível iniciar a captura.", "Could not start capture."))
        }
    }

    func transcribeFile(_ id: Any) {
        guard window.isKeyWindow, transcriptionJob == nil, recording == nil else {
            fail(id, uiText("Termina primeiro a gravação ou transcrição em curso.", "Finish the current recording or transcription first.")); return
        }
        let panel = NSOpenPanel()
        panel.canChooseDirectories = false
        panel.allowsMultipleSelection = false
        panel.allowedContentTypes = [.audio,.movie]
        panel.prompt = uiText("Transcrever no Mac", "Transcribe on Mac")
        let session = mediaSession
        panel.beginSheetModal(for: window) { [weak self] response in
            guard let self else { return }
            guard response == .OK, let url = panel.url, !session.isCancelled, !self.vaultLocked else {
                self.ok(id,""); return
            }
            self.transcriptionJob = Task {
                defer { self.transcriptionJob = nil }
                do {
                    let text = try await Recording.file(url)
                    try Task.checkCancellation()
                    guard !session.isCancelled, !self.vaultLocked else { throw CancellationError() }
                    self.ok(id, text)
                } catch is CancellationError { self.ok(id, "") }
                catch {
                    self.fail(id, uiText("Escolhe áudio ou vídeo local com voz em português, até 15 minutos e 500 MiB. Verifica o ditado local do Mac.", "Choose a local audio or video file with English speech, up to 15 minutes and 500 MiB. Check on-device dictation on this Mac."))
                }
            }
        }
    }

    func integrate(_ data: Message, id: Any) {
        guard window.isKeyWindow, window.attachedSheet == nil, !vaultLocked,
              let op = data["kind"] as? String, let text = data["text"] as? String,
              !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
              text.utf16.count <= (op == "note" ? 12000 : 160), !text.contains("\0") else {
            fail(id,uiText("Confirma o texto na janela do Orchard.", "Confirm the text in the Orchard window.")); return
        }
        let alert = NSAlert()
        var date: Date?
        var minutes = 0
        switch op {
        case "calendar":
            guard let at = data["at"] as? Double, at.isFinite, (0...253370764800000).contains(at),
                  let length = data["minutes"] as? Int, (1...1440).contains(length) else {
                fail(id,uiText("Verifica a data e a duração.", "Check the date and duration.")); return
            }
            let start = Date(timeIntervalSince1970: at / 1000)
            date = start
            minutes = length
            alert.messageText = uiText("Adicionar ao calendário predefinido?", "Add to your default calendar?")
            alert.informativeText = text + "\n" + start.formatted() + " · " + String(length) + uiText(" min\nO evento pode sincronizar com outros dispositivos.", " min\nThe event may sync to other devices.")
        case "note":
            alert.messageText = uiText("Criar esta nota nas Notas?", "Create this note in Notes?")
            alert.informativeText = uiText("A conta predefinida pode sincronizar a nota com outros dispositivos.\n\n", "Your default account may sync the note to other devices.\n\n") + String(text.prefix(500)) + (text.count > 500 ? "…" : "")
        case "shortcut":
            alert.messageText = uiText("Executar este atalho da Apple?", "Run this Apple shortcut?")
            alert.informativeText = "«" + text + uiText("»\nO atalho usa as suas próprias permissões e pode comunicar com serviços externos. Confirma o conteúdo do atalho na app Atalhos.", "»\nThe shortcut uses its own permissions and can communicate with external services. Check its contents in Shortcuts.")
        default: fail(id,uiText("Integração indisponível.", "Integration unavailable.")); return
        }
        let session = mediaSession
        alert.addButton(withTitle: uiText("Cancelar", "Cancel"))
        alert.addButton(withTitle: uiText("Autorizar uma vez", "Allow once"))
        alert.beginSheetModal(for: window) { [weak self] answer in
            guard let self else { return }
            guard answer == .alertSecondButtonReturn, !session.isCancelled, !self.vaultLocked else {
                self.ok(id, false); return
            }
            Task { @MainActor in
                do {
                    guard !session.isCancelled, !self.vaultLocked else { throw CancellationError() }
                    if let date {
                        let store = EKEventStore()
                        guard try await store.requestWriteOnlyAccessToEvents(), !session.isCancelled,
                              !self.vaultLocked, let calendar = store.defaultCalendarForNewEvents else { throw CancellationError() }
                        let event = EKEvent(eventStore: store)
                        event.calendar = calendar
                        event.title = text
                        event.startDate = date
                        event.endDate = date.addingTimeInterval(Double(minutes) * 60)
                        try store.save(event, span: .thisEvent)
                    } else if op == "note" {
                        try Self.makeNote(text)
                    } else {
                        var url = URLComponents(string: "shortcuts://run-shortcut")!
                        url.queryItems = [URLQueryItem(name:"name", value:text)]
                        guard let target = url.url, NSWorkspace.shared.open(target) else { throw CancellationError() }
                    }
                    self.ok(id, true)
                } catch {
                    self.fail(id,uiText("Não foi possível concluir. Confirma as permissões e a conta nas definições do sistema.", "Could not complete the request. Check permissions and your account in System Settings."))
                }
            }
        }
    }

    static func makeNote(_ text: String) throws {
        // O texto viaja como argumento, nunca interpolado no código AppleScript.
        let script = NSAppleScript(source: """
            on orchardnote(contentsHTML)
               tell application id "com.apple.Notes"
                  make new note with properties {body:contentsHTML}
               end tell
            end orchardnote
            """)
        let html = text.replacingOccurrences(of:"&",with:"&amp;").replacingOccurrences(of:"<",with:"&lt;")
            .replacingOccurrences(of:">",with:"&gt;").replacingOccurrences(of:"\n",with:"<br>")
        let params = NSAppleEventDescriptor.list()
        params.insert(NSAppleEventDescriptor(string: html), at: 1)
        let event = NSAppleEventDescriptor(eventClass: AEEventClass(kASAppleScriptSuite), eventID: AEEventID(kASSubroutineEvent),
            targetDescriptor:nil,returnID:AEReturnID(kAutoGenerateReturnID),transactionID:AETransactionID(kAnyTransactionID))
        event.setParam(NSAppleEventDescriptor(string:"orchardnote"),forKeyword:AEKeyword(keyASSubroutineName))
        event.setParam(params,forKeyword:AEKeyword(keyDirectObject))
        var reason: NSDictionary?
        guard let script else { throw CancellationError() }
        script.executeAppleEvent(event,error:&reason)
        if reason != nil { throw CancellationError() }
    }
}

private extension Recording {
    static func file(_ url: URL) async throws -> String {
        let values = try url.resourceValues(forKeys: [.isRegularFileKey,.isSymbolicLinkKey,.fileSizeKey])
        guard url.isFileURL, values.isRegularFile == true, values.isSymbolicLink == false,
              (values.fileSize ?? Int.max) <= 500 * 1024 * 1024 else { throw CocoaError(.fileReadTooLarge) }
        let asset = AVURLAsset(url: url, options: [AVURLAssetReferenceRestrictionsKey: AVAssetReferenceRestrictions.forbidAll.rawValue])
        let seconds = try await asset.load(.duration).seconds
        guard seconds.isFinite, seconds > 0, seconds <= 900,
              let track = try await asset.loadTracks(withMediaType: .audio).first else { throw CocoaError(.fileReadCorruptFile) }
        let reader = try AVAssetReader(asset: asset)
        let output = AVAssetReaderTrackOutput(track: track, outputSettings: [
            AVFormatIDKey: kAudioFormatLinearPCM, AVSampleRateKey: 16000, AVNumberOfChannelsKey: 1,
            AVLinearPCMBitDepthKey: 16, AVLinearPCMIsFloatKey: false, AVLinearPCMIsBigEndianKey: false
        ])
        guard reader.canAdd(output), let format = AVAudioFormat(commonFormat: .pcmFormatInt16,
                    sampleRate: 16_000, channels: 1, interleaved: false) else { throw CocoaError(.fileReadCorruptFile) }
        reader.add(output)
        guard reader.startReading() else { throw CocoaError(.fileReadCorruptFile) }
        defer { reader.cancelReading() }
        var frames = 0
        let (stream, continuation) = AsyncStream<AnalyzerInput>.makeStream()
        while let sample = output.copyNextSampleBuffer() {
            try Task.checkCancellation()
            guard let data = sample.dataBuffer else { continue }
            let bytes = CMBlockBufferGetDataLength(data)
            frames += bytes/2
            guard frames <= 16_000*900, bytes > 0, bytes % 2 == 0,
                  let chunk = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: AVAudioFrameCount(bytes/2)),
                  let dst = chunk.int16ChannelData?[0],
                  CMBlockBufferCopyDataBytes(data, atOffset:0, dataLength:bytes, destination:dst) == noErr else {
                throw CocoaError(.fileReadCorruptFile)
            }
            chunk.frameLength = chunk.frameCapacity
            continuation.yield(AnalyzerInput(buffer: chunk))
        }
        continuation.finish()
        guard reader.status == .completed, frames > 0 else { throw CocoaError(.fileReadCorruptFile) }
        let text = try await words(stream)
        guard !text.isEmpty else { throw CocoaError(.fileReadCorruptFile) }
        return text
    }
}
