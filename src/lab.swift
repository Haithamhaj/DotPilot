import AppKit

let app = NSApplication.shared
app.setActivationPolicy(.regular)
let src = Bundle.main.bundleIdentifier == "local.dotpilot.DotPilotSource"
let dir = Bundle.main.bundleURL.deletingLastPathComponent()
let challenge = (try! String(contentsOf: dir.appendingPathComponent("challenge"), encoding: .utf8))
let w = NSWindow(
  contentRect: NSRect(x: src ? 190 : 705, y: 356, width: 480, height: 250),
  styleMask: [.titled, .closable], backing: .buffered, defer: false)
w.title = src ? "DotPilotSource" : "DotPilotInbox"
let title = NSTextField(
  labelWithString: src ? "DotPilot Lab  /  Test code" : "DotPilot Lab  /  Local inbox")
title.frame = NSRect(x: 24, y: 185, width: 430, height: 36)
title.font = .systemFont(ofSize: 22, weight: .bold)
let info = NSTextField(labelWithString: src ? "Preparing…" : "Waiting for a local test")
info.frame = NSRect(x: 24, y: 138, width: 430, height: 36)
info.font = .monospacedSystemFont(ofSize: 19, weight: .medium)
for view in [title, info] { w.contentView!.addSubview(view) }
class Editor: NSTextView {
  override func keyDown(with event: NSEvent) {
    guard event.keyCode == 36 else {
      super.keyDown(with: event)
      return
    }
    let file = dir.appendingPathComponent("result")
    let old = (try? String(contentsOf: file, encoding: .utf8)) ?? ""
    let score = old + (string == challenge + "\nTrial" ? "Y" : "N")
    try! score.write(to: file, atomically: true, encoding: .utf8)
    info.stringValue =
      score == "Y" ? "PASS • 1 received" : "CHECK • " + String(score.count) + " attempts"
    string = ""
  }
}
let field = Editor(frame: NSRect(x: 24, y: 25, width: 432, height: 104))
if src {
  DispatchQueue.main.asyncAfter(deadline: .now() + 4) { info.stringValue = challenge }
} else {
  field.isRichText = false
  field.setAccessibilityLabel("Compose message")
  w.contentView!.addSubview(field)
  w.makeFirstResponder(field)
}
w.makeKeyAndOrderFront(nil)
app.activate(ignoringOtherApps: true)
DispatchQueue.main.asyncAfter(deadline: .now() + 600) { NSApp.terminate(nil) }
app.run()
