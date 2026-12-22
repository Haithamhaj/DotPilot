import CryptoKit
import Carbon
import AppKit

// A missing system AX service is distinct from a contrary focus observation.
func focusRoute(_ status: AXError, _ same: Bool, _ hasValue: Bool) -> String? {
  if status == .success && hasValue && same { return "dual" }
  if !hasValue && [.cannotComplete, .attributeUnsupported, .noValue].contains(status) {
    return "app"
  }
  return nil
}

func sampleDelay(_ route: String?, _ duration: Int?) -> UInt32 {
  guard let route, ["dual", "app"].contains(route), let duration, duration > 0 else {
    return 120000
  }
  return duration < 2000 ? 60000 : 160000
}

func isEmptyResult(_ count: Int, _ role: String, _ noResults: Bool) -> Bool {
  count == 1 && role == "AXStaticText" && noResults
}

let clockStart = ProcessInfo.processInfo.systemUptime
func elapsed() -> Int { Int((ProcessInfo.processInfo.systemUptime - clockStart) * 1000) }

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
  guard focusRoute(.success, true, true) == "dual",
    focusRoute(.cannotComplete, false, false) == "app",
    focusRoute(.success, false, true) == nil,
    focusRoute(.cannotComplete, false, true) == nil,
    focusRoute(.apiDisabled, false, false) == nil,
    sampleDelay(nil, 100) == 120000, sampleDelay("dual", 1000) == 60000,
    sampleDelay("app", 3000) == 160000,
    isEmptyResult(1, "AXStaticText", true),
    !isEmptyResult(2, "AXHeading", true)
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
// Link a one-shot close to the same app, window geometry and exact search value.
func searchStamp(_ field: AXUIElement) -> String {
  guard let window = box(w), let rect = box(field),
    let query = attr(field, "AXValue") as? String, !query.isEmpty else { return "" }
  let input = String(p) + "|" + window.debugDescription + "|" + rect.debugDescription + "|" + query
  return Data(SHA256.hash(data: Data(input.utf8))).base64EncodedString()
}

if a.count == 2 && ["--close-owned", "--refresh-empty"].contains(a[1]) {
  let refresh = a[1] == "--refresh-empty"
  if refresh {
    live()
    guard yes(tab("Chats"), "AXSelected"), !IsSecureEventInputEnabled(),
      closeBtn().isEmpty, results().isEmpty,
      empty(one(kids(header()).filter { id($0) == "TokenizedSearchBar_TextView" }, "field"))
    else { fail("search already active") }
    menu()
    usleep(500000)
  }
  let expected = FileHandle.standardInput.readDataToEndOfFile()
  let current = field()
  let button = one(closeBtn(), "close unavailable")
  guard !IsSecureEventInputEnabled(),
    CFEqual(current, field()), CFEqual(button, one(closeBtn(), "close changed")),
    (refresh ? empty(current) : expected.count == 44 && Data(searchStamp(current).utf8) == expected) else { fail("search changed") }
  action(button)
  live()
  guard closeBtn().isEmpty, results().isEmpty, yes(tab("Chats"), "AXSelected"),
    empty(one(kids(header()).filter { id($0) == "TokenizedSearchBar_TextView" }, "search missing"))
  else { fail("close unverified") }
  emit(["closed": true])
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
let version = app.bundleURL.flatMap { Bundle(url: $0) }?
  .object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? ""
let env = ProcessInfo.processInfo.environment
let previous = env["DP_SEARCH_VERSION"] == version && !version.isEmpty
  ? env["DP_SEARCH_ROUTE"] : nil
let e = field()
func ready() -> Bool {
  let c = field()
  return CFEqual(e, c)
    && allowed(
      id(c), text(c, "AXRole"), text(c, "AXSubrole"), yes(tab("Chats"), "AXSelected"),
      kids(header()).contains { CFEqual($0, c) }, yes(c, "AXFocused"), empty(c))
}
let pair = [true, false].compactMap { down -> CGEvent? in
  guard let k = CGEvent(keyboardEventSource: nil, virtualKey: 0, keyDown: down) else { return nil }
  k.flags = []
  let u = Array(q.utf16)
  k.keyboardSetUnicodeString(stringLength: u.count, unicodeString: u)
  return k
}
guard pair.count == 2, ready() else { fail("input changed") }
func verifyFocus() -> (String, Int32) {
  guard !IsSecureEventInputEnabled(), AXIsProcessTrusted() else { fail("protected input") }
  let system = AXUIElementCreateSystemWide()
  var value: CFTypeRef?
  func readFocus() -> AXError {
    value = nil
    return AXUIElementCopyAttributeValue(system, "AXFocusedUIElement" as CFString, &value)
  }
  var status = readFocus()
  // A recent app-only success avoids a redundant retry, never the live probe.
  if status == .cannotComplete && value == nil && previous != "app" {
    usleep(30000)
    status = readFocus()
  }
  guard let route = focusRoute(status, value.map { CFEqual($0, e) } == true, value != nil)
  else { fail("system focus mismatch") }
  live()
  guard let f = focused(), CFEqual(f, e), yes(e, "AXFocused"), !secure(e), empty(e),
    !IsSecureEventInputEnabled(), app.isActive
  else { fail("lost focus") }
  return (route, status.rawValue)
}
let panel = one(results(), "results lost")
let initial = kids(panel)
let (route, status) = verifyFocus()
let beforeInput = elapsed()
posted = true
pair.forEach { $0.postToPid(p) }

func sameQuery() -> Bool {
  (attr(e, "AXValue") as? String)?.utf8.elementsEqual(q.utf8) == true
}
let interval = sampleDelay(previous, Int(env["DP_SEARCH_MS"] ?? ""))
var usedTiming = false
var snapshot: [AXUIElement]?
func sameRows(_ lhs: [AXUIElement], _ rhs: [AXUIElement]) -> Bool {
  lhs.elementsEqual(rhs, by: { CFEqual($0, $1) })
}
var inputAt: Int?
var priorEmpty = false
var layout = "unknown"
let deadline = beforeInput + 2400
repeat {
  if inputAt != nil && interval != 120000 { usedTiming = true }
  usleep(inputAt == nil ? 60000 : interval)
  live()
  guard focused().map({ CFEqual($0, e) }) == true else { fail("lost focus") }
  if !sameQuery() {
    if inputAt != nil { fail("query changed") }
    continue
  }
  if inputAt == nil { inputAt = elapsed() }
  let rows = kids(panel)
  let noResults = rows.count == 1 && isEmptyResult(
    rows.count, text(rows[0], "AXRole"), tag(rows[0]) == "No results")
  if noResults && priorEmpty { layout = "empty"; break }
  priorEmpty = noResults
  if let first = rows.first, text(first, "AXRole") == "AXHeading",
    rows.count > 1, text(rows[1], "AXRole") == "AXGroup",
    !sameRows(initial, rows) {
    if let snapshot, sameRows(snapshot, rows) {
      layout = "grouped"
      break
    }
    snapshot = rows
  } else {
    snapshot = nil
  }
} while elapsed() < deadline
guard let inputAt else { fail("query not confirmed, do not retry") }
guard CFEqual(field(), e), sameQuery() else { fail("query changed") }
let current = one(results(), "results lost")
let finalRows = kids(current)
let confirmed = layout == "empty" && CFEqual(current, panel) && finalRows.count == 1
  && isEmptyResult(finalRows.count, text(finalRows[0], "AXRole"), tag(finalRows[0]) == "No results")
let grouped = layout == "grouped" && CFEqual(current, panel)
  && snapshot.map { sameRows($0, finalRows) } == true
  && text(finalRows[0], "AXRole") == "AXHeading" && text(finalRows[1], "AXRole") == "AXGroup"
emit([
  "origin": origin, "menu": opened, "input_verified": true, "verified": confirmed,
  "result": confirmed ? "No results" : "inspect sidebar results separately; do not repeat",
  "_stamp": opened && sameQuery() ? searchStamp(e) : "",
  "layout": confirmed ? "empty" : (grouped ? "grouped" : "unknown"),
  "panel_changed": grouped, "sample_ms": interval / 1000,
  "focus_route": route, "system_status": status, "app_version": version,
  "memory_used": usedTiming || (previous == "app" && status == AXError.cannotComplete.rawValue),
  "prepare_ms": beforeInput, "input_ms": inputAt - beforeInput, "verify_ms": elapsed() - inputAt,
] as [String: Any])
