// AUTONUITY™ HQ · your HQ in its own window · v1 · Mon Dec 14, 2026
// Opens <HQ folder>/HQ_Home.html from disk in a window of its own, never a browser tab, with the official
// North Star symbol (an .icns from 01_Company_Brain/Brand_Assets/Icons, copied byte for byte) as its icon.
// No server and no network listener: the page is read from disk, the way a browser reads a local file.
// The HQ page stays in the HQ window. Other HQ files you click (division pages, documents, PDFs, pictures) open in a
// document window of the app; files it cannot show (Word, spreadsheets) open in their usual app; web links open in
// your browser. Nothing opens by itself: only links you click.
// Build: build_app.sh beside this file. Check: "AUTONUITY HQ" --selftest <folder> [--clipboard] writes report.json and
// hq-app.png there, then quits. --clipboard also checks copying, and puts your clipboard back exactly afterwards.
// Inbox (since Mon Dec 14, 2026, at your request: "it should deliver right away"): in the HQ window, the Inbox's Send files
// your message in the HQ at once. The page hands it to the app; the app checks it and runs the HQ's own tool
// (02_Workforce/tools/workforce.py inbox-post, then render), with no shell and no network. It can file a message from you
// in the team Inbox and nothing else. Document windows and the fictional test page cannot use it.
// Automatic replies (since Tue Dec 15, 2026; the founder chose "Start from the app"): once your Send has filed a message,
// the app starts the automatic-reply helper (02_Workforce/tools/inbox_responder.py) in the background, if
// 02_Workforce/inbox_responder.json switches it on. Only your Send here starts it: workforce.py starts no programs.
// Self-test of a review copy: --selftest <folder> --hq <the copy's site folder> shows and files into that copy only, keeps
// nothing between runs, and also checks the Inbox's Send. --hq naming your real HQ keeps nothing and files nothing.
// Decisions (since Thu Dec 17, 2026; your words: "press a button confirm or not confirm or change within HQ"): the
// Confirm, Not confirm and Change buttons on the HQ's cards are taken by the app's own script, which runs in a script
// world the page cannot reach, and only from your real click on a visible button. The app records the press with the
// HQ's own tool (workforce.py decision-record, or decide for an approval-queue item), bound to the card's exact version
// and code, then starts the follow-through helper (02_Workforce/tools/followthrough.py) if 02_Workforce/followthrough.json
// switches it on. No Claude session can record such a press: the pre-action check refuses it.
// Attachments (since Thu Dec 17, 2026): the Inbox's Attach opens a file picker. Each document or picture you choose is
// copied into 13_Human_Approval_Centre/Inbox/Attachments, privately, with a plain-text copy where the app can make one.
// Programs, scripts and archives are refused.
// Boardroom (since Thu Dec 17, 2026): the Boardroom's Call, Send, Assign, Start, End, Cancel and your times go to the app, which
// checks them and runs the HQ's own tool (workforce.py meeting-founder or availability-set, then render). Then, if
// 02_Workforce/boardroom.json switches meeting runs on, it starts the meeting runner (02_Workforce/tools/boardroom.py) in the
// background. No Claude session can file these: the pre-action check refuses both commands. Nothing here approves anything.
// Decision Centre, voices and Call Mode (since Fri Dec 18, 2026; the founder's master upgrade, sections 03, 10 and 11): a card's
// buttons may say Approve, Decline and Send revision request (still recorded only through the app's own world, as above).
// Defer and Discuss in Boardroom, Save in Voice Settings, and Call Mode's contacts and outcome go to the app, which checks them
// and runs the HQ's own tool (workforce.py decision-defer, decision-discuss, voices-save, call-contacts or call-record, then
// render). None of them approves anything. No Claude session can file them: the pre-action check refuses the four that record.

import AppKit
import PDFKit
import UniformTypeIdentifiers
import WebKit

/// Only with --selftest and --hq: a review copy to show and file into instead of your HQ.
let hqOverride: URL? = {
    let a = CommandLine.arguments
    guard a.contains("--selftest"), let i = a.firstIndex(of: "--hq"), i + 1 < a.count else { return nil }
    return URL(fileURLWithPath: a[i + 1], isDirectory: true)
}()
// Public copy: the HQ folder is HQ_ROOT if set, otherwise the folder autonuity-hq in your home folder (where this repository is cloned).
let yourHQ = ProcessInfo.processInfo.environment["HQ_ROOT"].map { URL(fileURLWithPath: $0, isDirectory: true) }
    ?? URL(fileURLWithPath: NSHomeDirectory(), isDirectory: true).appendingPathComponent("autonuity-hq", isDirectory: true)
let hqFolder = hqOverride ?? yourHQ
let hqPage = hqFolder.appendingPathComponent("HQ_Home.html", isDirectory: false)
let hqFolderPath = hqFolder.resolvingSymlinksInPath().path
let hqPagePath = hqPage.resolvingSymlinksInPath().path
let brandNavy = NSColor(srgbRed: 9.0 / 255.0, green: 30.0 / 255.0, blue: 48.0 / 255.0, alpha: 1)   // #091E30, the HQ's own navy

enum Route: String {
    case home = "the HQ window"
    case document = "a document window of the HQ"
    case outside = "its usual app"
    case stay = "stays put"
}

func realPath(_ url: URL) -> String { url.standardizedFileURL.resolvingSymlinksInPath().path }

func insideHQ(_ url: URL) -> Bool { url.isFileURL && realPath(url).hasPrefix(hqFolderPath + "/") }

/// Pages, text, PDFs and pictures show inside the HQ; anything else (Word, spreadsheets) opens in its usual app.
func canShowInHQ(_ url: URL) -> Bool {
    let ext = url.pathExtension.lowercased()
    if ["md", "markdown", "txt", "csv"].contains(ext) { return true }
    guard let type = UTType(filenameExtension: ext) else { return false }
    return [UTType.html, .plainText, .pdf, .image].contains { type.conforms(to: $0) }
}

/// Where a link goes. The HQ page stays in the HQ window; nothing else opens unless you clicked it.
func route(_ url: URL, clicked: Bool) -> Route {
    if url.isFileURL && realPath(url) == hqPagePath { return .home }
    guard clicked else { return .stay }
    if url.isFileURL { return insideHQ(url) && canShowInHQ(url) ? .document : .outside }
    return ["http", "https", "mailto"].contains(url.scheme?.lowercased() ?? "") ? .outside : .stay
}

/// Frames inside a page may show HQ files only.
func frameAllowed(_ url: URL) -> Bool { url.scheme == "about" || insideHQ(url) }

/// Text documents (.md, .txt) in the HQ's colours, so they read like the rest of the HQ.
let textDocumentStyle = """
(() => {
  if (!/^text\\/(plain|markdown|x-markdown|csv)/.test(document.contentType || '')) return;
  const s = document.createElement('style');
  s.textContent = 'html{background:#091E30;color:#E0F8FF;color-scheme:dark}body{margin:0;padding:36px 28px}pre{font:16px/1.7 -apple-system,BlinkMacSystemFont,"Helvetica Neue",sans-serif;white-space:pre-wrap;overflow-wrap:anywhere;max-width:780px;margin:0 auto}';
  (document.head || document.documentElement).appendChild(s);
})();
"""

/// Self-test only: collects the page's own errors.
let errorProbe = "window.__hqErrors = []; addEventListener('error', e => __hqErrors.push(String(e.message) + ' @ ' + String(e.filename || '').split('/').pop() + ':' + e.lineno)); const __hqCE = console.error.bind(console); console.error = (...a) => { __hqErrors.push(a.map(String).join(' ')); __hqCE(...a); };"

@MainActor func pageAlert(_ message: String, in window: NSWindow) async {
    let alert = NSAlert()
    alert.messageText = "AUTONUITY HQ"
    alert.informativeText = message
    _ = await alert.beginSheetModal(for: window)
}

@MainActor func pageConfirm(_ message: String, in window: NSWindow) async -> Bool {
    let alert = NSAlert()
    alert.messageText = "AUTONUITY HQ"
    alert.informativeText = message
    alert.addButton(withTitle: "OK")
    alert.addButton(withTitle: "Cancel")
    return await alert.beginSheetModal(for: window) == .alertFirstButtonReturn
}

@MainActor func jsonEval(_ view: WKWebView, _ script: String) async -> Any {
    guard let text = try? await view.evaluateJavaScript(script) as? String, let data = text.data(using: .utf8),
          let value = try? JSONSerialization.jsonObject(with: data, options: [.fragmentsAllowed]) else { return "unreadable" }
    return value
}

// MARK: Inbox: Send files your message in the HQ at once (Mon Dec 14, 2026)

let inboxKinds: Set<String> = ["message", "question", "task", "update_request"]

// MARK: Attachments (since Thu Dec 17, 2026)

/// Documents and pictures only, the same list as workforce.py: never programs, scripts or archives.
let attachTypes: Set<String> = ["pdf", "doc", "docx", "rtf", "odt", "txt", "md", "csv", "xlsx", "xls", "pptx", "ppt", "png", "jpg", "jpeg", "heic", "gif", "webp"]
let attachMaxBytes = 25 * 1024 * 1024
let attachMaxCount = 5

func incomingFolder(_ ref: String) -> URL {
    hqFolder.appendingPathComponent("13_Human_Approval_Centre/Inbox/Attachments/_incoming/\(ref)", isDirectory: true)
}

/// A file name the HQ can keep: no folders, no hidden or control characters, at most 100 characters, its extension kept.
func keepableName(_ name: String) -> String {
    var n = String(String.UnicodeScalarView(name.unicodeScalars.filter { $0.value >= 0x20 && $0.value != 0x7f }))
    n = n.replacingOccurrences(of: "/", with: "-").replacingOccurrences(of: ":", with: "-").trimmingCharacters(in: .whitespaces)
    while n.contains("..") { n = n.replacingOccurrences(of: "..", with: ".") }
    while n.hasPrefix(".") { n.removeFirst() }
    if n.count > 100 {
        let ext = (n as NSString).pathExtension
        let stem = String((n as NSString).deletingPathExtension.prefix(max(1, 99 - ext.count)))
        n = ext.isEmpty ? String(n.prefix(100)) : stem + "." + ext
    }
    return n.isEmpty ? "attachment" : n
}

/// The plain text of a document, so your team can read it; nil for pictures, spreadsheets and slides.
func plainText(of url: URL) -> String? {
    let ext = url.pathExtension.lowercased()
    var text: String? = nil
    if ext == "pdf" {
        text = PDFDocument(url: url)?.string
    } else if ["doc", "docx", "rtf", "odt"].contains(ext) {
        let type: NSAttributedString.DocumentType = ext == "doc" ? .docFormat : ext == "docx" ? .officeOpenXML : ext == "odt" ? .openDocument : .rtf
        text = (try? NSAttributedString(url: url, options: [.documentType: type], documentAttributes: nil))?.string
    }
    guard let t = text?.trimmingCharacters(in: .whitespacesAndNewlines), !t.isEmpty else { return nil }
    return String(t.prefix(2_000_000))
}

/// Copies one file you picked into this message's folder, or says why not.
func stageAttachment(_ src: URL, ref: String) -> ([String: Any]?, String) {
    guard wholeMatch("M-[0-9]{8}-[0-9]{4}-[0-9a-f]{4}", ref) else { return (nil, "The message reference is not one the HQ page makes.") }
    let shown = src.lastPathComponent
    let name = keepableName(shown)
    let ext = (name as NSString).pathExtension.lowercased()
    guard attachTypes.contains(ext) else { return (nil, "\(shown): documents and pictures only. Programs, scripts and archives are never attached.") }
    guard let v = try? src.resourceValues(forKeys: [.isRegularFileKey, .isSymbolicLinkKey, .fileSizeKey, .isPackageKey]),
          v.isRegularFile == true, v.isSymbolicLink != true, v.isPackage != true, let size = v.fileSize else {
        return (nil, "\(shown): not an ordinary file.")
    }
    guard size <= attachMaxBytes else { return (nil, "\(shown) is over 25 MB.") }
    let fm = FileManager.default, dir = incomingFolder(ref)
    // The folders still missing, then a check that the nearest one that exists is inside the HQ (an existing folder resolves
    // the same way as the HQ's own path: macOS drops a leading /private only from paths that exist).
    var missing: [URL] = [], up = dir
    while !fm.fileExists(atPath: up.path) && missing.count < 8 { missing.insert(up, at: 0); up = up.deletingLastPathComponent() }
    let base = realPath(up)
    guard base == hqFolderPath || base.hasPrefix(hqFolderPath + "/") else { return (nil, "The attachments folder is not inside the HQ.") }
    do { for d in missing { try fm.createDirectory(at: d, withIntermediateDirectories: false, attributes: [.posixPermissions: 0o700]) } }
    catch { return (nil, "The attachments folder could not be made (\(error.localizedDescription)).") }
    let names = (try? fm.contentsOfDirectory(atPath: dir.path)) ?? []
    let files = names.filter { n in !(n.hasSuffix(".txt") && names.contains(String(n.dropLast(4)))) && !n.hasPrefix(".") }
    guard files.count < attachMaxCount else { return (nil, "At most \(attachMaxCount) attachments in one message.") }
    let next = (files.compactMap { Int($0.split(separator: "_").first ?? "") }.max() ?? 0) + 1
    let dest = dir.appendingPathComponent("\(next)_\(name)")
    do {
        try fm.copyItem(at: src, to: dest)
        try fm.setAttributes([.posixPermissions: 0o600], ofItemAtPath: dest.path)
    } catch { return (nil, "\(shown) could not be copied (\(error.localizedDescription)).") }
    let plain = ["txt", "md", "csv"].contains(ext)
    var text = plain
    if !plain, let t = plainText(of: dest) {
        text = fm.createFile(atPath: dest.path + ".txt", contents: Data(t.utf8), attributes: [.posixPermissions: 0o600])
    }
    return (["id": "_incoming/\(ref)/\(next)_\(name)", "name": name, "size": size, "text": text] as [String: Any], "")
}

/// Attach: a file picker over the HQ window, then each chosen file copied into the HQ. Closing the picker does nothing.
@MainActor func attachFiles(_ d: [String: Any], window: NSWindow?) async -> [String: Any] {
    let ref = d["ref"] as? String ?? ""
    guard wholeMatch("M-[0-9]{8}-[0-9]{4}-[0-9a-f]{4}", ref) else { return ["ok": false, "error": "The message reference is not one the HQ page makes."] }
    let panel = NSOpenPanel()
    panel.title = "Attach for your team"
    panel.message = "Choose documents or pictures for your team to review: up to 5, 25 MB each. Programs, scripts and archives are never attached."
    panel.prompt = "Attach"
    panel.canChooseFiles = true
    panel.canChooseDirectories = false
    panel.allowsMultipleSelection = true
    panel.resolvesAliases = true
    panel.allowedContentTypes = attachTypes.compactMap { UTType(filenameExtension: $0) }
    let response: NSApplication.ModalResponse
    if let w = window {
        response = await withCheckedContinuation { (c: CheckedContinuation<NSApplication.ModalResponse, Never>) in panel.beginSheetModal(for: w) { c.resume(returning: $0) } }
    } else {
        response = panel.runModal()
    }
    guard response == .OK else { return ["ok": false, "error": ""] }
    var files: [[String: Any]] = [], refused: [String] = []
    for url in panel.urls.prefix(attachMaxCount) {
        let (rec, why) = stageAttachment(url, ref: ref)
        if let rec = rec { files.append(rec) } else { refused.append(why) }
    }
    if panel.urls.count > attachMaxCount { refused.append("Only the first \(attachMaxCount) were taken.") }
    return ["ok": true, "files": files, "refused": refused]
}

// MARK: Decisions (since Thu Dec 17, 2026)

/// The app's own script world. The page's scripts cannot see it, call its handler or change what it does.
let decideWorldName = "autonuity-hq-decide"
let decideWorld = WKContentWorld.world(name: decideWorldName)
let decisionChoices: Set<String> = ["confirm", "not_confirm", "change"]

/// Runs in the app's own world on the HQ page: a button with data-hq-decide counts only on your real click (isTrusted),
/// only if it is visible, uncovered and says what it does. Then the app records it; the answer is handed back to the page.
let decideScript = #"""
(() => {
  if (window.top !== window) return;
  document.documentElement.setAttribute('data-hq-decide', 'app');
  document.documentElement.setAttribute('data-hq-decide-v', '2');   // Fri Dec 18, 2026: this build checks the Decision Centre's labels
  // A decision card or queue item: Confirm, Not confirm, Send change; since Fri Dec 18, 2026 also Approve, Decline, Send revision
  // request. A draft (Thu Dec 17, 2026): Approve, Archive, Request revisions.
  const LABELS = { d: { confirm: ['confirm', 'approve'], not_confirm: ['not confirm', 'decline'], change: ['send change', 'send revision request'] },
                   dr: { confirm: ['approve'], not_confirm: ['archive'], change: ['request revisions'] } };
  const seen = el => {
    let op = 1;
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
      const cs = getComputedStyle(n);
      if (cs.display === 'none' || (n === el && cs.visibility !== 'visible')) return false;
      op *= Number(cs.opacity);
    }
    return op >= 0.5;
  };
  const tell = (b, r) => { b.setAttribute('data-hq-result', JSON.stringify(r || {})); b.dispatchEvent(new Event('hq-decided', { bubbles: true })); };
  document.addEventListener('click', async e => {
    const b = e.target && e.target.closest ? e.target.closest('button[data-hq-decide]') : null;
    if (!b || !e.isTrusted) return;
    const choice = b.getAttribute('data-hq-decide');
    const LABEL = LABELS[b.getAttribute('data-kind') === 'dr' ? 'dr' : 'd'];
    if (!LABEL[choice] || b.disabled || b.hasAttribute('data-hq-busy')) return;
    if (!LABEL[choice].includes((b.textContent || '').replace(/\s+/g, ' ').trim().toLowerCase())) return tell(b, { ok: false, error: 'This button could not be checked, so nothing was recorded.' });
    const r = b.getBoundingClientRect();
    if (!seen(b) || r.width < 16 || r.height < 12) return tell(b, { ok: false, error: 'This button is not fully visible, so nothing was recorded.' });
    if (e.detail > 0) {
      const top = document.elementFromPoint(e.clientX, e.clientY);
      if (!top || !b.contains(top)) return tell(b, { ok: false, error: 'Something covered this button, so nothing was recorded.' });
    }
    const card = b.closest('[data-hq-card]');
    const msg = { kind: b.getAttribute('data-kind') || '', id: b.getAttribute('data-id') || '', v: b.getAttribute('data-v') || '',
      code: b.getAttribute('data-code') || '', choice, words: '' };
    if (!card || card.getAttribute('data-hq-card') !== msg.id) return tell(b, { ok: false, error: 'This button does not belong to its card, so nothing was recorded.' });
    if (choice === 'change') { const ta = card.querySelector('textarea[data-dc-words]'); msg.words = ta ? ta.value : ''; }
    b.setAttribute('data-hq-busy', '1');
    let out;
    try { out = await window.webkit.messageHandlers.hqDecision.postMessage(msg); }
    catch (err) { out = { ok: false, error: String((err && err.message) || err) }; }
    b.removeAttribute('data-hq-busy');
    tell(b, out);
  }, true);
})();
"""#

/// The HQ tool's arguments for one press, or why it cannot be recorded.
struct DecisionPress: Sendable { let args: [String]; let ref: String; let choice: String; let kind: String }
struct DecisionOutcome: Sendable { let ok: Bool; let error: String; let rendered: Bool; let followThrough: String }

func decisionPress(from message: Any) -> (DecisionPress?, String) {
    guard let d = message as? [String: Any] else { return (nil, "The decision could not be read.") }
    let kind = d["kind"] as? String ?? "", id = d["id"] as? String ?? "", choice = d["choice"] as? String ?? ""
    let v = d["v"] as? String ?? "", code = (d["code"] as? String ?? "").uppercased()
    let words = (d["words"] as? String ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
    guard decisionChoices.contains(choice) else { return (nil, "That is not a choice the HQ knows.") }
    guard wholeMatch("[0-9]{1,3}", v), wholeMatch("[A-Z0-9]{3}-[A-Z0-9]{3}", code) else { return (nil, "This card's version could not be read. Reload the page and try again.") }
    guard words.count <= 4000, !words.contains("\0") else { return (nil, "Please keep it under 4,000 characters.") }
    if choice == "change" && words.isEmpty { return (nil, "Say what you would like changed.") }
    switch kind {
    case "d":
        guard wholeMatch("D-[0-9]{4}", id) else { return (nil, "Unknown card.") }
        var args = ["decision-record", id, "--choice", choice, "--v", v, "--code", code]
        if !words.isEmpty { args.append("--words=" + words) }   // the = form keeps words that start with a dash as your words
        return (DecisionPress(args: args, ref: id, choice: choice, kind: kind), "")
    case "aq":
        guard wholeMatch("AQ-[0-9]{4}", id) else { return (nil, "Unknown item.") }
        let said = choice == "confirm" ? "Approve \(id) · \(code) (Confirm, pressed in HQ)"
            : choice == "not_confirm" ? "Not confirmed in HQ: \(id) · \(code)" : "Change requested in HQ for \(id) · \(code): " + words
        let flag = choice == "confirm" ? "--approve" : choice == "not_confirm" ? "--reject" : "--edits"
        return (DecisionPress(args: ["decide", id, flag, "--words=" + said], ref: id, choice: choice, kind: kind), "")
    case "dr":   // a draft (Thu Dec 17, 2026): Approve, Request revisions or Archive, on its exact version
        guard wholeMatch("DR-[0-9]{4}", id) else { return (nil, "Unknown draft.") }
        var args = ["draft-record", id, "--choice", choice, "--v", v, "--code", code]
        if !words.isEmpty { args.append("--words=" + words) }
        return (DecisionPress(args: args, ref: id, choice: choice, kind: kind), "")
    default:
        return (nil, "Unknown card.")
    }
}

/// Whether 02_Workforce/followthrough.json switches the follow-through on. Anything unreadable counts as off.
func followThroughOn() -> Bool {
    guard let data = try? Data(contentsOf: hqFolder.appendingPathComponent("02_Workforce/followthrough.json")),
          let d = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any] else { return false }
    return (d["enabled"] as? Bool) == true
}

/// Starts the follow-through helper after a press was recorded, if the switch is on: no shell, the HQ's own python, a
/// line in 02_Workforce/Followthrough/started.log, its output kept there. The app does not wait for it.
func startFollowThrough(_ ref: String) -> String {
    guard wholeMatch("(D|AQ)-[0-9]{4}", ref) else { return "not started: unknown card" }
    guard followThroughOn() else { return "off" }
    let dir = hqFolder.appendingPathComponent("02_Workforce/Followthrough", isDirectory: true)
    do { try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700]) }
    catch { return "not started: its folder could not be made (\(error.localizedDescription))" }
    let fd = Darwin.open(dir.appendingPathComponent("started.log").path, O_WRONLY | O_APPEND | O_CREAT | O_CLOEXEC, 0o600)
    guard fd >= 0 else { return "not started: its log could not be opened" }
    let log = FileHandle(fileDescriptor: fd, closeOnDealloc: true)
    defer { try? log.close() }
    let stamp = ISO8601DateFormatter.string(from: Date(), timeZone: .current, formatOptions: [.withInternetDateTime])
    try? log.write(contentsOf: Data("\(stamp) started for \(ref) by the HQ app\n".utf8))
    let p = Process()
    p.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
    p.arguments = ["-I", "-B", "-X", "utf8", hqFolder.appendingPathComponent("02_Workforce/tools/followthrough.py").path,
                   "--root", hqFolderPath, "--woken-by", ref]
    p.currentDirectoryURL = hqFolder
    p.environment = ["PATH": "/usr/bin:/bin", "HOME": NSHomeDirectory(), "TMPDIR": NSTemporaryDirectory(), "LANG": "en_US.UTF-8", "LC_ALL": "en_US.UTF-8"]
    p.standardInput = FileHandle.nullDevice
    p.standardOutput = log
    p.standardError = log
    p.terminationHandler = { StartedHelpers.shared.drop($0) }
    StartedHelpers.shared.keep(p)
    do { try p.run() } catch {
        StartedHelpers.shared.drop(p)
        return "not started: \(error.localizedDescription)"
    }
    return "started"
}

func recordDecision(_ p: DecisionPress) -> DecisionOutcome {
    let (status, text) = runHQTool(p.args)
    guard status == 0 else {
        let last = text.split(separator: "\n").last.map(String.init) ?? ""
        let why = text.hasPrefix("REFUSED: ") ? String(text.dropFirst(9).prefix(400))
            : last.isEmpty ? "the HQ tool did not answer" : "the HQ tool stopped: " + String(last.prefix(200))
        let (rendered, _) = runHQTool(["render"])   // a card found out of date says so on the page
        return DecisionOutcome(ok: false, error: why, rendered: rendered == 0, followThrough: "not started: nothing was recorded")
    }
    let (rendered, _) = runHQTool(["render"])
    let follow = p.kind == "dr" ? "not needed" : (p.kind == "d" || p.choice == "change") ? startFollowThrough(p.ref) : "not needed"
    return DecisionOutcome(ok: true, error: "", rendered: rendered == 0, followThrough: follow)
}

/// What a card's Confirm, Not confirm and Change call: only the app's own script, on the HQ page in the HQ window.
@MainActor
final class DecisionBridge: NSObject, WKScriptMessageHandlerWithReply {
    func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) async -> (Any?, String?) {
        guard message.world.name == decideWorldName, message.frameInfo.isMainFrame, let url = message.webView?.url, url.isFileURL,
              realPath(url) == hqPagePath, !(url.query ?? "").contains("test=fictional") else {
            return (["ok": false, "error": "Only the HQ page in the HQ window can record a decision."] as [String: Any], nil)
        }
        let (press, why) = decisionPress(from: message.body)
        guard let press = press else { return (["ok": false, "error": why] as [String: Any], nil) }
        let r = await Task.detached(priority: .userInitiated) { recordDecision(press) }.value
        return (["ok": r.ok, "error": r.error, "rendered": r.rendered, "follow_through": r.followThrough] as [String: Any], nil)
    }
}

func wholeMatch(_ pattern: String, _ s: String) -> Bool { s.range(of: "^" + pattern + "$", options: .regularExpression) != nil }

/// The HQ tool's arguments for one message from you, or why it cannot be filed.
struct InboxPost: Sendable { let args: [String] }
struct InboxOutcome: Sendable { let ok: Bool; let thread: String; let error: String; let rendered: Bool; let autoReply: String }

func inboxPost(from message: Any) -> (InboxPost?, String) {
    guard let d = message as? [String: Any] else { return (nil, "The message could not be read.") }
    let ref = d["ref"] as? String ?? "", kind = d["kind"] as? String ?? "", text = d["body"] as? String ?? ""
    let subject = (d["subject"] as? String ?? "").replacingOccurrences(of: "\n", with: " ").trimmingCharacters(in: .whitespaces)
    guard wholeMatch("M-[0-9]{8}-[0-9]{4}-[0-9a-f]{4}", ref) else { return (nil, "The message reference is not one the HQ page makes.") }
    guard inboxKinds.contains(kind) else { return (nil, "That kind of message cannot be filed from the Inbox.") }
    guard !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return (nil, "The message is empty.") }
    guard text.count <= 20000, subject.count <= 200 else { return (nil, "The message is too long to file (20,000 characters at most).") }
    guard !text.contains("\0"), !subject.contains("\0") else { return (nil, "The message has characters the HQ cannot file.") }
    var args = ["inbox-post", "--from", "founder", "--kind", kind, "--ref", ref]
    if let th = d["thread"] as? String, !th.isEmpty {
        guard wholeMatch("TH-[0-9]{4}", th) else { return (nil, "Unknown conversation.") }
        args += ["--thread", th]
    } else {
        guard let to = d["to"] as? [String: Any], let k = to["kind"] as? String, let ids = to["ids"] as? [String],
              !ids.isEmpty, ids.count <= 40, ids.allSatisfy({ wholeMatch("[a-z0-9_]{1,40}", $0) }) else { return (nil, "Say who the message is for.") }
        switch k {
        case "direct" where ids.count == 1: args += ["--to", ids[0]]
        case "group" where ids.count >= 2: args += ["--to", ids.joined(separator: ",")]
        case "department":
            guard let dept = to["dept"] as? String, wholeMatch("[0-9]{2}", dept) else { return (nil, "Unknown department.") }
            args += ["--to", "dept:" + dept]
        default: return (nil, "Say who the message is for.")
        }
        if !subject.isEmpty { args.append("--subject=" + subject) }
    }
    if let atts = d["attachments"] as? [Any], !atts.isEmpty {   // prepared by Attach under this message's reference
        guard atts.count <= attachMaxCount else { return (nil, "At most \(attachMaxCount) attachments in one message.") }
        let head = "_incoming/\(ref)/"
        for a in atts {
            guard let id = a as? String, id.hasPrefix(head), !id.contains(".."), !id.contains("\0"),
                  wholeMatch("[0-9]{1,2}_[^/]{1,120}", String(id.dropFirst(head.count))) else { return (nil, "An attachment is not one this message prepared.") }
            args.append("--attach=" + id)
        }
    }
    args.append("--body=" + text)   // the = form keeps words that start with a dash as your words
    return (InboxPost(args: args), "")
}

/// Runs the HQ's own tool, workforce.py, with these arguments: no shell, a 30-second limit.
func runHQTool(_ args: [String]) -> (Int32, String) {
    let p = Process()
    p.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
    p.arguments = ["-I", "-B", "-X", "utf8", hqFolder.appendingPathComponent("02_Workforce/tools/workforce.py").path, "--root", hqFolderPath] + args
    p.currentDirectoryURL = hqFolder
    p.environment = ["PATH": "/usr/bin:/bin", "HOME": NSHomeDirectory(), "TMPDIR": NSTemporaryDirectory(), "LANG": "en_US.UTF-8", "LC_ALL": "en_US.UTF-8"]
    let out = Pipe()
    p.standardOutput = out
    p.standardError = out
    p.standardInput = FileHandle.nullDevice
    do { try p.run() } catch { return (-1, "the HQ tool could not start (\(error.localizedDescription))") }
    let stop = DispatchWorkItem { if p.isRunning { p.terminate() } }
    DispatchQueue.global().asyncAfter(deadline: .now() + 30, execute: stop)
    let data = out.fileHandleForReading.readDataToEndOfFile()
    p.waitUntilExit()
    stop.cancel()
    return (p.terminationStatus, String(decoding: data, as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines))
}

/// Helpers the app has started and not yet seen finish, so that each one is reaped when it ends.
final class StartedHelpers: @unchecked Sendable {
    static let shared = StartedHelpers()
    private let lock = NSLock()
    private var running: [Process] = []
    func keep(_ p: Process) { lock.lock(); running.append(p); lock.unlock() }
    func drop(_ p: Process) { lock.lock(); running.removeAll { $0 === p }; lock.unlock() }
}

/// Whether 02_Workforce/inbox_responder.json switches automatic replies on. Anything unreadable counts as off.
func autoRepliesOn() -> Bool {
    guard let data = try? Data(contentsOf: hqFolder.appendingPathComponent("02_Workforce/inbox_responder.json")),
          let d = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any] else { return false }
    return (d["enabled"] as? Bool) == true
}

/// Starts the automatic-reply helper for a conversation your Send has just filed, if the switch is on: no shell, the HQ's own
/// python, a line in 02_Workforce/Inbox_Responder/started.log, and its output kept there. The app does not wait for it, and
/// quitting the app does not stop it. Says what happened, for the page and the self-test.
func startAutoReply(_ thread: String) -> String {
    guard wholeMatch("TH-[0-9]{4}", thread) else { return "not started: unknown conversation" }
    guard autoRepliesOn() else { return "off" }
    let dir = hqFolder.appendingPathComponent("02_Workforce/Inbox_Responder", isDirectory: true)
    do { try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700]) }
    catch { return "not started: its folder could not be made (\(error.localizedDescription))" }
    let fd = Darwin.open(dir.appendingPathComponent("started.log").path, O_WRONLY | O_APPEND | O_CREAT | O_CLOEXEC, 0o600)
    guard fd >= 0 else { return "not started: its log could not be opened" }
    let log = FileHandle(fileDescriptor: fd, closeOnDealloc: true)
    defer { try? log.close() }
    let stamp = ISO8601DateFormatter.string(from: Date(), timeZone: .current, formatOptions: [.withInternetDateTime])
    try? log.write(contentsOf: Data("\(stamp) started for \(thread) by the HQ app\n".utf8))
    let p = Process()
    p.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
    p.arguments = ["-I", "-B", "-X", "utf8", hqFolder.appendingPathComponent("02_Workforce/tools/inbox_responder.py").path,
                   "--root", hqFolderPath, "--woken-by", thread]
    p.currentDirectoryURL = hqFolder
    p.environment = ["PATH": "/usr/bin:/bin", "HOME": NSHomeDirectory(), "TMPDIR": NSTemporaryDirectory(), "LANG": "en_US.UTF-8", "LC_ALL": "en_US.UTF-8"]
    p.standardInput = FileHandle.nullDevice
    p.standardOutput = log
    p.standardError = log
    p.terminationHandler = { StartedHelpers.shared.drop($0) }
    StartedHelpers.shared.keep(p)
    do { try p.run() } catch {
        StartedHelpers.shared.drop(p)
        return "not started: \(error.localizedDescription)"
    }
    return "started"
}

func fileInInbox(_ post: InboxPost) -> InboxOutcome {
    let (status, text) = runHQTool(post.args)
    guard status == 0, let r = text.range(of: "^TH-[0-9]{4}", options: .regularExpression) else {
        let last = text.split(separator: "\n").last.map(String.init) ?? ""
        let why = text.hasPrefix("REFUSED: ") ? String(text.dropFirst(9).prefix(300))
            : last.hasPrefix("missing: ") ? "That conversation is not in the HQ's files."
            : last.isEmpty ? "the HQ tool did not answer" : "the HQ tool stopped: " + String(last.prefix(200))
        return InboxOutcome(ok: false, thread: "", error: why, rendered: false, autoReply: "not started: the message was not filed")
    }
    let thread = String(text[r])
    // The same message sent twice is filed once, and starts the helper once.
    let autoReply = text.contains("already filed, not added again") ? "not started again: that message was filed before" : startAutoReply(thread)
    let (rendered, _) = runHQTool(["render"])
    return InboxOutcome(ok: true, thread: thread, error: "", rendered: rendered == 0, autoReply: autoReply)
}

/// What the HQ page's Send calls. Only the HQ page in the HQ window (not the fictional test page) can use it.
@MainActor
final class InboxBridge: NSObject, WKScriptMessageHandlerWithReply {
    func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) async -> (Any?, String?) {
        guard message.frameInfo.isMainFrame, let url = message.webView?.url, url.isFileURL, realPath(url) == hqPagePath,
              !(url.query ?? "").contains("test=fictional") else {
            return (["ok": false, "error": "Only the HQ page in the HQ window can file messages."] as [String: Any], nil)
        }
        if let d = message.body as? [String: Any], (d["action"] as? String) == "attach" {   // Attach (Thu Dec 17, 2026)
            return (await attachFiles(d, window: message.webView?.window), nil)
        }
        let (post, why) = inboxPost(from: message.body)
        guard let post = post else { return (["ok": false, "error": why] as [String: Any], nil) }
        let r = await Task.detached(priority: .userInitiated) { fileInInbox(post) }.value
        return (["ok": r.ok, "thread": r.thread, "error": r.error, "rendered": r.rendered, "auto_reply": r.autoReply] as [String: Any], nil)
    }
}

// MARK: Drafts (since Thu Dec 17, 2026): read a draft's current version, save your own edit, download a copy

let draftTextTypes: Set<String> = ["md", "txt", "html", "csv"]

/// A draft's current version, from 13_Human_Approval_Centre/Drafts/drafts.json: the file inside the Drafts folder, its title,
/// version and code, or why there is none.
func currentDraft(_ id: String) -> (url: URL?, title: String, v: String, code: String, why: String) {
    guard wholeMatch("DR-[0-9]{4}", id) else { return (nil, "", "", "", "Unknown draft.") }
    let store = hqFolder.appendingPathComponent("13_Human_Approval_Centre/Drafts", isDirectory: true)
    guard let data = try? Data(contentsOf: store.appendingPathComponent("drafts.json")),
          let reg = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any],
          let items = reg["items"] as? [[String: Any]],
          let d = items.first(where: { ($0["id"] as? String) == id }),
          let versions = d["versions"] as? [[String: Any]], let cur = versions.last,
          let rel = cur["file"] as? String else { return (nil, "", "", "", "That draft is not in the HQ's files.") }
    let url = hqFolder.appendingPathComponent(rel)
    guard realPath(url).hasPrefix(realPath(store) + "/"), FileManager.default.fileExists(atPath: url.path) else {
        return (nil, "", "", "", "That draft's file is missing.")
    }
    return (url, d["title"] as? String ?? id, (cur["v"] as? Int).map(String.init) ?? "", cur["code"] as? String ?? "", "")
}

struct DraftSave: Sendable { let ok: Bool; let error: String; let said: String; let rendered: Bool }

/// Your Save: the HQ tool files your edit as the draft's next version, by you. Only this app can (the pre-action check
/// refuses draft-edit from every Claude session).
func saveDraftEdit(id: String, v: String, code: String, text: String) -> DraftSave {
    guard wholeMatch("DR-[0-9]{4}", id), wholeMatch("[0-9]{1,3}", v), wholeMatch("[A-Z0-9]{3}-[A-Z0-9]{3}", code) else {
        return DraftSave(ok: false, error: "This draft's version could not be read. Reload the page and try again.", said: "", rendered: false)
    }
    guard text.utf8.count <= 2 * 1024 * 1024, !text.contains("\0") else {
        return DraftSave(ok: false, error: "Please keep a draft under 2 MB.", said: "", rendered: false)
    }
    let tmp = URL(fileURLWithPath: NSTemporaryDirectory()).appendingPathComponent("hq-draft-edit-\(UUID().uuidString).txt")
    guard FileManager.default.createFile(atPath: tmp.path, contents: Data(text.utf8), attributes: [.posixPermissions: 0o600]) else {
        return DraftSave(ok: false, error: "Your edit could not be kept for saving.", said: "", rendered: false)
    }
    defer { try? FileManager.default.removeItem(at: tmp) }
    let (status, out) = runHQTool(["draft-edit", id, "--v", v, "--code", code, "--text-file", tmp.path])
    guard status == 0 else {
        let last = out.split(separator: "\n").last.map(String.init) ?? ""
        let why = out.hasPrefix("REFUSED: ") ? String(out.dropFirst(9).prefix(400)) : last.isEmpty ? "the HQ tool did not answer" : "the HQ tool stopped: " + String(last.prefix(200))
        return DraftSave(ok: false, error: why, said: "", rendered: false)
    }
    let (rendered, _) = runHQTool(["render"])
    return DraftSave(ok: true, error: "", said: out, rendered: rendered == 0)
}

/// Download: a copy of the draft's current version, wherever you choose. Nothing is sent.
@MainActor func downloadDraft(_ id: String, window: NSWindow?) async -> [String: Any] {
    let cur = currentDraft(id)
    guard let src = cur.url else { return ["ok": false, "error": cur.why] }
    let panel = NSSavePanel()
    panel.title = "Download a copy"
    panel.message = "A copy of this draft, version \(cur.v), saved where you choose. Nothing is sent."
    panel.nameFieldStringValue = keepableName(cur.title) + (src.pathExtension.isEmpty ? "" : "." + src.pathExtension)
    panel.canCreateDirectories = true
    let response: NSApplication.ModalResponse
    if let w = window {
        response = await withCheckedContinuation { (c: CheckedContinuation<NSApplication.ModalResponse, Never>) in panel.beginSheetModal(for: w) { c.resume(returning: $0) } }
    } else {
        response = panel.runModal()
    }
    guard response == .OK, let dst = panel.url else { return ["ok": false, "error": ""] }
    do {
        if FileManager.default.fileExists(atPath: dst.path) { try FileManager.default.removeItem(at: dst) }   // the panel asked you first
        try FileManager.default.copyItem(at: src, to: dst)
        try? FileManager.default.setAttributes([.posixPermissions: 0o644], ofItemAtPath: dst.path)
    } catch {
        return ["ok": false, "error": "It could not be saved: \(error.localizedDescription)"]
    }
    return ["ok": true, "saved": dst.lastPathComponent]
}

/// What the Drafts section calls: read, save (your edit) and download. Only the HQ page in the HQ window can use it.
@MainActor
final class DraftBridge: NSObject, WKScriptMessageHandlerWithReply {
    func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) async -> (Any?, String?) {
        guard message.frameInfo.isMainFrame, let url = message.webView?.url, url.isFileURL, realPath(url) == hqPagePath,
              !(url.query ?? "").contains("test=fictional") else {
            return (["ok": false, "error": "Only the HQ page in the HQ window can open, save or download a draft."] as [String: Any], nil)
        }
        guard let d = message.body as? [String: Any], let action = d["action"] as? String else {
            return (["ok": false, "error": "That request could not be read."] as [String: Any], nil)
        }
        let id = d["id"] as? String ?? ""
        switch action {
        case "read":
            let cur = currentDraft(id)
            guard let file = cur.url else { return (["ok": false, "error": cur.why] as [String: Any], nil) }
            guard draftTextTypes.contains(file.pathExtension.lowercased()) else {
                return (["ok": true, "text": NSNull(), "v": cur.v, "code": cur.code] as [String: Any], nil)
            }
            guard let data = try? Data(contentsOf: file), data.count <= 4 * 1024 * 1024 else {
                return (["ok": false, "error": "This draft is too large to show here. Download it instead."] as [String: Any], nil)
            }
            return (["ok": true, "text": String(decoding: data, as: UTF8.self), "v": cur.v, "code": cur.code] as [String: Any], nil)
        case "save":
            let v = d["v"] as? String ?? "", code = (d["code"] as? String ?? "").uppercased(), text = d["text"] as? String ?? ""
            let r = await Task.detached(priority: .userInitiated) { saveDraftEdit(id: id, v: v, code: code, text: text) }.value
            return (["ok": r.ok, "error": r.error, "said": r.said, "rendered": r.rendered] as [String: Any], nil)
        case "download":
            return (await downloadDraft(id, window: message.webView?.window), nil)
        default:
            return (["ok": false, "error": "That is not a request the HQ knows."] as [String: Any], nil)
        }
    }
}

// MARK: Boardroom (since Thu Dec 17, 2026): your Call, words, Assign, Start, End, Cancel and the times you are free for meetings.
// Live Boardroom Discussions (Fri Dec 18, 2026): Join, Observe only, Open discussion, Pause, Resume, Summarize, a motion and the
// next topic. A motion records where the team stands; it decides nothing. Presentation Mode: Download (.pptx or PDF) and Full screen.

let boardroomActions: Set<String> = ["call", "say", "assign", "start", "end", "cancel", "availability",
                                     "discuss", "next_topic", "motion", "summarize", "observe", "join", "pause", "resume"]
/// The presses after which members have something to say, so the meeting runner starts (if 02_Workforce/boardroom.json allows).
let boardroomRunActions: Set<String> = ["call", "say", "start", "end", "discuss", "next_topic", "motion", "summarize", "resume"]

/// Whether 02_Workforce/boardroom.json switches meeting runs on. Anything unreadable counts as off.
func boardroomOn() -> Bool {
    guard let data = try? Data(contentsOf: hqFolder.appendingPathComponent("02_Workforce/boardroom.json")),
          let d = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any] else { return false }
    return (d["enabled"] as? Bool) == true
}

/// Starts the meeting runner (02_Workforce/tools/boardroom.py) for a meeting your press has just filed, if the switch is on:
/// no shell, the HQ's own python, a line in 02_Workforce/Boardroom/started.log, its output kept there. The app does not wait
/// for it, and quitting the app does not stop a meeting (the runner starts a session of its own).
func startBoardroom(_ meeting: String) -> String {
    guard wholeMatch("MT-[0-9]{4}", meeting) else { return "not started: unknown meeting" }
    guard boardroomOn() else { return "off" }
    let dir = hqFolder.appendingPathComponent("02_Workforce/Boardroom", isDirectory: true)
    do { try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700]) }
    catch { return "not started: its folder could not be made (\(error.localizedDescription))" }
    let fd = Darwin.open(dir.appendingPathComponent("started.log").path, O_WRONLY | O_APPEND | O_CREAT | O_CLOEXEC, 0o600)
    guard fd >= 0 else { return "not started: its log could not be opened" }
    let log = FileHandle(fileDescriptor: fd, closeOnDealloc: true)
    defer { try? log.close() }
    let stamp = ISO8601DateFormatter.string(from: Date(), timeZone: .current, formatOptions: [.withInternetDateTime])
    try? log.write(contentsOf: Data("\(stamp) started for \(meeting) by the HQ app\n".utf8))
    let p = Process()
    p.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
    p.arguments = ["-I", "-B", "-X", "utf8", hqFolder.appendingPathComponent("02_Workforce/tools/boardroom.py").path,
                   "--root", hqFolderPath, "--meeting", meeting, "--woken-by", meeting]
    p.currentDirectoryURL = hqFolder
    p.environment = ["PATH": "/usr/bin:/bin", "HOME": NSHomeDirectory(), "TMPDIR": NSTemporaryDirectory(), "LANG": "en_US.UTF-8", "LC_ALL": "en_US.UTF-8"]
    p.standardInput = FileHandle.nullDevice
    p.standardOutput = log
    p.standardError = log
    p.terminationHandler = { StartedHelpers.shared.drop($0) }
    StartedHelpers.shared.keep(p)
    do { try p.run() } catch {
        StartedHelpers.shared.drop(p)
        return "not started: \(error.localizedDescription)"
    }
    return "started"
}

/// A time from the page's date-and-time field (this Mac's own clock, like 2026-12-18T10:00), with its zone written out.
func localTimeISO(_ s: String) -> String? {
    guard wholeMatch("[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}", s) else { return nil }
    let f = DateFormatter()
    f.locale = Locale(identifier: "en_US_POSIX")
    f.timeZone = .current
    f.dateFormat = "yyyy-MM-dd'T'HH:mm"
    guard let date = f.date(from: s) else { return nil }
    return ISO8601DateFormatter.string(from: date, timeZone: .current, formatOptions: [.withInternetDateTime])
}

struct BoardroomPress: Sendable { let args: [String]; let runs: Bool }
struct BoardroomOutcome: Sendable { let ok: Bool; let meeting: String; let error: String; let rendered: Bool; let started: String }

/// The HQ tool's arguments for one press in the Boardroom, or why it cannot be filed. Your words go with the = form, so words
/// that start with a dash stay your words.
func boardroomPress(from message: Any) -> (BoardroomPress?, String) {
    guard let d = message as? [String: Any], let action = d["action"] as? String, boardroomActions.contains(action) else {
        return (nil, "That request could not be read.")
    }
    func text(_ k: String) -> String { (d[k] as? String ?? "").trimmingCharacters(in: .whitespacesAndNewlines) }
    func oneLine(_ s: String) -> String { s.replacingOccurrences(of: "\r", with: " ").replacingOccurrences(of: "\n", with: " ") }
    let member: (String) -> Bool = { wholeMatch("[a-z][a-z0-9_]{0,39}", $0) }
    if action == "availability" {
        guard let wins = d["windows"] as? [Any], wins.count <= 21 else { return (nil, "At most 21 times.") }
        var out: [[String: String]] = []
        for w in wins {
            guard let w = w as? [String: Any], let day = w["day"] as? String, let from = w["from"] as? String, let to = w["to"] as? String,
                  wholeMatch("(mon|tue|wed|thu|fri|sat|sun)", day), wholeMatch("([01][0-9]|2[0-3]):[0-5][0-9]", from),
                  wholeMatch("([01][0-9]|2[0-3]):[0-5][0-9]", to) else { return (nil, "Each time needs a day, a start and an end.") }
            out.append(["day": day, "from": from, "to": to])
        }
        guard let data = try? JSONSerialization.data(withJSONObject: out), let json = String(data: data, encoding: .utf8) else {
            return (nil, "The times could not be read.")
        }
        return (BoardroomPress(args: ["availability-set", "--windows-json=" + json], runs: false), "")
    }
    let ref = d["ref"] as? String ?? ""
    guard wholeMatch("M-[0-9]{8}-[0-9]{4}-[0-9a-f]{4}", ref) else { return (nil, "The reference is not one the HQ page makes.") }
    var args = ["meeting-founder", "--action", action, "--ref", ref]
    if action != "call" {
        let mt = d["meeting"] as? String ?? ""
        guard wholeMatch("MT-[0-9]{4}", mt) else { return (nil, "Unknown meeting.") }
        args += ["--meeting", mt]
    }
    switch action {
    case "call":
        let kind = d["kind"] as? String ?? "", subject = oneLine(text("subject")), purpose = text("purpose")
        guard kind == "internal" || kind == "executive" else { return (nil, "Choose who meets.") }
        guard !subject.isEmpty, subject.count <= 160 else { return (nil, "Give the meeting a subject of at most 160 characters.") }
        guard purpose.count <= 3000 else { return (nil, "Please keep what you want from it under 3,000 characters.") }
        args += ["--kind", kind, "--subject=" + subject]
        if !purpose.isEmpty { args.append("--purpose=" + purpose) }
        if let w = d["with"] as? String, w == "all" {
            args.append("--with=all")
        } else if let ids = d["with"] as? [String], !ids.isEmpty, ids.count <= 30, ids.allSatisfy(member) {
            args.append("--with=" + ids.joined(separator: ","))
        } else {
            return (nil, "Choose who takes part.")
        }
        if let items = d["agenda"] as? [String] {
            guard items.count <= 8, items.allSatisfy({ $0.count <= 200 }) else { return (nil, "At most 8 agenda points of 200 characters each.") }
            for x in items {
                let t = oneLine(x.trimmingCharacters(in: .whitespacesAndNewlines))
                if !t.isEmpty { args.append("--agenda-item=" + t) }
            }
        }
        if let at = d["at"] as? String, !at.isEmpty {
            guard kind == "executive" else { return (nil, "Only a meeting with you is scheduled. A team meeting runs when it is called.") }
            guard let iso = localTimeISO(at) else { return (nil, "The time could not be read.") }
            args.append("--at=" + iso)
        }
    case "say":
        let body = text("body"), says = d["says"] as? String ?? "question"
        guard !body.isEmpty, body.count <= 6000 else { return (nil, "Say something, in at most 6,000 characters.") }
        guard ["question", "challenge", "comment", "simpler"].contains(says) else { return (nil, "Ask, challenge or comment.") }
        args += ["--says", says]
        if let to = d["to"] as? [String], !to.isEmpty {
            if to == ["all"] {
                args.append("--to=all")   // everyone in the meeting may answer
            } else {
                guard to.count <= 3, to.allSatisfy(member), !to.contains("all") else { return (nil, "Ask everyone, or at most three members at once.") }
                args.append("--to=" + to.joined(separator: ","))
            }
        }
        args.append("--body=" + body)
    case "discuss", "next_topic":
        let body = oneLine(text("body"))
        guard body.count <= 300, action == "next_topic" || !body.isEmpty else { return (nil, "Name the topic, in at most 300 characters.") }
        if !body.isEmpty { args.append("--body=" + body) }   // the next topic left empty is the next agenda item
    case "motion":
        let body = oneLine(text("body"))
        guard !body.isEmpty, body.count <= 600 else { return (nil, "Put the motion in at most 600 characters.") }
        args.append("--body=" + body)
    case "assign":
        let body = oneLine(text("body")), owner = d["owner"] as? String ?? "", due = d["due"] as? String ?? ""
        guard !body.isEmpty, body.count <= 600 else { return (nil, "Say what the work is, in at most 600 characters.") }
        guard member(owner) else { return (nil, "Choose who does it.") }
        args += ["--owner", owner]
        if !due.isEmpty {
            guard wholeMatch("[0-9]{4}-[0-9]{2}-[0-9]{2}", due) else { return (nil, "The date could not be read.") }
            args += ["--due", due]
        }
        args.append("--body=" + body)
    default:
        break   // start, end, cancel, summarize, observe, join, pause and resume need only the meeting
    }
    if ["say", "discuss", "next_topic", "motion"].contains(action) {   // the slide or message your words are about
        let about = oneLine(text("about"))
        guard about.count <= 300 else { return (nil, "That is too long to file.") }
        if !about.isEmpty { args.append("--about=" + about) }
    }
    guard !args.contains(where: { $0.contains("\0") }) else { return (nil, "That has characters the HQ cannot file.") }
    return (BoardroomPress(args: args, runs: boardroomRunActions.contains(action)), "")
}

func fileBoardroomPress(_ p: BoardroomPress) -> BoardroomOutcome {
    let (status, text) = runHQTool(p.args)
    guard status == 0 else {
        let last = text.split(separator: "\n").last.map(String.init) ?? ""
        let why = text.hasPrefix("REFUSED: ") ? String(text.dropFirst(9).prefix(400))
            : last.isEmpty ? "the HQ tool did not answer" : "the HQ tool stopped: " + String(last.prefix(200))
        return BoardroomOutcome(ok: false, meeting: "", error: why, rendered: false, started: "not started: nothing was filed")
    }
    let mt = text.range(of: "^MT-[0-9]{4}", options: .regularExpression).map { String(text[$0]) } ?? ""
    let (rendered, _) = runHQTool(["render"])
    // The same press sent twice is filed once, and starts the team once.
    let started = !p.runs || mt.isEmpty ? "not needed"
        : text.contains("already filed, not added again") ? "not started again: that was filed before" : startBoardroom(mt)
    return BoardroomOutcome(ok: true, meeting: mt, error: "", rendered: rendered == 0, started: started)
}

/// A meeting's subject, for a file name. Empty if the meeting cannot be read.
func meetingSubject(_ mt: String) -> String {
    guard wholeMatch("MT-[0-9]{4}", mt),
          let data = try? Data(contentsOf: hqFolder.appendingPathComponent("13_Human_Approval_Centre/Boardroom/\(mt).json")),
          let d = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any] else { return "" }
    return (d["subject"] as? String ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
}

/// The presentation's slides as one PDF, drawn by the HQ page itself (HQPresentation.pdfBegin, pdfShow and pdfEnd): one page a
/// slide, the same words and charts as on screen. Nil if the page has no presentation for the meeting.
@MainActor func slidesPDF(_ mt: String, web: WKWebView) async -> Data? {
    func js(_ body: String, _ args: [String: Any] = [:]) async -> Any? {
        try? await web.callAsyncJavaScript(body, arguments: args, in: nil, contentWorld: .page)
    }
    let begun = await js("return window.HQPresentation && window.HQPresentation.pdfBegin ? window.HQPresentation.pdfBegin(mt) : { count: 0 };", ["mt": mt]) as? [String: Any]
    let count = (begun?["count"] as? NSNumber)?.intValue ?? 0
    var doc: PDFDocument? = count > 0 ? PDFDocument() : nil
    let zoom = web.pageZoom
    for i in 0..<min(count, 300) {
        guard let r = await js("""
              const r = window.HQPresentation.pdfShow(i);
              await Promise.all([...document.querySelectorAll('[data-pm-pdf] img')].map(x => x.complete ? 0 : new Promise(f => { x.onload = x.onerror = f; })));
              await new Promise(f => requestAnimationFrame(() => requestAnimationFrame(f)));
              return r;
              """, ["i": i]) as? [String: Any],
              let x = (r["x"] as? NSNumber)?.doubleValue, let y = (r["y"] as? NSNumber)?.doubleValue,
              let w = (r["w"] as? NSNumber)?.doubleValue, let h = (r["h"] as? NSNumber)?.doubleValue, w > 0, h > 0 else { doc = nil; break }
        let cfg = WKPDFConfiguration()
        cfg.rect = CGRect(x: x * zoom, y: y * zoom, width: w * zoom, height: h * zoom)
        let data: Data? = await withCheckedContinuation { (c: CheckedContinuation<Data?, Never>) in
            web.createPDF(configuration: cfg) { c.resume(returning: try? $0.get()) }
        }
        guard let data = data, let page = PDFDocument(data: data)?.page(at: 0) else { doc = nil; break }
        doc?.insert(page, at: doc?.pageCount ?? 0)
    }
    _ = await js("return window.HQPresentation && window.HQPresentation.pdfEnd ? window.HQPresentation.pdfEnd() : true;")
    guard let d = doc, d.pageCount == count else { return nil }
    d.documentAttributes = [PDFDocumentAttribute.titleAttribute: "\(mt) · \(meetingSubject(mt))", PDFDocumentAttribute.creatorAttribute: "AUTONUITY HQ"]
    return d.dataRepresentation()
}

/// Download: the meeting's presentation as PowerPoint (written by workforce.py meeting-deck) or PDF (drawn by the page), saved where
/// you choose. Nothing is sent. In a self-test it is saved in the test folder, with no panel.
@MainActor func exportPresentation(_ d: [String: Any], web: WKWebView?) async -> [String: Any] {
    let mt = d["meeting"] as? String ?? "", format = d["format"] as? String ?? ""
    guard wholeMatch("MT-[0-9]{4}", mt), format == "pptx" || format == "pdf" else { return ["ok": false, "error": "That download could not be read."] }
    guard let web = web else { return ["ok": false, "error": "The HQ window is not open."] }
    let subject = meetingSubject(mt)
    let name = keepableName(subject.isEmpty ? mt : "\(mt) \(subject)") + "." + format
    let tmp = URL(fileURLWithPath: NSTemporaryDirectory()).appendingPathComponent("hq-presentation-\(UUID().uuidString).\(format)")
    defer { try? FileManager.default.removeItem(at: tmp) }
    if format == "pptx" {
        let path = tmp.path
        let (status, out) = await Task.detached(priority: .userInitiated) { runHQTool(["meeting-deck", "--meeting", mt, "--format", "pptx", "--out", path]) }.value
        guard status == 0, FileManager.default.fileExists(atPath: path) else {
            let last = out.split(separator: "\n").last.map(String.init) ?? ""
            return ["ok": false, "error": out.hasPrefix("REFUSED: ") ? String(out.dropFirst(9).prefix(400)) : last.isEmpty ? "the HQ tool did not answer" : String(last.prefix(200))]
        }
    } else {
        guard let pdf = await slidesPDF(mt, web: web) else { return ["ok": false, "error": "The slides could not be drawn as a PDF."] }
        guard FileManager.default.createFile(atPath: tmp.path, contents: pdf, attributes: [.posixPermissions: 0o600]) else {
            return ["ok": false, "error": "The PDF could not be kept for saving."]
        }
    }
    let dst: URL
    if let dir = selfTestFolder {
        dst = dir.appendingPathComponent(name)
    } else {
        let panel = NSSavePanel()
        panel.title = "Download the presentation"
        panel.message = "A copy of \(mt)'s presentation, saved where you choose. Nothing is sent."
        panel.nameFieldStringValue = name
        panel.canCreateDirectories = true
        if let t = UTType(filenameExtension: format) { panel.allowedContentTypes = [t] }
        let response: NSApplication.ModalResponse
        if let w = web.window {
            response = await withCheckedContinuation { (c: CheckedContinuation<NSApplication.ModalResponse, Never>) in panel.beginSheetModal(for: w) { c.resume(returning: $0) } }
        } else {
            response = panel.runModal()
        }
        guard response == .OK, let u = panel.url else { return ["ok": false, "cancelled": true] }
        dst = u
    }
    do {
        if FileManager.default.fileExists(atPath: dst.path) { try FileManager.default.removeItem(at: dst) }   // the panel asked you first
        try FileManager.default.copyItem(at: tmp, to: dst)
        try? FileManager.default.setAttributes([.posixPermissions: 0o644], ofItemAtPath: dst.path)
    } catch {
        return ["ok": false, "error": "It could not be saved: \(error.localizedDescription)"]
    }
    return ["ok": true, "name": dst.lastPathComponent]
}

/// Full screen for the presentation when the page cannot take it itself: the HQ window fills the screen (Control-Command-F).
/// A self-test never changes the screen.
@MainActor func presentationFullScreen(_ w: NSWindow?) -> [String: Any] {
    guard let w = w else { return ["ok": false, "error": "The HQ window is not open."] }
    if selfTestFolder != nil { return ["ok": true, "test": "not changed in a self-test"] }
    w.toggleFullScreen(nil)
    return ["ok": true]
}

/// What the Boardroom's Call, Send, Assign, Start, End, Cancel and Save call, the Discussion's controls, and the presentation's
/// Download and Full screen. Only the HQ page in the HQ window (not the fictional test page) can use it. Nothing here approves
/// anything: decisions stay cards in Approvals.
@MainActor
final class BoardroomBridge: NSObject, WKScriptMessageHandlerWithReply {
    func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) async -> (Any?, String?) {
        guard message.frameInfo.isMainFrame, let url = message.webView?.url, url.isFileURL, realPath(url) == hqPagePath,
              !(url.query ?? "").contains("test=fictional") else {
            return (["ok": false, "error": "Only the HQ page in the HQ window can file in the Boardroom."] as [String: Any], nil)
        }
        if let d = message.body as? [String: Any], let action = d["action"] as? String {
            if action == "export" { return (await exportPresentation(d, web: message.webView), nil) }
            if action == "fullscreen" { return (presentationFullScreen(message.webView?.window), nil) }
        }
        let (press, why) = boardroomPress(from: message.body)
        guard let press = press else { return (["ok": false, "error": why] as [String: Any], nil) }
        let r = await Task.detached(priority: .userInitiated) { fileBoardroomPress(press) }.value
        return (["ok": r.ok, "meeting": r.meeting, "error": r.error, "rendered": r.rendered, "started": r.started] as [String: Any], nil)
    }
}

// MARK: Decision Centre, voices and Call Mode (since Fri Dec 18, 2026; the founder's master upgrade, sections 03, 10 and 11)

/// The HQ tool's arguments for one press, whether its answer is JSON to hand back, and whether the page is rebuilt after it.
struct ToolPress: Sendable { let args: [String]; let json: Bool; let render: Bool }
struct ToolOutcome: Sendable { let ok: Bool; let error: String; let said: String; let json: String; let rendered: Bool }

/// A real calendar day written YYYY-MM-DD.
func isoDay(_ s: String) -> Bool {
    guard wholeMatch("20[0-9]{2}-[01][0-9]-[0-3][0-9]", s) else { return false }
    let f = DateFormatter()
    f.calendar = Calendar(identifier: .gregorian)
    f.locale = Locale(identifier: "en_US_POSIX")
    f.dateFormat = "yyyy-MM-dd"
    return f.date(from: s) != nil
}

func plainWords(_ s: String, max: Int) -> Bool { s.count <= max && !s.contains("\0") }

/// Defer, Discuss in Boardroom and the voices you chose, or why they cannot be filed. Neither decides a card.
func actionPress(from message: Any) -> (ToolPress?, String) {
    guard let d = message as? [String: Any], let action = d["action"] as? String else { return (nil, "That request could not be read.") }
    switch action {
    case "decision-defer":
        let id = d["id"] as? String ?? "", until = d["until"] as? String ?? ""
        guard wholeMatch("D-[0-9]{4}", id) else { return (nil, "Unknown card.") }
        guard isoDay(until) else { return (nil, "Choose the day it should come back.") }
        return (ToolPress(args: ["decision-defer", id, "--until", until], json: false, render: true), "")
    case "decision-discuss":
        let id = d["id"] as? String ?? ""
        guard wholeMatch("D-[0-9]{4}", id) else { return (nil, "Unknown card.") }
        return (ToolPress(args: ["decision-discuss", id], json: false, render: true), "")
    case "voices-save":
        guard let members = d["members"] as? [String: Any], !members.isEmpty, members.count <= 40 else { return (nil, "There are no voices to save.") }
        var out: [String: Any] = [:]
        for (rid, value) in members {
            guard wholeMatch("[a-z][a-z0-9_]{0,39}", rid), let m = value as? [String: Any], let mode = m["mode"] as? String,
                  mode == "voice" || mode == "text" else { return (nil, "A member's setting could not be read.") }
            var one: [String: Any] = ["mode": mode, "voice": NSNull(), "lang": NSNull()]
            if mode == "voice" {
                guard let voice = m["voice"] as? String, !voice.isEmpty, plainWords(voice, max: 80),
                      voice.rangeOfCharacter(from: .controlCharacters) == nil else { return (nil, "A voice name could not be read.") }
                one["voice"] = voice
            }
            if let lang = m["lang"] as? String, !lang.isEmpty {
                guard wholeMatch("[A-Za-z]{2,3}([_-][A-Za-z0-9]{2,8}){0,2}", lang) else { return (nil, "A voice's language could not be read.") }
                one["lang"] = lang
            }
            let rate = (m["rate"] as? NSNumber)?.doubleValue ?? 1, volume = (m["volume"] as? NSNumber)?.doubleValue ?? 1
            guard rate >= 0.5, rate <= 1.6, volume >= 0, volume <= 1 else { return (nil, "The speed is 0.5 to 1.6 and the volume 0 to 1.") }
            one["rate"] = rate
            one["volume"] = volume
            out[rid] = one
        }
        guard let data = try? JSONSerialization.data(withJSONObject: out, options: [.sortedKeys]), let json = String(data: data, encoding: .utf8) else {
            return (nil, "The voices could not be read.")
        }
        return (ToolPress(args: ["voices-save", "--members-json=" + json], json: false, render: true), "")
    default:
        return (nil, "That is not something the HQ app records here.")
    }
}

/// Call Mode: a prospect's published business contacts, or your call outcome, or why it cannot be filed.
func callPress(from message: Any) -> (ToolPress?, String) {
    guard let d = message as? [String: Any], let action = d["action"] as? String else { return (nil, "That request could not be read.") }
    let id = d["id"] as? String ?? ""
    guard wholeMatch("CP-[0-9]{4}", id) else { return (nil, "Unknown prospect.") }
    func text(_ k: String) -> String { (d[k] as? String ?? "").trimmingCharacters(in: .whitespacesAndNewlines) }
    switch action {
    case "contacts":
        return (ToolPress(args: ["call-contacts", id], json: true, render: false), "")
    case "record":
        let outcome = text("outcome"), notes = text("notes"), objection = text("objection"), next = text("next_date")
        guard wholeMatch("[a-z_]{2,40}", outcome) else { return (nil, "Choose the call's outcome first.") }
        guard plainWords(notes, max: 2000), plainWords(objection, max: 500) else { return (nil, "Please keep the notes shorter.") }
        var args = ["call-record", id, "--outcome", outcome, "--notes=" + notes]   // the = form keeps notes that start with a dash as notes
        if !objection.isEmpty { args.append("--objection=" + objection) }
        if !next.isEmpty {
            guard isoDay(next) else { return (nil, "The follow-up date could not be read.") }
            args += ["--next-date", next]
        }
        return (ToolPress(args: args, json: true, render: true), "")
    default:
        return (nil, "That is not something Call Mode records.")
    }
}

func fileToolPress(_ p: ToolPress) -> ToolOutcome {
    let (status, text) = runHQTool(p.args)
    let lines = text.split(separator: "\n").map(String.init)
    let refused = lines.first(where: { $0.hasPrefix("REFUSED: ") })
    guard status == 0, refused == nil else {
        let last = lines.last ?? ""
        let why = refused.map { String($0.dropFirst(9).prefix(400)) }
            ?? (last.isEmpty ? "the HQ tool did not answer" : "the HQ tool stopped: " + String(last.prefix(200)))
        return ToolOutcome(ok: false, error: why, said: "", json: "", rendered: false)
    }
    let json = p.json ? (lines.last(where: { $0.hasPrefix("{") }) ?? "") : ""
    if p.json && json.isEmpty { return ToolOutcome(ok: false, error: "the HQ tool's answer could not be read", said: "", json: "", rendered: false) }
    let rendered = p.render ? runHQTool(["render"]).0 == 0 : false
    return ToolOutcome(ok: true, error: "", said: p.json ? "" : String((lines.last ?? "").prefix(300)), json: json, rendered: rendered)
}

func toolReply(_ r: ToolOutcome) -> [String: Any] {
    var out: [String: Any] = ["ok": r.ok, "error": r.error, "said": r.said, "rendered": r.rendered]
    if !r.json.isEmpty, let data = r.json.data(using: .utf8), let obj = try? JSONSerialization.jsonObject(with: data) { out["result"] = obj }
    return out
}

/// Whether a message comes from the HQ page itself in the HQ window (never a document window or the fictional test page).
func fromHQPage(_ message: WKScriptMessage) -> Bool {
    guard message.frameInfo.isMainFrame, let url = message.webView?.url, url.isFileURL, realPath(url) == hqPagePath else { return false }
    return !(url.query ?? "").contains("test=fictional")
}

/// Defer, Discuss in Boardroom and Save in Voice Settings. Decisions stay your own Approve, Decline or Request revision.
@MainActor
final class ActionsBridge: NSObject, WKScriptMessageHandlerWithReply {
    func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) async -> (Any?, String?) {
        guard fromHQPage(message) else { return (["ok": false, "error": "Only the HQ page in the HQ window can record this."] as [String: Any], nil) }
        let (press, why) = actionPress(from: message.body)
        guard let press = press else { return (["ok": false, "error": why] as [String: Any], nil) }
        let r = await Task.detached(priority: .userInitiated) { fileToolPress(press) }.value
        return (toolReply(r), nil)
    }
}

/// Call Mode: the contacts a prospect publishes (shown in the app only, never written to page data) and your call outcome.
@MainActor
final class CallsBridge: NSObject, WKScriptMessageHandlerWithReply {
    func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) async -> (Any?, String?) {
        guard fromHQPage(message) else { return (["ok": false, "error": "Only the HQ page in the HQ window can use Call Mode."] as [String: Any], nil) }
        let (press, why) = callPress(from: message.body)
        guard let press = press else { return (["ok": false, "error": why] as [String: Any], nil) }
        let r = await Task.detached(priority: .userInitiated) { fileToolPress(press) }.value
        return (toolReply(r), nil)
    }
}

// MARK: Costs (since Fri Dec 18, 2026; the founder's master upgrade, section 06, and their "Yes, add it" to a simple way to
// record business costs in HQ)

/// A receipt is one PDF or picture of up to 10 MB. It is copied, privately, to the founder-only folder that no team member
/// can read (10_IP_Vault/Founder_Private/Receipts), waits there under a reference until Record files it as <id>.<extension>,
/// and never gets a text copy: the HQ keeps as little of what it says as it can.
let receiptTypes: Set<String> = ["pdf", "png", "jpg", "jpeg", "heic"]
let receiptMaxBytes = 10 * 1024 * 1024

func receiptsFolder() -> URL { hqFolder.appendingPathComponent("10_IP_Vault/Founder_Private/Receipts", isDirectory: true) }

/// Copies the receipt you chose to its waiting place, or says why not.
func stageReceipt(_ src: URL) -> ([String: Any]?, String) {
    let shown = src.lastPathComponent
    let ext = src.pathExtension.lowercased()
    guard receiptTypes.contains(ext) else { return (nil, "\(shown): a receipt is a PDF or a picture (PNG, JPEG or HEIC).") }
    guard let v = try? src.resourceValues(forKeys: [.isRegularFileKey, .isSymbolicLinkKey, .fileSizeKey, .isPackageKey]),
          v.isRegularFile == true, v.isSymbolicLink != true, v.isPackage != true, let size = v.fileSize else {
        return (nil, "\(shown): not an ordinary file.")
    }
    guard size <= receiptMaxBytes else { return (nil, "\(shown) is over 10 MB.") }
    let ref = "RC-" + String(UUID().uuidString.replacingOccurrences(of: "-", with: "").lowercased().prefix(12))
    let fm = FileManager.default, dir = receiptsFolder().appendingPathComponent("_incoming/\(ref)", isDirectory: true)
    var missing: [URL] = [], up = dir
    while !fm.fileExists(atPath: up.path) && missing.count < 8 { missing.insert(up, at: 0); up = up.deletingLastPathComponent() }
    let base = realPath(up)
    guard base == hqFolderPath || base.hasPrefix(hqFolderPath + "/") else { return (nil, "The receipts folder is not inside the HQ.") }
    do { for d in missing { try fm.createDirectory(at: d, withIntermediateDirectories: false, attributes: [.posixPermissions: 0o700]) } }
    catch { return (nil, "The receipts folder could not be made (\(error.localizedDescription)).") }
    let dest = dir.appendingPathComponent("receipt.\(ext)")
    do {
        try fm.copyItem(at: src, to: dest)
        try fm.setAttributes([.posixPermissions: 0o600], ofItemAtPath: dest.path)
    } catch { return (nil, "\(shown) could not be copied (\(error.localizedDescription)).") }
    return (["receipt": ref, "name": keepableName(shown), "size": size] as [String: Any], "")
}

/// Attach receipt: a file picker over the HQ window for one PDF or picture. Closing the picker does nothing.
@MainActor func pickReceipt(window: NSWindow?) async -> [String: Any] {
    let panel = NSOpenPanel()
    panel.title = "Attach a receipt"
    panel.message = "Choose one PDF or picture of the receipt, up to 10 MB. It stays private: only you can open it."
    panel.prompt = "Attach"
    panel.canChooseFiles = true
    panel.canChooseDirectories = false
    panel.allowsMultipleSelection = false
    panel.resolvesAliases = true
    panel.allowedContentTypes = receiptTypes.compactMap { UTType(filenameExtension: $0) }
    let response: NSApplication.ModalResponse
    if let w = window {
        response = await withCheckedContinuation { (c: CheckedContinuation<NSApplication.ModalResponse, Never>) in panel.beginSheetModal(for: w) { c.resume(returning: $0) } }
    } else {
        response = panel.runModal()
    }
    guard response == .OK, let url = panel.urls.first else { return ["ok": false, "error": ""] }
    let (rec, why) = stageReceipt(url)
    guard var out = rec else { return ["ok": false, "error": why] }
    out["ok"] = true
    return out
}

/// Record a cost and Correct, or why they cannot be filed. Neither starts anything but the HQ tool.
func costPress(from message: Any) -> (ToolPress?, String) {
    guard let d = message as? [String: Any], let action = d["action"] as? String else { return (nil, "That request could not be read.") }
    func text(_ k: String) -> String { (d[k] as? String ?? "").trimmingCharacters(in: .whitespacesAndNewlines) }
    switch action {
    case "record":
        let day = text("date"), what = text("what"), amount = text("amount"), category = text("category")
        let follows = text("follows"), receipt = text("receipt")
        guard isoDay(day) else { return (nil, "Choose the day you paid it.") }
        guard !what.isEmpty, plainWords(what, max: 120), what.rangeOfCharacter(from: .controlCharacters) == nil else {
            return (nil, "Say in a few words what it was for (up to 120 characters).")
        }
        guard wholeMatch("C?\\$?[0-9][0-9,]{0,9}(\\.[0-9]{1,2})?", amount) else { return (nil, "Write the amount in Canadian dollars, such as 12.50.") }
        guard wholeMatch("[a-z_]{2,30}", category) else { return (nil, "Choose a category.") }
        guard follows.isEmpty || wholeMatch("EXP-[0-9]{4,6}", follows) else { return (nil, "Unknown cost.") }
        guard receipt.isEmpty || wholeMatch("RC-[0-9a-f]{12}", receipt) else { return (nil, "Attach the receipt again.") }
        var args = ["expense-record", "--date", day, "--what=" + what, "--amount=" + amount, "--category", category]   // the = form keeps words as words
        if (d["monthly"] as? Bool) == true { args.append("--monthly") }
        if !follows.isEmpty { args += ["--follows", follows] }
        if !receipt.isEmpty { args += ["--receipt", receipt] }
        return (ToolPress(args: args, json: true, render: false), "")
    case "reverse":
        let id = text("id"), why = text("why")
        guard wholeMatch("EXP-[0-9]{4,6}", id) else { return (nil, "Unknown cost.") }
        guard plainWords(why, max: 200), why.rangeOfCharacter(from: .controlCharacters) == nil else { return (nil, "Please keep the reason shorter.") }
        return (ToolPress(args: ["expense-reverse", id, "--why=" + why], json: true, render: false), "")
    default:
        return (nil, "That is not something Costs records.")
    }
}

/// Costs in Finance: Attach receipt, Record a cost and Correct. Only the HQ page in the HQ window can use it, never the
/// fictional test page. The HQ tool rebuilds Finance's figures itself.
@MainActor
final class CostsBridge: NSObject, WKScriptMessageHandlerWithReply {
    func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) async -> (Any?, String?) {
        guard fromHQPage(message) else { return (["ok": false, "error": "Only the HQ page in the HQ window can record a cost."] as [String: Any], nil) }
        if let d = message.body as? [String: Any], (d["action"] as? String) == "receipt" {
            return (await pickReceipt(window: message.webView?.window), nil)
        }
        let (press, why) = costPress(from: message.body)
        guard let press = press else { return (["ok": false, "error": why] as [String: Any], nil) }
        let r = await Task.detached(priority: .userInitiated) { fileToolPress(press) }.value
        return (toolReply(r), nil)
    }
}

// MARK: A document window: division pages, documents, PDFs and pictures from the HQ folder

@MainActor
final class DocumentWindow: NSObject, NSWindowDelegate, WKNavigationDelegate, WKUIDelegate {
    let window: NSWindow
    let web: WKWebView
    unowned let app: HQApp
    var titleWatch: NSKeyValueObservation?

    init(_ url: URL, app: HQApp) {
        self.app = app
        web = app.makeWebView(document: true)
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1040, height: 820),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        super.init()
        window.title = url.lastPathComponent
        window.tabbingMode = .disallowed   // a window of its own, never a tab
        window.isRestorable = false
        window.isReleasedWhenClosed = false
        window.backgroundColor = brandNavy
        window.minSize = NSSize(width: 420, height: 360)
        window.contentView = web
        window.delegate = self
        web.navigationDelegate = self
        web.uiDelegate = self
        titleWatch = web.observe(\.title, options: [.new]) { [weak self] _, _ in
            Task { @MainActor in self?.retitle() }
        }
        app.place(window)
        app.quietForTest(window)   // self-test only
        web.loadFileURL(url, allowingReadAccessTo: hqFolder)
        window.makeKeyAndOrderFront(nil)
    }

    func retitle() {
        let t = web.title ?? ""
        window.title = t.isEmpty ? (web.url?.lastPathComponent ?? "AUTONUITY HQ") : t
    }

    func windowWillClose(_ notification: Notification) { app.closed(self) }

    func webView(_ webView: WKWebView, decidePolicyFor navigationAction: WKNavigationAction) async -> WKNavigationActionPolicy {
        guard let url = navigationAction.request.url else { return .cancel }
        if let frame = navigationAction.targetFrame, !frame.isMainFrame { return frameAllowed(url) ? .allow : .cancel }
        let newWindow = navigationAction.targetFrame == nil
        if navigationAction.navigationType == .linkActivated {
            switch route(url, clicked: true) {
            case .home: app.showHome(url); return .cancel
            case .document:
                if newWindow { app.openDocument(url); return .cancel }
                return .allow
            case .outside: NSWorkspace.shared.open(url); return .cancel
            case .stay: return .cancel
            }
        }
        if newWindow { return .cancel }   // a page cannot open windows by itself
        return insideHQ(url) || url.scheme == "about" ? .allow : .cancel
    }

    func webView(_ webView: WKWebView, decidePolicyFor navigationResponse: WKNavigationResponse) async -> WKNavigationResponsePolicy {
        if navigationResponse.canShowMIMEType || !navigationResponse.isForMainFrame { return .allow }
        if let url = navigationResponse.response.url { NSWorkspace.shared.open(url) }   // e.g. a file type the HQ cannot show
        if webView.backForwardList.currentItem == nil { Task { @MainActor in self.window.close() } }
        return .cancel
    }

    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration, for navigationAction: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? { nil }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) { retitle() }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) { webView.reload() }

    func webView(_ webView: WKWebView, runJavaScriptAlertPanelWithMessage message: String, initiatedByFrame frame: WKFrameInfo) async {
        await pageAlert(message, in: window)
    }

    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String, initiatedByFrame frame: WKFrameInfo) async -> Bool {
        await pageConfirm(message, in: window)
    }
}

// MARK: The HQ window

@MainActor
final class HQApp: NSObject, NSApplicationDelegate, NSWindowDelegate, WKNavigationDelegate, WKUIDelegate {
    var window: NSWindow!
    var web: WKWebView!
    var docs: [DocumentWindow] = []
    var nextCorner = NSPoint.zero
    var titleWatch: NSKeyValueObservation?
    let testDir: URL?
    var testActivity: NSObjectProtocol?   // self-test only: macOS must not pause a test whose windows you cannot see
    let clipboardTest: Bool
    var testStarted = false
    var testFinished = false
    var savedClipboard: [NSPasteboardItem]? = nil

    init(testDir: URL?, clipboardTest: Bool) {
        self.testDir = testDir
        self.clipboardTest = clipboardTest
    }

    func makeWebView(document: Bool) -> WKWebView {
        let config = WKWebViewConfiguration()
        // Your marks, drafts and settings stay between launches; a self-test of a review copy keeps nothing.
        config.websiteDataStore = hqOverride == nil ? WKWebsiteDataStore.default() : WKWebsiteDataStore.nonPersistent()
        if !document {   // only the HQ window's page can file a message in the Inbox, or record a decision
            config.userContentController.addScriptMessageHandler(InboxBridge(), contentWorld: .page, name: "hqInbox")
            config.userContentController.addScriptMessageHandler(DraftBridge(), contentWorld: .page, name: "hqDrafts")   // Drafts (Thu Dec 17, 2026)
            config.userContentController.addScriptMessageHandler(BoardroomBridge(), contentWorld: .page, name: "hqBoardroom")   // Boardroom (Thu Dec 17, 2026)
            config.userContentController.addScriptMessageHandler(ActionsBridge(), contentWorld: .page, name: "hqActions")   // Defer, Discuss, voices (Fri Dec 18, 2026)
            config.userContentController.addScriptMessageHandler(CallsBridge(), contentWorld: .page, name: "hqCalls")   // Call Mode (Fri Dec 18, 2026)
            config.userContentController.addScriptMessageHandler(CostsBridge(), contentWorld: .page, name: "hqCosts")   // Costs (Fri Dec 18, 2026)
            config.preferences.isElementFullscreenEnabled = true   // Presentation Mode's Full screen (Fri Dec 18, 2026)
            config.userContentController.addScriptMessageHandler(DecisionBridge(), contentWorld: decideWorld, name: "hqDecision")
            config.userContentController.addUserScript(WKUserScript(source: decideScript, injectionTime: .atDocumentStart, forMainFrameOnly: true, in: decideWorld))
        }
        if document {
            config.userContentController.addUserScript(WKUserScript(source: textDocumentStyle, injectionTime: .atDocumentEnd, forMainFrameOnly: true))
        }
        if testDir != nil {
            config.userContentController.addUserScript(WKUserScript(source: errorProbe, injectionTime: .atDocumentStart, forMainFrameOnly: true))
        }
        let view = WKWebView(frame: NSRect(x: 0, y: 0, width: 1440, height: 900), configuration: config)
        view.allowsMagnification = true
        view.allowsBackForwardNavigationGestures = true
        let zoom = UserDefaults.standard.double(forKey: "pageZoom")
        if zoom >= 0.5 && zoom <= 3 { view.pageZoom = CGFloat(zoom) }
        return view
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        buildMenu()
        guard FileManager.default.fileExists(atPath: hqPage.path) else {
            if let dir = testDir { finishTest(dir, ["page_found": false]); return }
            let alert = NSAlert()
            alert.alertStyle = .warning
            alert.messageText = "AUTONUITY HQ"
            alert.informativeText = "The HQ home page was not found at " + hqPage.path + ". Set HQ_ROOT to the folder that holds HQ_Home.html, or clone the repository to autonuity-hq in your home folder."
            alert.runModal()
            NSApp.terminate(nil)
            return
        }
        web = makeWebView(document: false)
        web.navigationDelegate = self
        web.uiDelegate = self
        web.isHidden = true   // the navy window shows until the page has drawn: no white flash

        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1440, height: 900),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        window.title = "AUTONUITY HQ"
        window.tabbingMode = .disallowed   // always a window of its own, never a tab
        window.isRestorable = false
        window.isReleasedWhenClosed = false
        window.backgroundColor = brandNavy
        window.minSize = NSSize(width: 420, height: 560)
        window.contentView = web
        window.delegate = self
        window.center()
        window.setFrameAutosaveName("AUTONUITY HQ")   // it reopens where you left it
        window.representedURL = hqPage
        window.standardWindowButton(.documentIconButton)?.image = NSApp.applicationIconImage   // the HQ symbol beside the title
        titleWatch = web.observe(\.title, options: [.new]) { [weak self] _, _ in
            Task { @MainActor in self?.retitle() }
        }
        web.loadFileURL(hqPage, allowingReadAccessTo: hqFolder)
        if let dir = testDir, !clipboardTest {
            testActivity = ProcessInfo.processInfo.beginActivity(options: [.userInitiated, .latencyCritical], reason: "AUTONUITY HQ self-test")
            quietForTest(window)
            window.orderFrontRegardless()
            startTimeout(dir)
        } else {
            window.makeKeyAndOrderFront(nil)
            activate()
            if let dir = testDir { startTimeout(dir) }
        }
    }

    func activate() {
        if #available(macOS 14.0, *) { NSApp.activate() } else { NSApp.activate(ignoringOtherApps: true) }
    }

    func startTimeout(_ dir: URL) {
        Task { @MainActor in
            let limit: UInt64 = hqOverride == nil ? 45 : 210   // a review copy runs every step, Drafts and the Boardroom included (Dec 17)
            try? await Task.sleep(nanoseconds: limit * 1_000_000_000)
            self.finishTest(dir, ["error": "timed out after \(limit) s"])
        }
    }

    func retitle() {
        let t = web?.title ?? ""
        window?.title = t.isEmpty ? "AUTONUITY HQ" : t
    }

    func windowWillClose(_ notification: Notification) {
        if (notification.object as? NSWindow) === window { NSApp.terminate(nil) }   // closing the HQ window quits the HQ
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }

    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        if let w = window, !w.isVisible || w.isMiniaturized { w.makeKeyAndOrderFront(nil) }
        return true
    }

    func applicationSupportsSecureRestorableState(_ app: NSApplication) -> Bool { true }

    // MARK: Windows

    /// Self-test only, never with --clipboard (Thu Dec 17, 2026): its windows are almost fully transparent and let your clicks
    /// pass through, so a test never covers your screen and a click of yours cannot close it halfway. The test's own clicks go
    /// straight to the page (nativeClick), so they still count as real. Your HQ window is never affected.
    func quietForTest(_ w: NSWindow) {
        guard testDir != nil, !clipboardTest else { return }
        w.alphaValue = 0.02
        w.ignoresMouseEvents = true
    }

    func place(_ w: NSWindow) {
        if nextCorner == .zero, let main = window { nextCorner = NSPoint(x: main.frame.minX + 48, y: main.frame.maxY - 48) }
        nextCorner = w.cascadeTopLeft(from: nextCorner)
    }

    func openDocument(_ url: URL) {
        if let open = docs.first(where: { $0.web.url.map(realPath) == realPath(url) }) {
            open.window.makeKeyAndOrderFront(nil)
            return
        }
        docs.append(DocumentWindow(url, app: self))
    }

    func closed(_ doc: DocumentWindow) { docs.removeAll { $0 === doc } }

    func showHome(_ url: URL?) {
        window.makeKeyAndOrderFront(nil)
        guard let url = url else { return }
        if let current = web.url, realPath(current) == realPath(url), current.query == url.query, (url.fragment ?? "").isEmpty { return }
        web.loadFileURL(url, allowingReadAccessTo: hqFolder)
    }

    // MARK: Links in the HQ window

    func webView(_ webView: WKWebView, decidePolicyFor navigationAction: WKNavigationAction) async -> WKNavigationActionPolicy {
        guard let url = navigationAction.request.url else { return .cancel }
        if let frame = navigationAction.targetFrame, !frame.isMainFrame { return frameAllowed(url) ? .allow : .cancel }
        switch route(url, clicked: navigationAction.navigationType == .linkActivated) {
        case .home:
            if navigationAction.targetFrame == nil { showHome(url); return .cancel }
            return .allow
        case .document: openDocument(url); return .cancel
        case .outside: NSWorkspace.shared.open(url); return .cancel
        case .stay: return .cancel
        }
    }

    func webView(_ webView: WKWebView, decidePolicyFor navigationResponse: WKNavigationResponse) async -> WKNavigationResponsePolicy {
        navigationResponse.canShowMIMEType || !navigationResponse.isForMainFrame ? .allow : .cancel
    }

    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration, for navigationAction: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? { nil }   // never a tab

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        webView.isHidden = false
        retitle()
        if let dir = testDir, !testStarted {
            testStarted = true
            Task { @MainActor in await self.runTest(dir) }
        }
    }

    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) { webView.isHidden = false }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        webView.isHidden = false
        if let dir = testDir, !testStarted { finishTest(dir, ["error": error.localizedDescription]) }
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) { webView.reload() }

    func webView(_ webView: WKWebView, runJavaScriptAlertPanelWithMessage message: String, initiatedByFrame frame: WKFrameInfo) async {
        await pageAlert(message, in: window)
    }

    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String, initiatedByFrame frame: WKFrameInfo) async -> Bool {
        await pageConfirm(message, in: window)
    }

    // MARK: Menus: copy and paste work in the Inbox; pages can be reloaded, zoomed and stepped back

    func buildMenu() {
        let bar = NSMenu()
        func item(_ title: String, _ action: Selector?, _ key: String = "", _ mods: NSEvent.ModifierFlags = .command, target: AnyObject? = nil) -> NSMenuItem {
            let i = NSMenuItem(title: title, action: action, keyEquivalent: key)
            i.keyEquivalentModifierMask = mods
            i.target = target
            return i
        }
        func menu(_ title: String, _ items: [NSMenuItem]) -> NSMenu {
            let m = NSMenu(title: title)
            items.forEach { m.addItem($0) }
            let holder = NSMenuItem()
            holder.submenu = m
            bar.addItem(holder)
            return m
        }
        _ = menu("AUTONUITY HQ", [
            item("About AUTONUITY HQ", #selector(NSApplication.orderFrontStandardAboutPanel(_:))),
            NSMenuItem.separator(),
            item("Hide AUTONUITY HQ", #selector(NSApplication.hide(_:)), "h"),
            item("Hide Others", #selector(NSApplication.hideOtherApplications(_:)), "h", [.command, .option]),
            item("Show All", #selector(NSApplication.unhideAllApplications(_:))),
            NSMenuItem.separator(),
            item("Quit AUTONUITY HQ", #selector(NSApplication.terminate(_:)), "q")])
        _ = menu("Edit", [
            item("Undo", Selector(("undo:")), "z"),
            item("Redo", Selector(("redo:")), "z", [.command, .shift]),
            NSMenuItem.separator(),
            item("Cut", #selector(NSText.cut(_:)), "x"),
            item("Copy", #selector(NSText.copy(_:)), "c"),
            item("Paste", #selector(NSText.paste(_:)), "v"),
            item("Select All", #selector(NSText.selectAll(_:)), "a")])
        _ = menu("View", [
            item("Reload", #selector(WKWebView.reload(_:)), "r"),
            NSMenuItem.separator(),
            item("Actual Size", #selector(actualSize(_:)), "0", target: self),
            item("Zoom In", #selector(zoomIn(_:)), "=", target: self),
            item("Zoom Out", #selector(zoomOut(_:)), "-", target: self),
            NSMenuItem.separator(),
            item("Enter Full Screen", #selector(NSWindow.toggleFullScreen(_:)), "f", [.command, .control])])
        _ = menu("Go", [
            item("Back", #selector(WKWebView.goBack(_:)), "["),
            item("Forward", #selector(WKWebView.goForward(_:)), "]"),
            NSMenuItem.separator(),
            item("HQ Home", #selector(goHome(_:)), "h", [.command, .shift], target: self)])
        let windows = menu("Window", [
            item("Minimize", #selector(NSWindow.performMiniaturize(_:)), "m"),
            item("Zoom", #selector(NSWindow.performZoom(_:))),
            item("Close", #selector(NSWindow.performClose(_:)), "w")])
        NSApp.mainMenu = bar
        NSApp.windowsMenu = windows
    }

    @objc func goHome(_ sender: Any?) { showHome(URL(string: hqPage.absoluteString + "#today")) }
    @objc func actualSize(_ sender: Any?) { setZoom(1) }
    @objc func zoomIn(_ sender: Any?) { setZoom(Double(frontWeb()?.pageZoom ?? 1) + 0.1) }
    @objc func zoomOut(_ sender: Any?) { setZoom(Double(frontWeb()?.pageZoom ?? 1) - 0.1) }

    func frontWeb() -> WKWebView? { (NSApp.keyWindow?.contentView as? WKWebView) ?? web }

    func setZoom(_ z: Double) {
        let v = min(3, max(0.5, (z * 10).rounded() / 10))
        frontWeb()?.pageZoom = CGFloat(v)
        UserDefaults.standard.set(v, forKey: "pageZoom")
    }

    // MARK: Self-test (only with --selftest): reads the page, writes report.json and a picture, then quits

    func runTest(_ dir: URL) async {
        try? await Task.sleep(nanoseconds: 1_500_000_000)
        var report: [String: Any] = ["page_found": true]
        report["page"] = await jsonEval(web, """
        (() => {
          const q = s => document.querySelector(s), k = 'autonuity-hq-app-selftest';
          const before = localStorage.getItem(k);
          if (before) localStorage.removeItem(k); else localStorage.setItem(k, new Date().toISOString());
          const feed = window.HQ_WORKFORCE || {}, th = (feed.threads || []).find(t => t.id === 'TH-0013');
          return JSON.stringify({
            title: document.title, data_loaded: !!window.HQ_DATA, team_feed_loaded: !!window.HQ_WORKFORCE,
            conversations: (feed.threads || []).length, th_0013_messages: th ? (th.messages || []).length : null,
            nav: [...document.querySelectorAll('.nav a')].map(a => a.textContent.trim().replace(/\\s+/g, ' ')),
            inbox_unread: (q('[data-inbox-unread]') || {}).textContent || null,
            icons: [...document.querySelectorAll('link[rel~="icon"], link[rel="apple-touch-icon"]')].map(l => l.getAttribute('href')),
            secure_context: window.isSecureContext, clipboard_api: !!(navigator.clipboard && navigator.clipboard.writeText),
            storage_kept_from_last_launch: before, errors: window.__hqErrors || []
          });
        })()
        """)
        _ = try? await web.evaluateJavaScript("location.hash = '#inbox'; 'ok'")
        try? await Task.sleep(nanoseconds: 2_500_000_000)
        report["inbox"] = await jsonEval(web, "JSON.stringify({ title: document.title, shown: !!document.querySelector('#view-inbox:not([hidden])'), rows: document.querySelectorAll('#view-inbox .ib-row').length, errors: window.__hqErrors || [] })")
        let samples: [(String, URL, Bool)] = [
            ("the HQ, Inbox area", URL(string: hqPage.absoluteString + "#inbox")!, false),
            ("the HQ, fictional test, clicked", URL(string: hqPage.absoluteString + "?test=fictional")!, true),
            ("a team document, clicked", hqFolder.appendingPathComponent("02_Workforce/01_Org_Chart.md"), true),
            ("a team document, not clicked", hqFolder.appendingPathComponent("02_Workforce/01_Org_Chart.md"), false),
            ("a division page, clicked", hqFolder.appendingPathComponent("11_Finance_and_Operations/Finance_Division.html"), true),
            ("a Word file in the HQ, clicked", hqFolder.appendingPathComponent("x/Example.docx"), true),
            ("a file outside the HQ, clicked", URL(fileURLWithPath: NSHomeDirectory()).appendingPathComponent("Desktop/Example.pdf"), true),
            ("a web link, clicked", URL(string: "https://www.w3.org/")!, true),
            ("a web link, not clicked", URL(string: "https://www.w3.org/")!, false)]
        report["links"] = samples.map { "\($0.0): \(route($0.1, clicked: $0.2).rawValue)" }
        var documents: [[String: Any]] = []
        for rel in ["02_Workforce/01_Org_Chart.md", "11_Finance_and_Operations/Finance_Division.html"] {
            let url = hqFolder.appendingPathComponent(rel)
            guard FileManager.default.fileExists(atPath: url.path) else { documents.append(["file": rel, "missing": true]); continue }
            openDocument(url)
            try? await Task.sleep(nanoseconds: 2_500_000_000)
            guard let doc = docs.last else { documents.append(["file": rel, "opened": false]); continue }
            let page = await jsonEval(doc.web, "JSON.stringify({ type: document.contentType, background: getComputedStyle(document.documentElement).backgroundColor, text_chars: ((document.body && document.body.innerText) || '').length, errors: window.__hqErrors || [] })")
            documents.append(["file": rel, "opened": doc.web.url != nil, "windows_open": docs.count, "never_a_tab": doc.window.tabbingMode == .disallowed, "page": page])
            doc.window.close()
            try? await Task.sleep(nanoseconds: 300_000_000)
        }
        report["documents"] = documents
        report["documents_left_open"] = docs.count
        if hqOverride != nil {   // --hq naming your real HQ is a read-only check: nothing is filed there
            let real = hqFolderPath == yourHQ.resolvingSymlinksInPath().path
            report["inbox_send"] = real ? "not run: --hq names your real HQ, so the self-test files nothing" as Any : await inboxSendTest() as Any
            report["decisions"] = real ? "not run: --hq names your real HQ" as Any : await decisionTest() as Any
            report["attachments"] = real ? "not run: --hq names your real HQ" as Any : await attachTest() as Any
            report["drafts"] = await draftTest(real: real)   // Drafts (Thu Dec 17, 2026): on your real HQ, only reading
            report["boardroom"] = await boardroomTest(real: real)   // Boardroom (Thu Dec 17, 2026): on your real HQ, the view and refusals only
            report["actions"] = await actionsTest(real: real)   // Decision Centre, voices and Call Mode (Fri Dec 18, 2026): on your real HQ, refusals only
            report["costs"] = await costsTest(real: real)       // Costs (Fri Dec 18, 2026): on your real HQ, refusals only
        }
        if clipboardTest { report["clipboard"] = await copyTest() }
        report["window"] = ["never_a_tab": window.tabbingMode == .disallowed, "title_icon": window.standardWindowButton(.documentIconButton)?.image != nil,
                            "icon_in_app": Bundle.main.path(forResource: "AppIcon", ofType: "icns") != nil] as [String: Any]
        await snapshot(dir)
        finishTest(dir, report)
    }

    /// Self-test of a review copy only (--hq): the Inbox's Send through the page's own buttons, refusals, the same message
    /// twice, and the places that must not offer it (the fictional test page, a document window).
    func inboxSendTest() async -> [String: Any] {
        var r: [String: Any] = [:]
        func run(_ body: String) async -> Any {
            do { return try await web.callAsyncJavaScript(body, arguments: [:], in: nil, contentWorld: .page) ?? NSNull() }
            catch { return "error: \(error.localizedDescription)" }
        }
        r["refused"] = await run("""
          const h = window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.hqInbox;
          if (!h) return 'no bridge on the HQ page';
          const base = { ref: 'M-20261214-1800-ab12', kind: 'message', thread: null, to: { kind: 'direct', ids: ['cos'] }, subject: 'Fictional', body: 'Fictional self-test.' };
          const tries = { bad_ref: { ref: 'X-1' }, approval_kind: { kind: 'approve' }, empty: { body: '   ' }, too_long: { body: 'x'.repeat(20001) },
            bad_thread: { thread: 'TH-12' }, group_of_one: { to: { kind: 'group', ids: ['cos'] } }, bad_id: { to: { kind: 'direct', ids: ['../x'] } },
            unknown_person: { to: { kind: 'direct', ids: ['nosuchrole'] } }, unknown_conversation: { thread: 'TH-9999' } };
          const out = {};
          for (const [k, v] of Object.entries(tries)) { try { out[k] = await h.postMessage(Object.assign({}, base, v)); } catch (e) { out[k] = 'threw ' + e; } }
          return out;
        """)
        r["new_conversation"] = await run("""
          const $ = s => document.querySelector(s), sleep = ms => new Promise(f => setTimeout(f, ms));
          const feed = () => (window.HQ_WORKFORCE && window.HQ_WORKFORCE.threads) || [];
          if (location.hash !== '#inbox') { location.hash = '#inbox'; await sleep(800); }
          const before = feed().length;
          $('[data-ib-new]').click(); await sleep(500);
          const sel = $('[data-ib-pane] [data-ib-to]');
          if (!sel) return 'no recipient list';
          const opt = [...sel.options].find(o => o.value);
          sel.value = opt.value; sel.dispatchEvent(new Event('change', { bubbles: true }));
          const ta = $('[data-ib-pane] [data-ib-text]');
          ta.value = 'Fictional self-test message on a review copy. Please ignore.'; ta.dispatchEvent(new Event('input', { bubbles: true }));
          $('[data-ib-pane] [data-ib-send]').click();
          const mine = () => feed().filter(t => t.messages.some(m => m.from === 'founder' && /Fictional self-test message/.test(m.body)));
          for (let i = 0; i < 40 && !mine().length; i++) await sleep(250);
          await sleep(800);
          const th = mine(), kept = JSON.parse(localStorage.getItem('autonuity-hq-inbox-v1') || '{}');
          const mineOut = (kept.outbox || []).filter(o => /Fictional self-test message/.test(o.body));
          return { to: opt.value, conversations_before: before, conversations_after: feed().length, filed_in: th.map(t => t.id),
                   ref: th.length ? th[0].messages[th[0].messages.length - 1].ref : null, state: th.length ? th[0].state : null,
                   page_marked_it_filed_as: mineOut.map(o => o.filed || null), page_marked_it_failed: mineOut.map(o => o.failed || null),
                   pane_says_delivered: (($('[data-ib-pane]') || {}).innerText || '').includes('Delivered.'),
                   not_delivered_shown: document.body.innerText.includes('Not delivered yet'), sending_shown: document.body.innerText.includes('Sending…') };
        """)
        // A review copy files its conversations as fictional, so its normal page does not list them: the reply goes to the
        // app's handler directly, into the conversation the page's Send just filed.
        let filedIn = ((r["new_conversation"] as? [String: Any])?["filed_in"] as? [Any])?.first as? String ?? ""
        if wholeMatch("TH-[0-9]{4}", filedIn) {
            r["reply"] = await run("""
              const h = window.webkit.messageHandlers.hqInbox;
              return await h.postMessage({ ref: 'M-20261214-1801-cd34', kind: 'message', thread: '\(filedIn)', to: null, subject: '', body: 'Fictional self-test reply on a review copy. Please ignore.' });
            """)
        } else {
            r["reply"] = "no conversation was filed, so no reply was tried"
        }
        r["same_message_twice"] = await run("""
          const h = window.webkit.messageHandlers.hqInbox;
          const msg = { ref: 'M-20261214-1802-ef56', kind: 'question', thread: null, to: { kind: 'direct', ids: ['cos'] }, subject: 'Fictional, sent twice', body: 'Fictional self-test: the same message sent twice.' };
          return { first: await h.postMessage(msg), second: await h.postMessage(msg) };
        """)
        // A likely failure: the HQ cannot be written. The page must keep your words, say "Not delivered yet" and copy them.
        // Only the review copy's Inbox folder is made read-only for this, and it is put back at once. Copying is stubbed, so
        // the clipboard is never touched.
        let inboxDir = hqFolder.appendingPathComponent("13_Human_Approval_Centre/Inbox").path
        let fm = FileManager.default
        if let mode = (try? fm.attributesOfItem(atPath: inboxDir))?[.posixPermissions] as? NSNumber,
           (try? fm.setAttributes([.posixPermissions: NSNumber(value: 0o555)], ofItemAtPath: inboxDir)) != nil {
            r["filing_fails"] = await run("""
              const $ = s => document.querySelector(s), sleep = ms => new Promise(f => setTimeout(f, ms));
              const copy = HQUI.copy; let copied = null;
              HQUI.copy = async t => { copied = String(t); return true; };
              try {
                $('[data-ib-new]').click(); await sleep(500);
                const ta = $('[data-ib-pane] [data-ib-text]');
                ta.value = 'Fictional self-test: filing fails.'; ta.dispatchEvent(new Event('input', { bubbles: true }));
                $('[data-ib-pane] [data-ib-send]').click();
                for (let i = 0; i < 40 && copied === null; i++) await sleep(250);
                await sleep(400);
                const kept = JSON.parse(localStorage.getItem('autonuity-hq-inbox-v1') || '{}');
                const mine = (kept.outbox || []).filter(o => /filing fails/.test(o.body));
                const pane = ($('[data-ib-pane]') || {}).innerText || '';
                return { kept_on_page: mine.length, failed_reason: mine.map(o => o.failed || null), marked_filed: mine.map(o => o.filed || null),
                         copied_for_claude: !!copied && copied.includes('Fictional self-test: filing fails.') && copied.includes(mine.length ? mine[0].ref : '?'),
                         pane_says_not_delivered: pane.includes('Not delivered yet'), pane_offers_copy_again: pane.includes('Copy again') };
              } finally { HQUI.copy = copy; }
            """)
            try? fm.setAttributes([.posixPermissions: mode], ofItemAtPath: inboxDir)
            r["inbox_folder_put_back"] = ((try? fm.attributesOfItem(atPath: inboxDir))?[.posixPermissions] as? NSNumber) == mode
            // Then Send now on that waiting message, with the folder writable again: filed, not lost and not doubled.
            r["send_now_after_failure"] = await run("""
              const $ = s => document.querySelector(s), sleep = ms => new Promise(f => setTimeout(f, ms));
              const b = $('[data-ib-pane] [data-ib-resend]');
              if (!b) return 'no Send now button';
              b.click();
              const mine = () => (JSON.parse(localStorage.getItem('autonuity-hq-inbox-v1') || '{}').outbox || []).filter(o => /filing fails/.test(o.body));
              const filed = () => ((window.HQ_WORKFORCE && window.HQ_WORKFORCE.threads) || []).filter(t => t.messages.some(m => /filing fails/.test(m.body)));
              for (let i = 0; i < 40 && !(mine()[0] || {}).filed; i++) await sleep(250);
              for (let i = 0; i < 20 && !filed().length; i++) await sleep(250);
              return { page_marked_it_filed_as: mine().map(o => o.filed || null), in_feed: filed().map(t => t.id),
                       pane_says_delivered: (($('[data-ib-pane]') || {}).innerText || '').includes('Delivered.') };
            """)
        }
        web.loadFileURL(URL(string: hqPage.absoluteString + "?test=fictional#inbox")!, allowingReadAccessTo: hqFolder)
        try? await Task.sleep(nanoseconds: 2_500_000_000)
        r["fictional_test_page"] = await run("""
          const h = window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.hqInbox;
          if (!h) return 'no bridge';
          try { return await h.postMessage({ ref: 'M-20261214-1803-0a0b', kind: 'message', thread: null, to: { kind: 'direct', ids: ['cos'] }, subject: 'x', body: 'Fictional: must be refused here.' }); }
          catch (e) { return 'threw ' + e; }
        """)
        web.loadFileURL(hqPage, allowingReadAccessTo: hqFolder)
        try? await Task.sleep(nanoseconds: 1_500_000_000)
        let doc = hqFolder.appendingPathComponent("02_Workforce/01_Org_Chart.md")
        if FileManager.default.fileExists(atPath: doc.path) {
            openDocument(doc)
            try? await Task.sleep(nanoseconds: 2_000_000_000)
            if let d = docs.last {
                r["document_window_offers_it"] = await jsonEval(d.web, "JSON.stringify(!!(window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.hqInbox))")
                d.window.close()
                try? await Task.sleep(nanoseconds: 300_000_000)
            }
        }
        // Automatic replies: the starts the app logged in this copy (the copy's own switch decides; the log is only read).
        let started = hqFolder.appendingPathComponent("02_Workforce/Inbox_Responder/started.log")
        r["auto_reply_starts"] = ((try? String(contentsOf: started, encoding: .utf8)) ?? "").split(separator: "\n").map(String.init)
        return r
    }

    /// A real click, as your mouse makes it, at a point of the HQ page (page coordinates).
    func nativeClick(_ x: Double, _ y: Double) async {
        let zoom = Double(web.pageZoom)
        var point = NSPoint(x: x * zoom, y: y * zoom)
        if !web.isFlipped { point.y = web.bounds.height - point.y }
        let location = web.convert(point, to: nil)
        for (type, pressure) in [(NSEvent.EventType.leftMouseDown, Float(1)), (NSEvent.EventType.leftMouseUp, Float(0))] {
            if let event = NSEvent.mouseEvent(with: type, location: location, modifierFlags: [], timestamp: ProcessInfo.processInfo.systemUptime,
                                              windowNumber: window.windowNumber, context: nil, eventNumber: 0, clickCount: 1, pressure: pressure) {
                if type == .leftMouseDown { web.mouseDown(with: event) } else { web.mouseUp(with: event) }
            }
            try? await Task.sleep(nanoseconds: 80_000_000)
        }
    }

    /// Self-test of a review copy only (--hq): decision cards. Needs the copy's fictional cards D-0001 and D-0002 (and, if
    /// present, AQ-0001 with both reviews). A page script's click must record nothing; a hidden button must refuse; your
    /// real click records the press; an earlier code and the fictional test page are refused.
    /// Drafts (Thu Dec 17, 2026): a draft read through the app, and refusals. On a review copy also your Save (the next version,
    /// by you), a stale Save, a draft button that says Confirm (refused: a draft's button says Approve), your real click on Approve,
    /// and Request revisions with your words. With --hq naming your real HQ only the reading runs: nothing is saved or pressed.
    func draftTest(real: Bool) async -> [String: Any] {
        var r: [String: Any] = [:]
        func page(_ body: String, _ args: [String: Any] = [:]) async -> Any {
            do { return try await web.callAsyncJavaScript(body, arguments: args, in: nil, contentWorld: .page) ?? NSNull() }
            catch { return "error: \(error.localizedDescription)" }
        }
        func items() -> [[String: Any]] {
            guard let data = try? Data(contentsOf: hqFolder.appendingPathComponent("13_Human_Approval_Centre/Drafts/drafts.json")),
                  let j = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any] else { return [] }
            return j["items"] as? [[String: Any]] ?? []
        }
        func draft(_ id: String) -> [String: Any] { items().first { ($0["id"] as? String) == id } ?? [:] }
        func cur(_ d: [String: Any]) -> (v: String, code: String, file: String, by: String) {
            let x = (d["versions"] as? [[String: Any]])?.last ?? [:]
            return ("\(x["v"] ?? "")", x["code"] as? String ?? "", x["file"] as? String ?? "", x["by"] as? String ?? "")
        }
        let texts = items().filter { ["md", "txt"].contains((cur($0).file as NSString).pathExtension.lowercased()) && ($0["status"] as? String) != "archived" }
        guard let first = texts.first, let id = first["id"] as? String else { return ["skipped": "no text draft here"] }
        let c = cur(first)
        let fileBytes = (try? Data(contentsOf: hqFolder.appendingPathComponent(c.file)))?.count ?? -1
        web.loadFileURL(hqPage, allowingReadAccessTo: hqFolder)
        try? await Task.sleep(nanoseconds: 3_000_000_000)
        r["read"] = await page("""
          const h = window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.hqDrafts;
          if (!h) return 'no Drafts bridge on the HQ page';
          const x = await h.postMessage({ action: 'read', id });
          return { id, ok: x.ok, v: x.v, code_matches: x.code === code, bytes: typeof x.text === 'string' ? new TextEncoder().encode(x.text).length : null, file_bytes: size };
        """, ["id": id, "code": c.code, "size": fileBytes])
        r["read_refused"] = await page("""
          const h = window.webkit.messageHandlers.hqDrafts, out = {};
          const tries = { bad_id: { action: 'read', id: 'DR-12' }, unknown: { action: 'read', id: 'DR-9999' }, path: { action: 'read', id: '../drafts.json' },
                          unknown_action: { action: 'remove', id } };
          for (const [k, m] of Object.entries(tries)) { try { out[k] = await h.postMessage(m); } catch (e) { out[k] = 'threw ' + e; } }
          return out;
        """, ["id": id])
        r["drafts_view"] = await page("""
          location.hash = '#drafts'; await new Promise(f => setTimeout(f, 900));
          const all = (window.HQ_WORKFORCE && window.HQ_WORKFORCE.drafts) || [];   // your page never lists fictional test drafts
          return { shown: !!document.querySelector('#view-drafts:not([hidden])'), rows: document.querySelectorAll('[data-dr-list] .dr-row').length,
                   in_page_data: all.length, fictional_in_page_data: all.filter(d => d.test).length,
                   in_app: document.documentElement.getAttribute('data-hq-decide'), errors: window.__hqErrors || [] };
        """)
        if real { r["save_and_presses"] = "not run: --hq names your real HQ, so nothing is saved or pressed"; return r }
        let orig = (try? String(contentsOf: hqFolder.appendingPathComponent(c.file), encoding: .utf8)) ?? ""
        r["save"] = await page("return await window.webkit.messageHandlers.hqDrafts.postMessage({ action: 'save', id, v, code, text })",
                               ["id": id, "v": c.v, "code": c.code, "text": orig + "\n\nFictional self-test edit on a review copy.\n"])
        let a = cur(draft(id))
        r["after_save"] = ["v": a.v, "by": a.by, "status": draft(id)["status"] ?? ""] as [String: Any]
        r["stale_save"] = await page("return await window.webkit.messageHandlers.hqDrafts.postMessage({ action: 'save', id, v, code, text: 'Fictional.' })",
                                     ["id": id, "v": c.v, "code": c.code])
        let placed = await page("""
          const mk = (top, label) => { const li = document.createElement('div'); li.id = '__hqDraft_' + top; li.setAttribute('data-hq-card', id);
            li.style.cssText = 'position:fixed;left:16px;top:' + top + 'px;z-index:2147483647;padding:8px;background:#091E30';
            const b = document.createElement('button'); b.type = 'button'; b.textContent = label; b.className = 'btn';
            b.setAttribute('data-hq-decide', 'confirm'); b.setAttribute('data-kind', 'dr'); b.setAttribute('data-id', id); b.setAttribute('data-v', v); b.setAttribute('data-code', code);
            b.style.cssText = 'width:160px;height:44px'; li.appendChild(b); document.body.appendChild(li);
            const r = b.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; };
          window.__hqDrafted = [];
          window.addEventListener('hq-decided', e => window.__hqDrafted.push(e.target.getAttribute('data-hq-result')), true);
          return { wrong: mk(90, 'Confirm'), approve: mk(170, 'Approve') };
        """, ["id": id, "v": a.v, "code": a.code])
        if let p = placed as? [String: Any], let w = p["wrong"] as? [String: Any], let ap = p["approve"] as? [String: Any],
           let wx = w["x"] as? Double, let wy = w["y"] as? Double, let ax = ap["x"] as? Double, let ay = ap["y"] as? Double {
            await nativeClick(wx, wy)
            try? await Task.sleep(nanoseconds: 1_500_000_000)
            r["confirm_label_left_it"] = draft(id)["status"] ?? ""
            await nativeClick(ax, ay)
            for _ in 0..<40 where (draft(id)["status"] as? String) != "approved" { try? await Task.sleep(nanoseconds: 250_000_000) }
            for _ in 0..<40 {   // the page hears the result after the HQ has redrawn its data
                if let n = await page("return (window.__hqDrafted || []).length") as? Int, n >= 2 { break }
                try? await Task.sleep(nanoseconds: 250_000_000)
            }
            r["approve_made_it"] = draft(id)["status"] ?? ""
            r["approval"] = (draft(id)["approval"] as? [String: Any]).map { ["v": $0["v"] ?? "", "via": $0["via"] ?? "", "words": $0["words"] ?? ""] } as Any
            r["page_heard"] = await page("return window.__hqDrafted")
            _ = await page("document.querySelectorAll('[id^=__hqDraft_]').forEach(n => n.remove()); return 1")
        } else {
            r["placed"] = "the test buttons could not be placed"
        }
        if let second = texts.dropFirst().first, let id2 = second["id"] as? String {
            let c2 = cur(second)
            let placed2 = await page("""
              window.__hqRevised = []; window.addEventListener('hq-decided', e => window.__hqRevised.push(e.target.getAttribute('data-hq-result')), true);
              const li = document.createElement('div'); li.id = '__hqDraft_rev'; li.setAttribute('data-hq-card', id);
              li.style.cssText = 'position:fixed;left:16px;top:250px;z-index:2147483647;padding:8px;background:#091E30';
              const ta = document.createElement('textarea'); ta.setAttribute('data-dc-words', ''); ta.value = 'Fictional: please shorten the second paragraph.'; li.appendChild(ta);
              const b = document.createElement('button'); b.type = 'button'; b.textContent = 'Request revisions'; b.className = 'btn';
              b.setAttribute('data-hq-decide', 'change'); b.setAttribute('data-kind', 'dr'); b.setAttribute('data-id', id); b.setAttribute('data-v', v); b.setAttribute('data-code', code);
              b.style.cssText = 'width:180px;height:44px'; li.appendChild(b); document.body.appendChild(li);
              const r = b.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 };
            """, ["id": id2, "v": c2.v, "code": c2.code])
            if let p2 = placed2 as? [String: Any], let x = p2["x"] as? Double, let y = p2["y"] as? Double {
                await nativeClick(x, y)
                for _ in 0..<40 where (draft(id2)["status"] as? String) != "revisions" { try? await Task.sleep(nanoseconds: 250_000_000) }
                r["revisions_made_it"] = draft(id2)["status"] ?? ""
                r["revisions_words"] = (draft(id2)["revisions"] as? [[String: Any]])?.last?["words"] ?? ""
                for _ in 0..<40 {
                    if let n = await page("return (window.__hqRevised || []).length") as? Int, n >= 1 { break }
                    try? await Task.sleep(nanoseconds: 250_000_000)
                }
                r["revisions_page_heard"] = await page("return window.__hqRevised")
            }
            _ = await page("const n = document.getElementById('__hqDraft_rev'); if (n) n.remove(); return 1")
        }
        return r
    }

    /// Boardroom (Thu Dec 17, 2026): the page's Boardroom and the app's Boardroom bridge. Always: the view, and refusals that never
    /// reach the HQ tool. On a review copy also your Call, the same press twice, Ask, Assign, End refused before a meeting has
    /// started, your times, a scheduled meeting in the calendar, Cancel, and the fictional test page refused. The copy's own switch
    /// decides whether the team is started (a review copy keeps it off, so no run of Claude happens). With --hq naming your real
    /// HQ only the view and the refusals run: nothing is filed.
    func boardroomTest(real: Bool) async -> [String: Any] {
        var r: [String: Any] = [:]
        func page(_ body: String, _ args: [String: Any] = [:]) async -> Any {
            do { return try await web.callAsyncJavaScript(body, arguments: args, in: nil, contentWorld: .page) ?? NSNull() }
            catch { return "error: \(error.localizedDescription)" }
        }
        func json(_ rel: String) -> [String: Any] {
            guard let data = try? Data(contentsOf: hqFolder.appendingPathComponent(rel)),
                  let j = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any] else { return [:] }
            return j
        }
        func meeting(_ id: String) -> [String: Any] {
            let m = json("13_Human_Approval_Centre/Boardroom/\(id).json")
            let entries = m["entries"] as? [[String: Any]] ?? []
            return ["state": m["state"] ?? "", "called_by": m["called_by"] ?? "", "participants": m["participants"] ?? [],
                    "entries": entries.map { "\($0["by"] ?? "") \($0["kind"] ?? "")" }, "schedule_at": (m["schedule"] as? [String: Any])?["at"] ?? NSNull(),
                    "tasks": (m["outcomes"] as? [String: Any])?["tasks"] ?? []] as [String: Any]
        }
        web.loadFileURL(URL(string: hqPage.absoluteString + "#boardroom")!, allowingReadAccessTo: hqFolder)
        try? await Task.sleep(nanoseconds: 3_000_000_000)
        r["view"] = await page("""
          await new Promise(f => setTimeout(f, 600));
          const f = window.HQ_WORKFORCE || {};
          return { shown: !!document.querySelector('#view-boardroom:not([hidden])'), nav: !!document.querySelector('.nav a[href="#boardroom"]'),
                   hero: !!document.querySelector('#view-boardroom .br-hero'), tabs: document.querySelectorAll('#view-boardroom .br-tab').length,
                   meetings_in_page_data: (f.meetings || []).length, fictional_in_page_data: (f.meetings || []).filter(m => m.test).length,
                   switch_on: !!(f.boardroom && f.boardroom.enabled),
                   bridge: !!(window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.hqBoardroom), errors: window.__hqErrors || [] };
        """)
        r["refused"] = await page("""
          const h = window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.hqBoardroom;
          if (!h) return 'no Boardroom bridge on the HQ page';
          const ref = 'M-20261217-1800-ab12', out = {};
          const tries = { unknown_action: { action: 'approve', ref, meeting: 'MT-0001' }, bad_ref: { action: 'say', ref: 'X-1', meeting: 'MT-0001', body: 'Fictional.' },
            bad_meeting: { action: 'say', ref, meeting: '../MT-0001', body: 'Fictional.' }, empty_words: { action: 'say', ref, meeting: 'MT-0001', body: '   ' },
            too_long: { action: 'say', ref, meeting: 'MT-0001', body: 'x'.repeat(6001) },
            four_answerers: { action: 'say', ref, meeting: 'MT-0001', body: 'Fictional.', to: ['cro', 'cfo', 'cto', 'clo'] },
            no_subject: { action: 'call', ref, kind: 'executive', subject: ' ', with: ['cro'] }, bad_kind: { action: 'call', ref, kind: 'board', subject: 'Fictional', with: ['cro'] },
            bad_member: { action: 'call', ref, kind: 'internal', subject: 'Fictional', with: ['../x'] }, nobody: { action: 'call', ref, kind: 'internal', subject: 'Fictional', with: [] },
            internal_with_time: { action: 'call', ref, kind: 'internal', subject: 'Fictional', with: ['cro'], at: '2030-01-08T10:00' },
            bad_time: { action: 'call', ref, kind: 'executive', subject: 'Fictional', with: ['cro'], at: 'tomorrow' },
            bad_day: { action: 'availability', windows: [{ day: 'someday', from: '09:00', to: '10:00' }] },
            bad_hour: { action: 'availability', windows: [{ day: 'tue', from: '25:00', to: '26:00' }] },
            bad_due: { action: 'assign', ref, meeting: 'MT-0001', owner: 'cro', body: 'Fictional.', due: 'soon' } };
          for (const [k, m] of Object.entries(tries)) { try { const x = await h.postMessage(m); out[k] = x.ok ? 'FILED' : x.error; } catch (e) { out[k] = 'threw ' + e; } }
          return out;
        """)
        if real { r["presses"] = "not run: --hq names your real HQ, so nothing is filed"; return r }
        let call = await page("""
          const h = window.webkit.messageHandlers.hqBoardroom;
          const m = { action: 'call', ref: 'M-20261217-1801-0c0d', kind: 'internal', subject: 'Fictional self-test meeting',
                      purpose: 'Fictional: a review copy only.', with: ['cro', 'cfo'], agenda: ['Fictional point'] };
          return { first: await h.postMessage(m), again: await h.postMessage(m) };
        """)
        r["call"] = call
        let mt = ((call as? [String: Any])?["first"] as? [String: Any])?["meeting"] as? String ?? ""
        guard !mt.isEmpty else { r["presses"] = "stopped: the call was not filed"; return r }
        r["after_call"] = meeting(mt)
        r["say"] = await page("""
          return await window.webkit.messageHandlers.hqBoardroom.postMessage({ action: 'say', ref: 'M-20261217-1802-0e0f', meeting: mt,
            says: 'challenge', to: ['cfo'], body: '-- Fictional: what would this cost? (a self-test on a review copy)' });
        """, ["mt": mt])
        r["assign"] = await page("""
          return await window.webkit.messageHandlers.hqBoardroom.postMessage({ action: 'assign', ref: 'M-20261217-1803-1a1b', meeting: mt,
            owner: 'cro', body: 'Fictional: a self-test task on a review copy.', due: '' });
        """, ["mt": mt])
        r["after_say_and_assign"] = meeting(mt)
        r["end_before_start"] = await page("""
          return await window.webkit.messageHandlers.hqBoardroom.postMessage({ action: 'end', ref: 'M-20261217-1804-2a2b', meeting: mt });
        """, ["mt": mt])
        r["availability"] = await page("""
          return await window.webkit.messageHandlers.hqBoardroom.postMessage({ action: 'availability', windows: [{ day: 'tue', from: '09:30', to: '11:00' }] });
        """)
        r["availability_file"] = (json("13_Human_Approval_Centre/Boardroom/availability.json")["windows"] as Any?) ?? NSNull()
        let sched = await page("""
          const d = new Date(Date.now() + 14 * 86400000), p = n => String(n).padStart(2, '0');
          const at = `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T10:00`;
          const x = await window.webkit.messageHandlers.hqBoardroom.postMessage({ action: 'call', ref: 'M-20261217-1805-3a3b', kind: 'executive',
            subject: 'Fictional scheduled self-test meeting', with: ['cro'], at });
          return Object.assign({ asked_for: at }, x);
        """)
        r["scheduled"] = sched
        let mt2 = (sched as? [String: Any])?["meeting"] as? String ?? ""
        if !mt2.isEmpty {
            r["after_scheduled"] = meeting(mt2)
            let cal = (json("02_Workforce/Work/deadlines.json")["items"] as? [[String: Any]] ?? []).filter { ($0["meeting"] as? String) == mt2 }
            r["calendar"] = cal.map { "\($0["date"] ?? "") \($0["what"] ?? "")" }
        }
        r["cancel"] = await page("""
          return await window.webkit.messageHandlers.hqBoardroom.postMessage({ action: 'cancel', ref: 'M-20261217-1806-4a4b', meeting: mt });
        """, ["mt": mt])
        r["after_cancel"] = meeting(mt)
        r["shown_after"] = await page("""
          if (window.HQTeam && window.HQTeam.reload) window.HQTeam.reload();   // the presses above went straight to the app, not through the page
          location.hash = '#boardroom'; await new Promise(f => setTimeout(f, 2500));
          const all = (window.HQ_WORKFORCE && window.HQ_WORKFORCE.meetings) || [];   // your page never lists fictional test meetings
          return { rows: document.querySelectorAll('#view-boardroom .br-row').length, hero: ((document.querySelector('#view-boardroom .br-hero h2') || {}).textContent || ''),
                   in_page_data: all.length, fictional_in_page_data: all.filter(m => m.test).length, errors: window.__hqErrors || [] };
        """)
        // Live Boardroom Discussions and the presentation's Download (Fri Dec 18, 2026): on a review copy with an open meeting
        let live = (1...40).map { String(format: "MT-%04d", $0) }.first { id in
            let m = json("13_Human_Approval_Centre/Boardroom/\(id).json")
            return m["agenda"] != nil && ["waiting_for_you", "in_session", "answering"].contains(m["state"] as? String ?? "")
        } ?? ""
        if live.isEmpty {
            r["live"] = "skipped: the review copy has no open meeting with an agenda"
        } else {
            r["live_meeting"] = live
            r["live"] = await page("""
              const h = window.webkit.messageHandlers.hqBoardroom, out = {};
              const tries = [
                ['pause', { action: 'pause' }], ['resume', { action: 'resume' }],
                ['discuss_empty', { action: 'discuss', body: '  ' }], ['motion_too_long', { action: 'motion', body: 'x'.repeat(601) }],
                ['say_all_simpler', { action: 'say', body: 'Fictional: please put it more simply (a self-test on a review copy).', says: 'simpler', to: ['all'], about: 'Fictional slide' }],
                ['say_all_and_member', { action: 'say', body: 'Fictional.', says: 'comment', to: ['all', 'cro'] }],
                ['motion', { action: 'motion', body: 'Fictional motion for a self-test on a review copy.' }], ['summarize', { action: 'summarize' }],
                ['observe', { action: 'observe' }], ['join', { action: 'join' }], ['next_topic_empty', { action: 'next_topic' }],
                ['discuss', { action: 'discuss', body: 'Fictional topic for a self-test.' }], ['bad_action', { action: 'approve' }] ];
              let k = 0x2b00;
              for (const [name, m] of tries) {
                k += 1;
                try { const x = await h.postMessage(Object.assign({ ref: 'M-20261218-0130-' + k.toString(16), meeting: mt }, m)); out[name] = x.ok ? 'FILED · ' + x.started : x.error; }
                catch (e) { out[name] = 'threw ' + e; }
              }
              return out;
            """, ["mt": live])
            let after = json("13_Human_Approval_Centre/Boardroom/\(live).json")
            r["live_after"] = ["discussion": after["discussion"] ?? NSNull(),
                               "last_entries": ((after["entries"] as? [[String: Any]]) ?? []).suffix(10).map { "\($0["by"] ?? "") \($0["kind"] ?? "") \(($0["body"] as? String ?? "").prefix(60))" }] as [String: Any]
            if let h = await page("if (window.HQTeam && window.HQTeam.reload) window.HQTeam.reload(); await new Promise(f => setTimeout(f, 1500)); return ((window.HQ_WORKFORCE.presentations || []).find(d => d.meeting === mt) || { slides: [] }).slides.length;", ["mt": live]) as? NSNumber {
                r["deck_slides"] = h
            }
            for f in ["pptx", "pdf", "docx"] {
                r["export_" + f] = await page("return await window.webkit.messageHandlers.hqBoardroom.postMessage({ action: 'export', meeting: mt, format: f });", ["mt": live, "f": f])
            }
            r["fullscreen"] = await page("return await window.webkit.messageHandlers.hqBoardroom.postMessage({ action: 'fullscreen' });")
            if let dir = selfTestFolder {
                let names = ((try? FileManager.default.contentsOfDirectory(atPath: dir.path)) ?? []).filter { $0.hasSuffix(".pptx") || $0.hasSuffix(".pdf") }.sorted()
                r["export_files"] = names.map { n -> [String: Any] in
                    let u = dir.appendingPathComponent(n)
                    let attrs = try? FileManager.default.attributesOfItem(atPath: u.path)
                    return ["name": n, "bytes": (attrs?[.size] as? NSNumber)?.intValue ?? 0,
                            "pdf_pages": n.hasSuffix(".pdf") ? (PDFDocument(url: u)?.pageCount ?? -1) : -1]
                }
            }
        }
        let started = hqFolder.appendingPathComponent("02_Workforce/Boardroom/started.log")
        r["team_starts"] = ((try? String(contentsOf: started, encoding: .utf8)) ?? "").split(separator: "\n").map(String.init)
        web.loadFileURL(URL(string: hqPage.absoluteString + "?test=fictional#boardroom")!, allowingReadAccessTo: hqFolder)
        try? await Task.sleep(nanoseconds: 2_500_000_000)
        r["fictional_test_page"] = await page("""
          const h = window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.hqBoardroom;
          if (!h) return 'no bridge';
          try { return await h.postMessage({ action: 'call', ref: 'M-20261217-1807-5a5b', kind: 'internal', subject: 'Fictional: must be refused here', with: ['cro'] }); }
          catch (e) { return 'threw ' + e; }
        """)
        web.loadFileURL(hqPage, allowingReadAccessTo: hqFolder)
        try? await Task.sleep(nanoseconds: 1_500_000_000)
        return r
    }

    func decisionTest() async -> [String: Any] {
        var r: [String: Any] = [:]
        func page(_ body: String, _ args: [String: Any] = [:]) async -> Any {
            do { return try await web.callAsyncJavaScript(body, arguments: args, in: nil, contentWorld: .page) ?? NSNull() }
            catch { return "error: \(error.localizedDescription)" }
        }
        func app(_ body: String, _ args: [String: Any] = [:]) async -> Any {
            do { return try await web.callAsyncJavaScript(body, arguments: args, in: nil, contentWorld: decideWorld) ?? NSNull() }
            catch { return "error: \(error.localizedDescription)" }
        }
        func json(_ rel: String) -> [String: Any]? {
            guard let data = try? Data(contentsOf: hqFolder.appendingPathComponent(rel)) else { return nil }
            return (try? JSONSerialization.jsonObject(with: data)) as? [String: Any]
        }
        func card(_ id: String) -> [String: Any]? { json("13_Human_Approval_Centre/Decisions/\(id).json") }
        func state(_ id: String) -> String { card(id)?["state"] as? String ?? "missing" }
        func vc(_ d: [String: Any]?) -> (String, String) {
            let v = (d?["versions"] as? [[String: Any]])?.last ?? [:]
            return ("\(v["v"] ?? "")", v["code"] as? String ?? "")
        }
        guard card("D-0001") != nil, card("D-0002") != nil else { return ["skipped": "the review copy has no fictional cards D-0001 and D-0002"] }
        web.loadFileURL(hqPage, allowingReadAccessTo: hqFolder)
        try? await Task.sleep(nanoseconds: 4_000_000_000)
        r["page_flag"] = await page("return document.documentElement.getAttribute('data-hq-decide')")
        r["page_world_cannot_reach_the_handler"] = await page("return !(window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.hqDecision)")
        let (v1, c1) = vc(card("D-0001")), (v2, c2) = vc(card("D-0002"))
        let placed = await page("""
          const mk = (id, v, code, top, faint) => { const li = document.createElement('div'); li.id = '__hqDecide_' + id; li.setAttribute('data-hq-card', id);
            li.style.cssText = 'position:fixed;left:16px;top:' + top + 'px;z-index:2147483647;padding:8px;background:#091E30' + (faint ? ';opacity:0.05' : '');
            const b = document.createElement('button'); b.type = 'button'; b.textContent = 'Confirm'; b.className = 'btn btn-primary';
            b.setAttribute('data-hq-decide', 'confirm'); b.setAttribute('data-kind', 'd'); b.setAttribute('data-id', id); b.setAttribute('data-v', v); b.setAttribute('data-code', code);
            b.style.cssText = 'width:140px;height:44px'; li.appendChild(b); document.body.appendChild(li);
            const r = b.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; };
          window.__hqDecided = [];
          window.addEventListener('hq-decided', e => window.__hqDecided.push(e.target.getAttribute('data-id') + ' ' + e.target.getAttribute('data-hq-result')), true);
          return { one: mk('D-0001', v1, c1, 90, false), two: mk('D-0002', v2, c2, 170, true) };
        """, ["v1": v1, "c1": c1, "v2": v2, "c2": c2])
        // 1. A click made by a page script (not you) records nothing.
        _ = await page("document.querySelector('#__hqDecide_D-0001 button').click(); return 'clicked by a script'")
        try? await Task.sleep(nanoseconds: 1_500_000_000)
        r["script_click_left_it"] = state("D-0001")
        // 2. An earlier version's code, through the app's own world: refused.
        r["earlier_code"] = await app("return await window.webkit.messageHandlers.hqDecision.postMessage(m)",
                                      ["m": ["kind": "d", "id": "D-0001", "v": v1, "code": "ZZZ-ZZZ", "choice": "confirm", "words": ""]])
        if let p = placed as? [String: Any], let one = p["one"] as? [String: Any], let two = p["two"] as? [String: Any],
           let x1 = one["x"] as? Double, let y1 = one["y"] as? Double, let x2 = two["x"] as? Double, let y2 = two["y"] as? Double {
            // 3. A real click on a button you could hardly see: refused.
            await nativeClick(x2, y2)
            try? await Task.sleep(nanoseconds: 2_000_000_000)
            r["faint_button_left_it"] = state("D-0002")
            // 4. Your real click on a visible Confirm: recorded on that exact version.
            await nativeClick(x1, y1)
            for _ in 0..<40 where state("D-0001") == "waiting" { try? await Task.sleep(nanoseconds: 250_000_000) }
            try? await Task.sleep(nanoseconds: 800_000_000)
            r["real_click_made_it"] = state("D-0001")
            r["recorded"] = (card("D-0001")?["decision"] as? [String: Any]).map { ["choice": $0["choice"] ?? "", "v": $0["v"] ?? "", "via": $0["via"] ?? ""] } as Any
            r["page_heard"] = await page("return window.__hqDecided")
        } else {
            r["placed"] = "the test buttons could not be placed"
        }
        // 5. An approval-queue item, if the copy has one with both reviews: Confirm records your approval in the gate's words.
        if let q = json("13_Human_Approval_Centre/Queue/AQ-0001/action.json") {
            let (qv, qc) = vc(q)
            r["queue_confirm"] = await app("return await window.webkit.messageHandlers.hqDecision.postMessage(m)",
                                           ["m": ["kind": "aq", "id": "AQ-0001", "v": qv, "code": qc, "choice": "confirm", "words": ""]])
            r["queue_after"] = (json("13_Human_Approval_Centre/Queue/AQ-0001/action.json")?["decision"] as? [String: Any]).map { ["outcome": $0["outcome"] ?? "", "words": $0["words"] ?? ""] } as Any
        }
        _ = await page("document.querySelectorAll('[id^=__hqDecide_]').forEach(n => n.remove()); return 'removed'")
        // 6. The fictional test page cannot record a decision, even from the app's own world.
        web.loadFileURL(URL(string: hqPage.absoluteString + "?test=fictional#approvals")!, allowingReadAccessTo: hqFolder)
        try? await Task.sleep(nanoseconds: 2_500_000_000)
        r["fictional_test_page"] = await app("return await window.webkit.messageHandlers.hqDecision.postMessage(m)",
                                             ["m": ["kind": "d", "id": "D-0002", "v": v2, "code": c2, "choice": "not_confirm", "words": ""]])
        r["fictional_left_it"] = state("D-0002")
        web.loadFileURL(hqPage, allowingReadAccessTo: hqFolder)
        try? await Task.sleep(nanoseconds: 3_000_000_000)
        // 7. The Decision Centre's labels (Fri Dec 18, 2026): the build flag, and your real click on a visible Decline records Not confirm.
        r["page_flag_v"] = await page("return document.documentElement.getAttribute('data-hq-decide-v')")
        let (v2b, c2b) = vc(card("D-0002"))
        let placedV2 = await page("""
          const li = document.createElement('div'); li.id = '__hqDecide_v2'; li.setAttribute('data-hq-card', 'D-0002');
          li.style.cssText = 'position:fixed;left:16px;top:90px;z-index:2147483647;padding:8px;background:#091E30';
          const b = document.createElement('button'); b.type = 'button'; b.textContent = 'Decline'; b.className = 'btn';
          b.setAttribute('data-hq-decide', 'not_confirm'); b.setAttribute('data-kind', 'd'); b.setAttribute('data-id', 'D-0002');
          b.setAttribute('data-v', v); b.setAttribute('data-code', code);
          b.style.cssText = 'width:140px;height:44px'; li.appendChild(b); document.body.appendChild(li);
          const r = b.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 };
        """, ["v": v2b, "code": c2b])
        if let p = placedV2 as? [String: Any], let x = p["x"] as? Double, let y = p["y"] as? Double {
            await nativeClick(x, y)
            for _ in 0..<40 where state("D-0002") == "waiting" { try? await Task.sleep(nanoseconds: 250_000_000) }
            r["decline_label_made_it"] = state("D-0002")
        } else {
            r["decline_label_made_it"] = "the test button could not be placed"
        }
        _ = await page("document.querySelectorAll('[id^=__hqDecide_]').forEach(n => n.remove()); return 'removed'")
        let started = hqFolder.appendingPathComponent("02_Workforce/Followthrough/started.log")
        r["follow_through_starts"] = ((try? String(contentsOf: started, encoding: .utf8)) ?? "").split(separator: "\n").map(String.init)
        return r
    }

    /// Decision Centre, voices and Call Mode (Fri Dec 18, 2026). On your real HQ, only requests the app refuses before the HQ
    /// tool runs, so nothing is filed. On a review copy: Defer and Discuss on fictional cards D-0003 and D-0004, which keep
    /// waiting; voices saved, a shared voice and a novelty voice refused; a fictional prospect's contacts and a call outcome.
    func actionsTest(real: Bool) async -> [String: Any] {
        var r: [String: Any] = [:]
        func page(_ body: String, _ args: [String: Any] = [:]) async -> Any {
            do { return try await web.callAsyncJavaScript(body, arguments: args, in: nil, contentWorld: .page) ?? NSNull() }
            catch { return "error: \(error.localizedDescription)" }
        }
        func post(_ h: String, _ m: [String: Any]) async -> Any {
            await page("return await window.webkit.messageHandlers[h].postMessage(m)", ["h": h, "m": m])
        }
        func json(_ rel: String) -> [String: Any]? {
            guard let data = try? Data(contentsOf: hqFolder.appendingPathComponent(rel)) else { return nil }
            return (try? JSONSerialization.jsonObject(with: data)) as? [String: Any]
        }
        func card(_ id: String) -> [String: Any]? { json("13_Human_Approval_Centre/Decisions/\(id).json") }
        web.loadFileURL(hqPage, allowingReadAccessTo: hqFolder)
        try? await Task.sleep(nanoseconds: 3_000_000_000)
        r["bridges"] = await page("""
          const h = window.webkit && window.webkit.messageHandlers;
          return { actions: !!(h && h.hqActions), calls: !!(h && h.hqCalls), decide_v: document.documentElement.getAttribute('data-hq-decide-v') };
        """)
        // Refused by the app itself, before any HQ tool runs: nothing can be filed.
        r["bad_card"] = await post("hqActions", ["action": "decision-defer", "id": "D-12", "until": "2027-01-04"])
        r["bad_day"] = await post("hqActions", ["action": "decision-defer", "id": "D-0003", "until": "next week"])
        r["not_an_action"] = await post("hqActions", ["action": "decision-record", "id": "D-0003"])
        r["bad_prospect"] = await post("hqCalls", ["action": "contacts", "id": "CP-1"])
        r["no_outcome"] = await post("hqCalls", ["action": "record", "id": "CP-0001", "outcome": "", "notes": ""])
        if real { return r }
        guard card("D-0003") != nil, card("D-0004") != nil else { r["skipped"] = "the review copy has no fictional cards D-0003 and D-0004"; return r }
        let f = DateFormatter()
        f.locale = Locale(identifier: "en_US_POSIX")
        f.dateFormat = "yyyy-MM-dd"
        let back = f.string(from: Date().addingTimeInterval(3 * 86_400))
        r["defer"] = await post("hqActions", ["action": "decision-defer", "id": "D-0003", "until": back])
        r["defer_until"] = (card("D-0003")?["deferred"] as? [String: Any])?["until"] as? String ?? "none"
        r["discuss"] = await post("hqActions", ["action": "decision-discuss", "id": "D-0004"])
        r["discuss_on_file"] = card("D-0004")?["discuss"] != nil
        r["still_waiting"] = [card("D-0003")?["state"] as? String ?? "missing", card("D-0004")?["state"] as? String ?? "missing"]
        let two: [String: Any] = ["cos": ["mode": "voice", "voice": "Daniel", "lang": "en-GB", "rate": 1, "volume": 1] as [String: Any],
                                  "cro": ["mode": "voice", "voice": "Rishi", "lang": "en-IN", "rate": 1, "volume": 1] as [String: Any],
                                  "cfo": ["mode": "text", "voice": NSNull(), "lang": NSNull(), "rate": 1, "volume": 1] as [String: Any]]
        r["voices_save"] = await post("hqActions", ["action": "voices-save", "members": two])
        let saved = (json("02_Workforce/Voices/saved.json")?["members"] as? [String: Any]) ?? [:]
        r["voices_saved"] = saved.keys.sorted().map { k in "\(k): \(((saved[k] as? [String: Any])?["voice"] as? String) ?? "text")" }
        let shared: [String: Any] = ["cos": ["mode": "voice", "voice": "Daniel", "lang": "en-GB", "rate": 1, "volume": 1] as [String: Any],
                                     "cro": ["mode": "voice", "voice": "Daniel", "lang": "en-GB", "rate": 1, "volume": 1] as [String: Any]]
        r["voices_shared"] = await post("hqActions", ["action": "voices-save", "members": shared])
        let novelty: [String: Any] = ["cos": ["mode": "voice", "voice": "Zarvox", "lang": "en-US", "rate": 1, "volume": 1] as [String: Any]]
        r["voices_novelty"] = await post("hqActions", ["action": "voices-save", "members": novelty])
        r["contacts"] = await post("hqCalls", ["action": "contacts", "id": "CP-0001"])
        r["record"] = await post("hqCalls", ["action": "record", "id": "CP-0001", "outcome": "follow_up_later",
                                             "notes": "Fictional: asked to talk again in January.", "objection": "", "next_date": ""])
        let items = (json("09_Revenue_and_Sales/Client_Pipeline/prospects.json")?["items"] as? [[String: Any]]) ?? []
        r["prospect_after"] = items.first(where: { ($0["id"] as? String) == "CP-0001" }).map { ["stage": $0["stage"] ?? "", "follow_up": $0["follow_up"] ?? ""] } as Any
        web.loadFileURL(URL(string: hqPage.absoluteString + "?test=fictional")!, allowingReadAccessTo: hqFolder)
        try? await Task.sleep(nanoseconds: 2_500_000_000)
        r["fictional_actions"] = await post("hqActions", ["action": "decision-discuss", "id": "D-0003"])
        r["fictional_calls"] = await post("hqCalls", ["action": "contacts", "id": "CP-0001"])
        web.loadFileURL(hqPage, allowingReadAccessTo: hqFolder)
        try? await Task.sleep(nanoseconds: 1_500_000_000)
        return r
    }

    /// Costs (Fri Dec 18, 2026). On your real HQ, only requests the app refuses before the HQ tool runs, so nothing is filed.
    /// On a review copy: a fictional receipt copied in as Attach receipt would (the picker needs you), a fictional cost recorded
    /// with it, the receipt filed read-only, the cost corrected once and a second correction refused; the fictional test page
    /// cannot record.
    func costsTest(real: Bool) async -> [String: Any] {
        var r: [String: Any] = [:]
        func page(_ body: String, _ args: [String: Any] = [:]) async -> Any {
            do { return try await web.callAsyncJavaScript(body, arguments: args, in: nil, contentWorld: .page) ?? NSNull() }
            catch { return "error: \(error.localizedDescription)" }
        }
        func post(_ m: [String: Any]) async -> Any { await page("return await window.webkit.messageHandlers.hqCosts.postMessage(m)", ["m": m]) }
        web.loadFileURL(hqPage, allowingReadAccessTo: hqFolder)
        try? await Task.sleep(nanoseconds: 3_000_000_000)
        r["bridge"] = await page("return !!(window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.hqCosts)")
        r["card"] = await page("return { card: !!document.querySelector('[data-costs]'), button: !!document.querySelector('[data-costs] [data-cost-open]') }")
        let f = DateFormatter()
        f.locale = Locale(identifier: "en_US_POSIX")
        f.timeZone = TimeZone(identifier: "America/Toronto")
        f.dateFormat = "yyyy-MM-dd"
        let today = f.string(from: Date())
        let good: [String: Any] = ["action": "record", "date": today, "what": "Fictional: 30 large-print workbooks", "amount": "12.50",
                                   "category": "printing", "monthly": false, "follows": "", "receipt": ""]
        // Refused by the app itself, before any HQ tool runs: nothing can be filed.
        r["bad_amount"] = await post(good.merging(["amount": "twelve"]) { $1 })
        r["bad_day"] = await post(good.merging(["date": "tomorrow"]) { $1 })
        r["bad_category"] = await post(good.merging(["category": "Printing!"]) { $1 })
        r["no_words"] = await post(good.merging(["what": " "]) { $1 })
        r["bad_receipt"] = await post(good.merging(["receipt": "../../etc/passwd"]) { $1 })
        r["bad_id"] = await post(["action": "reverse", "id": "EXP-1", "why": ""])
        r["not_an_action"] = await post(["action": "delete", "id": "EXP-0001"])
        if real { return r }
        // A review copy only: a fictional receipt, made here, copied in as Attach receipt would.
        let tmp = hqFolder.deletingLastPathComponent().appendingPathComponent("autonuity-receipt-test-" + String(UUID().uuidString.prefix(8)), isDirectory: true)
        try? FileManager.default.createDirectory(at: tmp, withIntermediateDirectories: true)
        let pdf = tmp.appendingPathComponent("Fictional receipt.pdf")
        FileManager.default.createFile(atPath: pdf.path, contents: Data("%PDF-1.4\n% Fictional receipt for the HQ self-test\n".utf8))
        let exe = tmp.appendingPathComponent("Fictional.exe")
        FileManager.default.createFile(atPath: exe.path, contents: Data("x".utf8))
        let (refused, why) = stageReceipt(exe)
        r["exe_refused"] = refused == nil ? why : "NOT REFUSED"
        let (staged, _) = stageReceipt(pdf)
        let ref = staged?["receipt"] as? String ?? ""
        r["staged"] = ref
        let rec = await post(good.merging(["receipt": ref]) { $1 })
        r["record"] = rec
        let id = (((rec as? [String: Any])?["result"]) as? [String: Any])?["id"] as? String ?? ""
        let kept = receiptsFolder().appendingPathComponent("\(id).pdf")
        r["receipt_kept"] = FileManager.default.fileExists(atPath: kept.path)
        r["receipt_mode"] = ((try? FileManager.default.attributesOfItem(atPath: kept.path))?[.posixPermissions] as? NSNumber).map { String($0.intValue, radix: 8) } ?? "none"
        r["incoming_left"] = (try? FileManager.default.contentsOfDirectory(atPath: receiptsFolder().appendingPathComponent("_incoming/\(ref)").path)) ?? ["gone"]
        r["correct"] = await post(["action": "reverse", "id": id, "why": "Fictional: self-test"])
        r["correct_again"] = await post(["action": "reverse", "id": id, "why": ""])
        let data = (try? String(contentsOf: hqFolder.appendingPathComponent("Interface/hq-revenue-data.js"), encoding: .utf8)) ?? ""
        r["page_data_has_no_receipt"] = !data.contains("receipt:" + id) && !data.contains(ref) && !data.contains("Founder_Private")
        web.loadFileURL(URL(string: hqPage.absoluteString + "?test=fictional")!, allowingReadAccessTo: hqFolder)
        try? await Task.sleep(nanoseconds: 2_500_000_000)
        r["fictional_page"] = await post(good)
        web.loadFileURL(hqPage, allowingReadAccessTo: hqFolder)
        try? await Task.sleep(nanoseconds: 1_500_000_000)
        return r
    }

    /// Self-test of a review copy only (--hq): attachments, without the file picker (that needs you): fictional files made
    /// here are copied in as Attach would, refused types stay out, and a message files them.
    func attachTest() async -> [String: Any] {
        var r: [String: Any] = [:]
        let fm = FileManager.default
        // Beside the review copy, not in the system's temporary folder, which a restricted launch may not be able to write.
        let tmp = hqFolder.deletingLastPathComponent().appendingPathComponent("autonuity-attach-test-" + String(UUID().uuidString.prefix(8)), isDirectory: true)
        try? fm.createDirectory(at: tmp, withIntermediateDirectories: true)
        let tv = NSTextView(frame: NSRect(x: 0, y: 0, width: 420, height: 120))
        tv.string = "Fictional attachment for the HQ self-test. ORCHID-SEVEN"
        let pdf = tmp.appendingPathComponent("Fictional report.pdf")
        try? tv.dataWithPDF(inside: tv.bounds).write(to: pdf)
        let rtfText = NSAttributedString(string: "Fictional notes for the HQ self-test. MAPLE-TWO")
        let rtf = tmp.appendingPathComponent("Fictional notes.rtf")
        try? rtfText.rtf(from: NSRange(location: 0, length: rtfText.length), documentAttributes: [:])?.write(to: rtf)
        let zip = tmp.appendingPathComponent("bundle.zip"); try? Data("PK fictional".utf8).write(to: zip)
        let cmd = tmp.appendingPathComponent("run.command"); try? Data("echo fictional".utf8).write(to: cmd)
        r["fixtures_made"] = [pdf, rtf, zip, cmd].map { fm.fileExists(atPath: $0.path) }
        let ref = "M-20261217-0930-ab12"
        let (a, whyA) = stageAttachment(pdf, ref: ref)
        let (b, whyB) = stageAttachment(rtf, ref: ref)
        r["pdf"] = a ?? whyA
        r["rtf"] = b ?? whyB
        r["zip"] = stageAttachment(zip, ref: ref).1
        r["command"] = stageAttachment(cmd, ref: ref).1
        let inc = incomingFolder(ref)
        r["pdf_text_copy"] = ((try? String(contentsOf: inc.appendingPathComponent("1_Fictional report.pdf.txt"), encoding: .utf8)) ?? "").contains("ORCHID-SEVEN")
        r["rtf_text_copy"] = ((try? String(contentsOf: inc.appendingPathComponent("2_Fictional notes.rtf.txt"), encoding: .utf8)) ?? "").contains("MAPLE-TWO")
        let ids = [a?["id"], b?["id"]].compactMap { $0 as? String }
        func run(_ body: String, _ args: [String: Any]) async -> Any {
            do { return try await web.callAsyncJavaScript(body, arguments: args, in: nil, contentWorld: .page) ?? NSNull() }
            catch { return "error: \(error.localizedDescription)" }
        }
        let filed = await run("""
          const h = window.webkit.messageHandlers.hqInbox;
          return await h.postMessage({ ref, kind: 'message', thread: null, to: { kind: 'direct', ids: ['legal'] }, subject: 'Fictional attachments', body: 'Fictional self-test with two attachments. Please ignore.', attachments: ids });
        """, ["ref": ref, "ids": ids])
        r["filed"] = filed
        r["stray_refused"] = await run("""
          const h = window.webkit.messageHandlers.hqInbox;
          return await h.postMessage({ ref: 'M-20261217-0931-cd34', kind: 'message', thread: null, to: { kind: 'direct', ids: ['legal'] }, subject: 'x', body: 'Fictional: must be refused.', attachments: ['_incoming/' + other + '/1_Fictional report.pdf'] });
        """, ["other": ref])
        if let f = filed as? [String: Any], let th = f["thread"] as? String, wholeMatch("TH-[0-9]{4}", th),
           let data = try? Data(contentsOf: hqFolder.appendingPathComponent("13_Human_Approval_Centre/Inbox/\(th).json")),
           let t = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any], let ms = t["messages"] as? [[String: Any]],
           let atts = ms.last?["attachments"] as? [[String: Any]] {
            r["filed_attachments"] = atts.map { ["name": $0["name"] ?? "", "text": $0["text"] ?? NSNull(),
                                                 "file_exists": fm.fileExists(atPath: hqFolder.appendingPathComponent(($0["file"] as? String) ?? "-").path)] }
        }
        try? fm.removeItem(at: tmp)
        return r
    }

    /// Clicks a temporary button that copies a test line with the HQ's own copy function, then puts your clipboard back.
    func copyTest() async -> [String: Any] {
        var r: [String: Any] = [:]
        let pb = NSPasteboard.general
        savedClipboard = (pb.pasteboardItems ?? []).map { item in
            let kept = NSPasteboardItem()
            for type in item.types { if let data = item.data(forType: type) { kept.setData(data, forType: type) } }
            return kept
        }
        let marker = "AUTONUITY HQ window copy test " + String(UUID().uuidString.prefix(8))
        let place = """
        (() => { const b = document.createElement('button'); b.id = '__hqCopyTest'; b.textContent = 'Copy test';
          b.style.cssText = 'position:fixed;left:12px;top:12px;width:140px;height:44px;z-index:2147483647';
          b.onclick = async () => { window.__copyResult = 'clicked'; try { window.__copyResult = String(await HQUI.copy('\(marker)')); } catch (e) { window.__copyResult = 'error: ' + e; } };
          document.body.appendChild(b); const r = b.getBoundingClientRect();
          return JSON.stringify({ x: r.left + r.width / 2, y: r.top + r.height / 2 }); })()
        """
        guard let at = await jsonEval(web, place) as? [String: Any], let x = at["x"] as? Double, let y = at["y"] as? Double else {
            restoreClipboard()
            return ["error": "test button not placed"]
        }
        window.makeKeyAndOrderFront(nil)
        activate()
        try? await Task.sleep(nanoseconds: 800_000_000)
        r["window_key"] = window.isKeyWindow
        r["app_active"] = NSApp.isActive
        let zoom = Double(web.pageZoom)
        var point = NSPoint(x: x * zoom, y: y * zoom)
        if !web.isFlipped { point.y = web.bounds.height - point.y }
        let location = web.convert(point, to: nil)
        for (type, pressure) in [(NSEvent.EventType.leftMouseDown, Float(1)), (NSEvent.EventType.leftMouseUp, Float(0))] {
            if let event = NSEvent.mouseEvent(with: type, location: location, modifierFlags: [], timestamp: ProcessInfo.processInfo.systemUptime,
                                              windowNumber: window.windowNumber, context: nil, eventNumber: 0, clickCount: 1, pressure: pressure) {
                // Straight to the page, as a click does once the window is in front; a self-test may not take the focus from you.
                if type == .leftMouseDown { web.mouseDown(with: event) } else { web.mouseUp(with: event) }
            }
            try? await Task.sleep(nanoseconds: 80_000_000)
        }
        try? await Task.sleep(nanoseconds: 1_200_000_000)
        r["page_copy_result"] = await jsonEval(web, "JSON.stringify(String(window.__copyResult))")
        r["clipboard_held_test_line"] = pb.string(forType: .string) == marker
        _ = try? await web.evaluateJavaScript("(document.getElementById('__hqCopyTest') || { remove() {} }).remove(); 'ok'")
        restoreClipboard()
        r["clipboard_put_back"] = true
        return r
    }

    func restoreClipboard() {
        guard let saved = savedClipboard else { return }
        savedClipboard = nil
        let pb = NSPasteboard.general
        pb.clearContents()
        if !saved.isEmpty { pb.writeObjects(saved) }
    }

    func snapshot(_ dir: URL) async {
        await withCheckedContinuation { (done: CheckedContinuation<Void, Never>) in
            web.takeSnapshot(with: nil) { image, _ in
                if let image = image, let tiff = image.tiffRepresentation, let rep = NSBitmapImageRep(data: tiff),
                   let png = rep.representation(using: .png, properties: [:]) {
                    try? png.write(to: dir.appendingPathComponent("hq-app.png"))
                }
                done.resume()
            }
        }
    }

    func finishTest(_ dir: URL, _ report: [String: Any]) {
        guard !testFinished else { return }
        testFinished = true
        restoreClipboard()
        var r = report
        r["at"] = ISO8601DateFormatter().string(from: Date())
        if let data = try? JSONSerialization.data(withJSONObject: r, options: [.prettyPrinted, .sortedKeys]) {
            try? data.write(to: dir.appendingPathComponent("report.json"))
        }
        NSApp.terminate(nil)
    }
}

let arguments = CommandLine.arguments
let selfTestFolder: URL? = {
    guard let i = arguments.firstIndex(of: "--selftest"), i + 1 < arguments.count else { return nil }
    return URL(fileURLWithPath: arguments[i + 1], isDirectory: true)
}()
let clipboardCheck = selfTestFolder != nil && arguments.contains("--clipboard")
MainActor.assumeIsolated {
    let app = NSApplication.shared
    app.setActivationPolicy(selfTestFolder != nil && !clipboardCheck ? .accessory : .regular)
    let hq = HQApp(testDir: selfTestFolder, clipboardTest: clipboardCheck)
    app.delegate = hq
    withExtendedLifetime(hq) { app.run() }
}
