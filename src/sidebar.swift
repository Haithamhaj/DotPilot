import AppKit
import ApplicationServices

func allowed(
  _ identifier: String, _ role: String, _ sub: String, _ chats: Bool, _ inHeader: Bool,
  _ focus: Bool, _ blank: Bool
) -> Bool {
  identifier == "TokenizedSearchBar_TextView" && role == "AXStaticText" && sub == "AXSearchField"
    && chats && inHeader && focus && blank
}
func searchMode(_ value: String?, _ query: String, _ blank: Bool) -> String {
  if let value = value { return value.utf8.elementsEqual(query.utf8) ? "reuse" : "occupied" }
  return blank ? "fresh" : "unknown"
}
func attr(_ e: AXUIElement, _ k: String) -> AnyObject? {
  var v: CFTypeRef?
  guard AXUIElementCopyAttributeValue(e, k as CFString, &v) == .success else { return nil }
  return v
}
func text(_ e: AXUIElement, _ k: String) -> String { attr(e, k) as? String ?? "" }
func emit(_ x: Any) -> Never {
  print(String(data: try! JSONSerialization.data(withJSONObject: x), encoding: .utf8)!)
  exit(0)
}
let a = CommandLine.arguments
if a.count == 2 && a[1] == "--self-test" {
  let id = "TokenizedSearchBar_TextView"
  let role = "AXStaticText"
  let sub = "AXSearchField"
  guard allowed(id, role, sub, true, true, true, true),
    !allowed("Composer", "AXTextArea", "", true, false, true, true),
    !allowed("SearchChat", role, sub, true, false, true, true),
    !allowed(id, role, sub, true, false, true, true),
    !allowed(id, role, sub, false, true, true, true),
    !allowed(id, role, sub, true, true, true, false),
    !allowed("", role, "", true, true, true, true)
  else { exit(1) }
  let q = "بحث"
  guard searchMode(q, q, false) == "reuse", searchMode("other", q, false) == "occupied",
    searchMode(nil, q, false) == "unknown", searchMode(nil, q, true) == "fresh",
    !allowed(
      "TokenizedSearchBar_TextView", "AXStaticText", "AXSearchField", true, true, false, true),
    !allowed("TokenizedSearchBar_TextView", "AXTextArea", "AXSearchField", true, true, true, true)
  else { exit(1) }
  emit(["passed": true])
}
var posted = false
if CGEventSource.keyState(.combinedSessionState, key: 53) { emit(["error": "Escape held"]) }
guard AXIsProcessTrusted() else { emit(["error": "Accessibility"]) }
guard let app = NSWorkspace.shared.frontmostApplication else { emit(["error": "No app"]) }
let p = app.processIdentifier
let ae = AXUIElementCreateApplication(p)
AXUIElementSetMessagingTimeout(ae, 1)
func fail(_ s: String) -> Never { emit(["error": s, "posted": posted] as [String: Any]) }
func secure(_ e: AXUIElement) -> Bool {
  text(e, "AXSubrole").contains("Secure") || (attr(e, "AXProtectedContent") as? Bool == true)
}
func focused() -> AXUIElement? {
  guard let t = attr(ae, "AXFocusedUIElement") else { return nil }
  return (t as! AXUIElement)
}
func box(_ e: AXUIElement) -> CGRect? {
  guard let pos = attr(e, "AXPosition"), let size = attr(e, "AXSize") else { return nil }
  var x = CGPoint.zero
  var wh = CGSize.zero
  guard AXValueGetValue(pos as! AXValue, .cgPoint, &x),
    AXValueGetValue(size as! AXValue, .cgSize, &wh)
  else { return nil }
  return CGRect(origin: x, size: wh)
}
guard app.bundleIdentifier == "net.whatsapp.WhatsApp", app.isActive,
  let win = attr(ae, "AXFocusedWindow")
else { fail("inactive") }
let w = win as! AXUIElement
func kids(_ e: AXUIElement) -> [AXUIElement] { attr(e, "AXChildren") as? [AXUIElement] ?? [] }
func can(_ e: AXUIElement, _ k: String) -> Bool {
  var y: DarwinBoolean = false
  return AXUIElementIsAttributeSettable(e, k as CFString, &y) == .success && y.boolValue
}
func tag(_ e: AXUIElement) -> String {
  for k in ["AXDescription", "AXTitle", "AXPlaceholderValue"] {
    let t = text(e, k).trimmingCharacters(in: .controlCharacters)
    if [
      "Search", "Chats", "Media", "Close search", "Search results", "Search Chat", "No results",
      "Search or start a new chat",
    ].contains(t) {
      return t
    }
  }
  return "-"
}
func id(_ e: AXUIElement) -> String { text(e, "AXIdentifier") }
func yes(_ e: AXUIElement, _ k: String) -> Bool { attr(e, k) as? Bool == true }
func one(_ l: [AXUIElement], _ msg: String) -> AXUIElement {
  guard l.count == 1 else { fail(msg) }
  return l[0]
}
func action(_ e: AXUIElement) {
  live()
  guard yes(e, "AXEnabled"), AXUIElementPerformAction(e, "AXPress" as CFString) == .success else {
    fail("press rejected")
  }
  usleep(450000)
}
func live() {
  guard app.isActive, attr(ae, "AXFocusedWindow").map({ CFEqual($0, w) }) == true,
    attr(ae, "AXMainWindow").map({ CFEqual($0, w) }) == true,
    !CGEventSource.keyState(.combinedSessionState, key: 53),
    kids(w).allSatisfy({ text($0, "AXRole") != "AXSheet" })
  else { fail("focus changed") }
}
func groups(_ e: AXUIElement) -> [AXUIElement] {
  kids(e).filter { text($0, "AXRole") == "AXGroup" }
}
func split() -> [AXUIElement] {
  live()
  let r = one(groups(one(groups(w), "root")), "split")
  let g = groups(r)
  guard g.count == 2 else { fail("panel mismatch") }
  return g
}
func tab(_ s: String) -> AXUIElement {
  one(groups(split()[0]).flatMap(kids).filter { id($0) == "SidebarButton_" + s }, "tab " + s)
}
func header() -> AXUIElement {
  one(
    groups(split()[1]).flatMap(groups).filter {
      kids($0).contains { id($0) == "TokenizedSearchBar_TextView" }
    }, "sidebar header")
}
func results() -> [AXUIElement] {
  groups(split()[1]).flatMap(groups).flatMap(groups).flatMap(groups).filter {
    tag($0) == "Search results"
  }
}
func closeBtn() -> [AXUIElement] {
  kids(header()).filter { id($0) == "TokenizedSearchBar_DeleteButton" && tag($0) == "Close search" }
}
func field(readOnly: Bool = false) -> AXUIElement {
  live()
  guard yes(tab("Chats"), "AXSelected"),
    kids(header()).contains(where: { tag($0) == "Chats" && text($0, "AXRole") == "AXHeading" }),
    closeBtn().count == 1, results().count == 1
  else { fail("global search not active") }
  let e = one(kids(header()).filter { id($0) == "TokenizedSearchBar_TextView" }, "search identity")
  guard let rect = box(e), let hb = box(header()), hb.contains(rect), rect.width > 60,
    rect.height > 10, let fw = attr(e, "AXWindow"), CFEqual(fw, w),
    text(e, "AXSubrole") == "AXSearchField", text(e, "AXRole") == "AXStaticText", !secure(e),
    yes(e, "AXEnabled"), can(e, "AXSelectedTextRange")
  else { fail("unverified field") }
  if !readOnly {
    guard yes(e, "AXFocused"), let f = focused(), CFEqual(f, e) else { fail("search not focused") }
  }
  var h: AXUIElement?
  guard AXUIElementCopyElementAtPosition(ae, Float(rect.midX), Float(rect.midY), &h) == .success,
    let hit = h, CFEqual(hit, e)
  else { fail("obscured") }
  return e
}
func empty(_ e: AXUIElement) -> Bool {
  var r = CFRange()
  return tag(e) == "Search"
    && text(e, "AXDescription").trimmingCharacters(in: .controlCharacters) == "Search"
    && attr(e, "AXValue") == nil
    && attr(e, "AXNumberOfCharacters") as? Int == text(e, "AXDescription").utf16.count
    && attr(e, "AXSelectedTextRange").map { AXValueGetValue($0 as! AXValue, .cfRange, &r) } == true
    && r.location == 0 && r.length == 0
}
func menu() {
  guard let menu = attr(ae, "AXMenuBar"), let wr = box(w) else { fail("menu") }
  let window = w
  func label(_ e: AXUIElement) -> String {
    text(e, "AXTitle").trimmingCharacters(in: .controlCharacters)
  }
  let files = kids(menu as! AXUIElement).filter { label($0) == "File" }
  guard files.count == 1 else { fail("File menu unavailable") }
  let choices = kids(files[0]).flatMap { kids($0) }.filter {
    label($0) == "Search" && text($0, "AXRole") == "AXMenuItem"
      && text($0, "AXMenuItemCmdChar").lowercased() == "f"
      && attr($0, "AXMenuItemCmdModifiers") as? Int == 0
  }
  guard choices.count == 1, attr(choices[0], "AXEnabled") as? Bool == true, app.isActive,
    let current = attr(ae, "AXFocusedWindow"), CFEqual(current, window), box(window) == wr,
    !CGEventSource.keyState(.combinedSessionState, key: 53)
  else { fail("Global Search unavailable or focus changed") }
  guard AXUIElementPerformAction(choices[0], "AXPress" as CFString) == .success else {
    fail("Global Search menu rejected")
  }
}
guard a.count == 1,
  let q = String(data: FileHandle.standardInput.readDataToEndOfFile(), encoding: .utf8), !q.isEmpty,
  q.utf16.count <= 64, q.trimmingCharacters(in: .whitespacesAndNewlines) == q,
  q.unicodeScalars.allSatisfy({
    CharacterSet.alphanumerics.union(.init(charactersIn: " -_.@+")).contains($0)
  })
else { fail("Expected a short single-line query") }
let media = yes(tab("MediaHub"), "AXSelected")
var origin = "Chats"
if media {
  let items = groups(split()[1]).flatMap(groups).flatMap(kids)
  let inputs = items.filter { text($0, "AXRole") == "AXTextField" }
  guard items.contains(where: { tag($0) == "Media" }),
    inputs.isEmpty
      || (inputs.count == 1 && text(inputs[0], "AXSubrole") == "AXSearchField"
        && attr(inputs[0], "AXValue") as? String == "")
  else { fail("Media input not empty or unrecognized") }
  origin = inputs.isEmpty ? "Media closed" : "Media open"
  action(tab("Chats"))
}
guard yes(tab("Chats"), "AXSelected"), !yes(tab("MediaHub"), "AXSelected") else {
  fail("Chats required")
}
let opened = closeBtn().isEmpty && results().isEmpty
if opened {
  guard empty(one(kids(header()).filter { id($0) == "TokenizedSearchBar_TextView" }, "ambiguous"))
  else { fail("not empty") }
  live()
  menu()
  for _ in 0..<15 {
    usleep(120000)
    if closeBtn().count == 1 && results().count == 1
      && focused().map(id) == "TokenizedSearchBar_TextView"
    {
      break
    }
  }
}
if !opened {
  for _ in 0..<10 {
    if closeBtn().count == 1 && results().count == 1 { break }
    usleep(100000)
  }
  let prior = field(readOnly: true)
  let mode = searchMode(attr(prior, "AXValue") as? String, q, empty(prior))
  if mode == "reuse" {
    usleep(180000)
    let check = field(readOnly: true)
    guard CFEqual(check, prior),
      (attr(check, "AXValue") as? String)?.utf8.elementsEqual(q.utf8) == true
    else { fail("query changed") }
    emit(
      [
        "origin": origin, "menu": false, "reused": true, "posted": false, "input_verified": true,
        "verified": false, "result": "inspect existing sidebar results separately",
      ] as [String: Any])
  }
  guard mode == "fresh" else {
    fail(mode == "occupied" ? "different existing query" : "unknown field state")
  }
  for _ in 0..<10 {
    live()
    if focused().map({ CFEqual($0, prior) }) == true { break }
    usleep(100000)
  }
}
let e = field()
func ready() -> Bool {
  let c = field()
  return CFEqual(e, c)
    && allowed(
      id(c), text(c, "AXRole"), text(c, "AXSubrole"), yes(tab("Chats"), "AXSelected"),
      kids(header()).contains { CFEqual($0, c) }, yes(c, "AXFocused"), empty(c))
}
guard ready() else { fail("field changed or not empty") }
let pair = [true, false].compactMap { down -> CGEvent? in
  guard let k = CGEvent(keyboardEventSource: nil, virtualKey: 0, keyDown: down) else { return nil }
  k.flags = []
  let u = Array(q.utf16)
  k.keyboardSetUnicodeString(stringLength: u.count, unicodeString: u)
  return k
}
guard pair.count == 2, ready() else { fail("input changed") }
live()
guard let f = focused(), CFEqual(f, e), app.isActive else { fail("lost focus") }
posted = true
pair.forEach { $0.postToPid(p) }
var matched = false
for _ in 0..<15 {
  usleep(150000)
  let b = field()
  guard CFEqual(e, b) else { fail("field replaced after input, do not repeat") }
  matched = (attr(b, "AXValue") as? String)?.utf8.elementsEqual(q.utf8) == true
  if matched {
    let rows = kids(one(results(), "results lost"))
    if rows.count == 1, text(rows[0], "AXRole") == "AXStaticText",
      text(rows[0], "AXDescription").trimmingCharacters(in: .controlCharacters) == "No results",
      CFEqual(field(), e), attr(e, "AXValue") as? String == q
    {
      emit(
        [
          "origin": origin, "menu": opened, "input_verified": true, "verified": true,
          "result": "No results",
        ] as [String: Any])
    }
  }
}
guard matched else { fail("query not confirmed, do not retry") }
emit(
  [
    "origin": origin, "menu": opened, "input_verified": true, "verified": false,
    "result": "inspect sidebar results separately; do not repeat",
  ] as [String: Any])
