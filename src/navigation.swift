import AppKit
import ApplicationServices
import Vision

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
if CGEventSource.keyState(.combinedSessionState, key: 53) { emit(["error": "Escape held"]) }
guard AXIsProcessTrusted() else { emit(["error": "Accessibility"]) }
guard
  let app = a.count == 2
    ? NSRunningApplication(processIdentifier: Int32(a[1])!)
    : NSWorkspace.shared.frontmostApplication
else { emit(["error": "No app"]) }
if a.count == 3 && a[1] == "status" {
  emit(
    [
      "app": app.localizedName ?? "", "pid": Int(app.processIdentifier),
      "bundle": app.bundleURL?.path ?? "",
    ] as [String: Any])
}
let p = app.processIdentifier
let ae = AXUIElementCreateApplication(p)
AXUIElementSetMessagingTimeout(ae, 1)
func fail(_ s: String) -> Never { emit(["error": s]) }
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
func nums(_ r: CGRect) -> [Int] { [r.minX, r.minY, r.width, r.height].map { Int($0.rounded()) } }
guard a.count == 10 || a.count == 4, Int32(a[1]) == p, app.isActive,
  let win = attr(ae, "AXFocusedWindow")
else { fail("Focus changed") }
let window = win as! AXUIElement
let role = text(window, "AXRole")
let focusOwner = focused().flatMap { attr($0, "AXWindow") }.map { CFEqual($0, window) } ?? false
let hasPos = attr(window, "AXPosition") != nil
let hasSize = attr(window, "AXSize") != nil
let diagnostic = "role=\(role) position=\(hasPos) size=\(hasSize) focusOwner=\(focusOwner)"
guard role == "AXWindow" else { fail("Unsupported focused role: " + diagnostic) }
guard let wr = box(window), wr.width > 0, wr.height > 0 else {
  fail("Missing AX geometry: " + diagnostic)
}
let windows =
  CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], 0) as? [[String: Any]]
  ?? []
let ids = windows.compactMap { r -> Int? in
  guard r["kCGWindowOwnerPID"] as? Int32 == p, let b = r["kCGWindowBounds"] as? NSDictionary,
    let rect = CGRect(dictionaryRepresentation: b), nums(rect) == nums(wr)
  else { return nil }
  return r["kCGWindowNumber"] as? Int
}
guard ids.count == 1 else { fail("No unique AX/CG window match") }
let title = text(window, "AXTitle")
if a.count == 4 && a[2] == "globalSearch" {
  guard Int(a[3]) == ids[0], let menu = attr(ae, "AXMenuBar") else {
    fail("Menu or window changed")
  }
  func kids(_ e: AXUIElement) -> [AXUIElement] { attr(e, "AXChildren") as? [AXUIElement] ?? [] }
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
  emit(["performed": "menu"])
}
if a.count == 4 && a[2] == "inspect" {
  var info: [String: Any] = [
    "rect": nums(wr), "id": ids[0], "label": title,
    "priorVisible": windows.contains { $0["kCGWindowNumber"] as? Int == Int(a[3]) },
  ]
  if let f = focused(), !secure(f), let fw = attr(f, "AXWindow"), CFEqual(fw, window),
    let fr = box(f)
  {
    info["role"] = text(f, "AXRole")
    var writable = DarwinBoolean(false)
    if text(f, "AXRole") == "AXTextField",
      AXUIElementIsAttributeSettable(f, "AXValue" as CFString, &writable) == .success,
      writable.boolValue, let value = attr(f, "AXValue") as? String, value.isEmpty
    {
      info["emptyField"] = nums(fr)
    }
  }
  emit(info)
}
guard a.count == 10, nums(wr) == a[2].split(separator: ",").compactMap({ Int($0) }), title == a[3],
  Int(a[9]) == ids[0]
else { fail("Window changed") }
guard ids.count == 1, let x = Double(a[4]), let y = Double(a[5]), wr.contains(CGPoint(x: x, y: y))
else { fail("Ambiguous window") }
let pt = CGPoint(x: x, y: y)
func check() {
  guard app.isActive, let f = attr(ae, "AXFocusedWindow"), CFEqual(f, window), box(window) == wr,
    !CGEventSource.keyState(.combinedSessionState, key: 53)
  else { fail("Focus changed") }
  var r: AXUIElement?
  guard
    AXUIElementCopyElementAtPosition(AXUIElementCreateSystemWide(), Float(pt.x), Float(pt.y), &r)
      == .success, let el = r, !secure(el), let ew = attr(el, "AXWindow"), CFEqual(ew, window),
    let rect = box(el), nums(rect) == a[7].split(separator: ",").compactMap({ Int($0) }),
    text(el, "AXRole") == a[6]
  else { fail("Hit does not match intended control") }
  guard ["AXGroup", "AXStaticText"].contains(a[6]) else { fail("Unsupported") }
  if a[6] == "AXGroup" {
    let children = attr(el, "AXChildren") as? [AXUIElement] ?? []
    let buttons = children.filter { text($0, "AXRole") == "AXButton" }
    guard buttons.count == 1,
      ["AXTitle", "AXDescription", "AXValue"].contains(where: { text(buttons[0], $0) == a[8] })
    else { fail("Row changed") }
  } else {
    guard ["AXTitle", "AXDescription", "AXValue"].contains(where: { text(el, $0) == a[8] }) else {
      fail("Label changed")
    }
  }
}
check()

for kind: CGEventType in [.leftMouseDown, .leftMouseUp] {
  guard
    let ev = CGEvent(
      mouseEventSource: nil, mouseType: kind, mouseCursorPosition: pt, mouseButton: .left)
  else { fail("No event") }
  ev.setIntegerValueField(.mouseEventClickState, value: 1)
  ev.post(tap: .cghidEventTap)
  usleep(40000)
}
emit(["id": ids[0], "performed": "click"] as [String: Any])
