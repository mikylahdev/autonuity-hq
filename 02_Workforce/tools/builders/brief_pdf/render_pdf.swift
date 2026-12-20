// Render a one-page HTML file to a one-page Letter PDF with WebKit.
// Usage: swift render_pdf.swift <in.html> <out.pdf>
// Prints the page content height and the font status; exits 4 if the content is taller than one page.
import AppKit
import WebKit

let args = CommandLine.arguments
guard args.count == 3 else { print("usage: render_pdf in.html out.pdf"); exit(1) }
let inURL = URL(fileURLWithPath: args[1])
let outURL = URL(fileURLWithPath: args[2])
let html = try String(contentsOf: inURL, encoding: .utf8)

let app = NSApplication.shared
app.setActivationPolicy(.prohibited)

final class Nav: NSObject, WKNavigationDelegate {
    var finished = false
    func webView(_ w: WKWebView, didFinish n: WKNavigation!) { finished = true }
    func webView(_ w: WKWebView, didFail n: WKNavigation!, withError e: Error) { print("load failed: \(e)"); exit(2) }
    func webView(_ w: WKWebView, didFailProvisionalNavigation n: WKNavigation!, withError e: Error) { print("load failed: \(e)"); exit(2) }
}

func spin(_ limit: Double = 30, _ cond: () -> Bool) {
    let end = Date().addingTimeInterval(limit)
    while !cond() && Date() < end { RunLoop.current.run(until: Date().addingTimeInterval(0.05)) }
}

let W: CGFloat = 612, H: CGFloat = 792
let web = WKWebView(frame: NSRect(x: 0, y: 0, width: W, height: H))
let nav = Nav()
web.navigationDelegate = nav
web.loadHTMLString(html, baseURL: nil)
spin { nav.finished }
guard nav.finished else { print("timed out loading"); exit(3) }

var info = ""
web.callAsyncJavaScript(
    "await document.fonts.ready; const p = document.querySelector('.page'); const f = [...document.fonts].map(x => x.family + ':' + x.status).join(','); return JSON.stringify({height: Math.ceil(p.getBoundingClientRect().height), fonts: f});",
    arguments: [:], in: nil, in: .page
) { r in
    switch r {
    case .success(let v): info = (v as? String) ?? "?"
    case .failure(let e): info = "{\"error\": \"\(e)\"}"
    }
}
spin { !info.isEmpty }
print(info)
if let d = info.data(using: .utf8),
   let o = try? JSONSerialization.jsonObject(with: d) as? [String: Any],
   let h = o["height"] as? Double, h > Double(H) {
    print("too tall for one page: \(Int(h)) > \(Int(H))")
    exit(4)
}

let cfg = WKPDFConfiguration()
cfg.rect = NSRect(x: 0, y: 0, width: W, height: H)
var done = false
web.createPDF(configuration: cfg) { r in
    switch r {
    case .success(let data):
        do { try data.write(to: outURL); print("pdf written: \(data.count) bytes") } catch { print("write failed: \(error)"); exit(5) }
    case .failure(let e): print("pdf failed: \(e)"); exit(6)
    }
    done = true
}
spin { done }
