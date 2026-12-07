// Ollama Studio – native macOS-Hülle.
// Startet den mitgelieferten Python-Server und zeigt die Oberfläche in einem eigenen Fenster.
import Cocoa
import WebKit

final class AppDelegate: NSObject, NSApplicationDelegate, WKUIDelegate, WKNavigationDelegate {
    var window: NSWindow!
    var webView: WKWebView!
    var server: Process?
    var serverLog = ""
    var loaded = false
    var quitting = false

    func applicationDidFinishLaunching(_ notification: Notification) {
        buildMenu()
        buildWindow()
        startServer()
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }

    func applicationWillTerminate(_ notification: Notification) {
        quitting = true
        if let p = server, p.isRunning { p.terminate(); p.waitUntilExit() }
    }

    // MARK: Fenster
    func buildWindow() {
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .default()  // Chatverlauf (localStorage) bleibt erhalten
        webView = WKWebView(frame: .zero, configuration: config)
        webView.uiDelegate = self
        webView.navigationDelegate = self
        webView.allowsMagnification = true
        if #available(macOS 13.3, *) { webView.isInspectable = true }

        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1180, height: 800),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable],
                          backing: .buffered, defer: false)
        window.title = "Ollama Studio"
        window.minSize = NSSize(width: 640, height: 420)
        window.contentView = webView
        window.setFrameAutosaveName("OllamaStudioMain")
        window.center()
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        webView.loadHTMLString(statusPage("Starte…", "Der lokale Server wird gestartet."), baseURL: nil)
    }

    func statusPage(_ title: String, _ text: String) -> String {
        let esc = text.replacingOccurrences(of: "&", with: "&amp;").replacingOccurrences(of: "<", with: "&lt;")
        return """
        <html><body style="font:15px -apple-system;padding:40px;color:#333;background:#f7f7f5">
        <h2>\(title)</h2><pre style="white-space:pre-wrap;font:13px ui-monospace,monospace">\(esc)</pre></body></html>
        """
    }

    // MARK: Server
    func findPython() -> String? {
        let candidates = [
            "/opt/homebrew/bin/python3",
            "/usr/local/bin/python3",
            "/Library/Frameworks/Python.framework/Versions/Current/bin/python3",
            "/Library/Developer/CommandLineTools/usr/bin/python3",
            "/Applications/Xcode.app/Contents/Developer/usr/bin/python3",
            "/usr/bin/python3",
        ]
        return candidates.first { FileManager.default.isExecutableFile(atPath: $0) }
    }

    func startServer() {
        guard let res = Bundle.main.resourcePath else { return }
        let script = res + "/app/server.py"
        guard let python = findPython() else {
            showError("Python 3 wurde nicht gefunden.",
                      "Bitte Python installieren: Terminal öffnen und eingeben\n\n    xcode-select --install\n\noder Python von python.org installieren. Danach die App neu starten.")
            return
        }
        let support = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("Ollama Studio", isDirectory: true)
        try? FileManager.default.createDirectory(at: support, withIntermediateDirectories: true)

        let p = Process()
        p.executableURL = URL(fileURLWithPath: python)
        p.arguments = ["-u", script, "--no-browser", "--port", "8765"]
        p.currentDirectoryURL = FileManager.default.homeDirectoryForCurrentUser
        var env = ProcessInfo.processInfo.environment
        env["OS_CONFIG"] = support.appendingPathComponent("config.json").path
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        // Programme aus Homebrew & Co. auffindbar machen (Apps aus dem Finder haben einen sehr kurzen PATH)
        env["PATH"] = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:" + (env["PATH"] ?? "")
        p.environment = env

        let pipe = Pipe()
        p.standardOutput = pipe
        p.standardError = pipe
        pipe.fileHandleForReading.readabilityHandler = { [weak self] h in
            let data = h.availableData
            guard !data.isEmpty, let s = String(data: data, encoding: .utf8) else { return }
            DispatchQueue.main.async { self?.handleServerOutput(s) }
        }
        p.terminationHandler = { [weak self] proc in
            DispatchQueue.main.async {
                guard let self = self, !self.quitting else { return }
                self.showError("Der Server wurde unerwartet beendet (Code \(proc.terminationStatus)).", self.serverLog)
            }
        }
        do { try p.run(); server = p } catch {
            showError("Server konnte nicht gestartet werden.", "\(error.localizedDescription)\n\nPython: \(python)")
        }
    }

    func handleServerOutput(_ s: String) {
        serverLog += s
        if loaded { return }
        guard let r = serverLog.range(of: #"http://127\.0\.0\.1:\d+"#, options: .regularExpression),
              let url = URL(string: String(serverLog[r])) else { return }
        loaded = true
        webView.load(URLRequest(url: url))
    }

    func showError(_ title: String, _ detail: String) {
        webView.loadHTMLString(statusPage(title, detail), baseURL: nil)
    }

    // MARK: WKUIDelegate – alert/confirm/Dateiauswahl/neue Fenster
    func webView(_ webView: WKWebView, runJavaScriptAlertPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping () -> Void) {
        let a = NSAlert(); a.messageText = message; a.addButton(withTitle: "OK")
        a.beginSheetModal(for: window) { _ in completionHandler() }
    }

    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        let a = NSAlert(); a.messageText = message
        a.addButton(withTitle: "OK"); a.addButton(withTitle: "Abbrechen")
        a.beginSheetModal(for: window) { r in completionHandler(r == .alertFirstButtonReturn) }
    }

    func webView(_ webView: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping ([URL]?) -> Void) {
        let panel = NSOpenPanel()
        panel.allowsMultipleSelection = parameters.allowsMultipleSelection
        panel.canChooseDirectories = false
        panel.beginSheetModal(for: window) { r in completionHandler(r == .OK ? panel.urls : nil) }
    }

    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration,
                 for navigationAction: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        if let url = navigationAction.request.url { NSWorkspace.shared.open(url) }  // Links im Standardbrowser
        return nil
    }

    func webView(_ webView: WKWebView, decidePolicyFor navigationAction: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        if let url = navigationAction.request.url, let host = url.host,
           host != "127.0.0.1", host != "localhost", navigationAction.navigationType == .linkActivated {
            NSWorkspace.shared.open(url); decisionHandler(.cancel); return
        }
        decisionHandler(.allow)
    }

    // MARK: Menü (ohne Bearbeiten-Menü funktionieren Cmd+C/V im WebView nicht)
    @objc func reload() { webView.reload() }
    @objc func openConfigFolder() {
        let support = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("Ollama Studio", isDirectory: true)
        NSWorkspace.shared.open(support)
    }

    func buildMenu() {
        let main = NSMenu()
        func sub(_ title: String, _ items: [NSMenuItem]) {
            let item = NSMenuItem(); let m = NSMenu(title: title)
            items.forEach { m.addItem($0) }; item.submenu = m; main.addItem(item)
        }
        func mi(_ t: String, _ a: Selector?, _ k: String, _ mods: NSEvent.ModifierFlags = .command) -> NSMenuItem {
            let i = NSMenuItem(title: t, action: a, keyEquivalent: k); i.keyEquivalentModifierMask = mods; return i
        }
        sub("Ollama Studio", [
            mi("Über Ollama Studio", #selector(NSApplication.orderFrontStandardAboutPanel(_:)), ""),
            .separator(),
            mi("Konfigurationsordner öffnen", #selector(openConfigFolder), ","),
            .separator(),
            mi("Ollama Studio ausblenden", #selector(NSApplication.hide(_:)), "h"),
            mi("Ollama Studio beenden", #selector(NSApplication.terminate(_:)), "q"),
        ])
        sub("Bearbeiten", [
            mi("Widerrufen", Selector(("undo:")), "z"),
            mi("Wiederholen", Selector(("redo:")), "Z", [.command, .shift]),
            .separator(),
            mi("Ausschneiden", #selector(NSText.cut(_:)), "x"),
            mi("Kopieren", #selector(NSText.copy(_:)), "c"),
            mi("Einsetzen", #selector(NSText.paste(_:)), "v"),
            mi("Alles auswählen", #selector(NSText.selectAll(_:)), "a"),
        ])
        sub("Darstellung", [
            mi("Neu laden", #selector(reload), "r"),
            mi("Vollbild", #selector(NSWindow.toggleFullScreen(_:)), "f", [.command, .control]),
        ])
        sub("Fenster", [
            mi("Im Dock ablegen", #selector(NSWindow.performMiniaturize(_:)), "m"),
            mi("Schließen", #selector(NSWindow.performClose(_:)), "w"),
        ])
        NSApp.mainMenu = main
    }
}

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
