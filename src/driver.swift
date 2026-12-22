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
if a.count == 2 && a[1] == "inventory" {
  let ws = NSWorkspace.shared
  var urls = ws.runningApplications.filter { $0.activationPolicy == .regular }.compactMap {
    $0.bundleURL
  }
  if let finder = ws.urlForApplication(withBundleIdentifier: "com.apple.finder"),
    finder.path == "/System/Library/CoreServices/Finder.app"
  {
    urls.append(finder)
  }
  emit(["paths": urls.map { $0.path }])
}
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
      "bundle": app.bundleURL?.path ?? "", "bundle_id": app.bundleIdentifier ?? "",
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
func frontWindow() -> (Int, CGRect) {
  let windows =
    CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], 0)
    as? [[String: Any]] ?? []
  for row in windows
  where row["kCGWindowOwnerPID"] as? Int32 == p && row["kCGWindowLayer"] as? Int == 0 {
    if let b = row["kCGWindowBounds"] as? NSDictionary, let r = CGRect(dictionaryRepresentation: b),
      let id = row["kCGWindowNumber"] as? Int, r.width > 5, r.height > 5
    {
      return (id, r)
    }
  }
  fail("No visible front window")
}
func active(_ id: Int) {
  guard app.isActive, frontWindow().0 == id, !CGEventSource.keyState(.combinedSessionState, key: 53)
  else { fail("Window changed or Escape") }
}
func point(_ x: String, _ y: String, _ frame: CGRect) -> CGPoint {
  guard let u = Double(x), let v = Double(y), u >= 0, v >= 0, u < frame.width, v < frame.height
  else { fail("Outside window") }
  return CGPoint(x: frame.minX + u, y: frame.minY + v)
}
func hit(_ pt: CGPoint) {
  var ref: AXUIElement?
  guard
    AXUIElementCopyElementAtPosition(AXUIElementCreateSystemWide(), Float(pt.x), Float(pt.y), &ref)
      == .success, let item = ref
  else { fail("No visible target") }
  var other: pid_t = 0
  AXUIElementGetPid(item, &other)
  guard other == p, !secure(item) else { fail("Obscured or secure target") }
}
func sendKey(_ code: CGKeyCode, _ flags: CGEventFlags, _ chars: [UniChar] = []) {
  for down in [true, false] {
    let e = CGEvent(keyboardEventSource: nil, virtualKey: code, keyDown: down)!
    e.flags = flags
    if !chars.isEmpty {
      e.keyboardSetUnicodeString(stringLength: chars.count, unicodeString: chars)
    }
    if chars.isEmpty {
      e.post(tap: .cghidEventTap)
      usleep(40000)
    } else {
      e.postToPid(p)
    }
  }
}
func typeString(_ value: String, _ id: Int) {
  guard let field = focused(), !secure(field),
    ["AXTextField", "AXTextArea", "AXComboBox", "AXSearchField"].contains(text(field, "AXRole"))
  else { fail("Focus an editable nonsecure field first") }
  var batch = [UniChar]()
  func flush() {
    if batch.isEmpty { return }
    active(id)
    guard let f = focused(), CFEqual(f, field), !secure(f) else { fail("Field changed") }
    sendKey(0, [], batch)
    batch = []
    usleep(32000)
  }
  for c in value {
    let u = Array(String(c).utf16)
    if batch.count + u.count > 18 { flush() }
    batch += u
  }
  flush()
}
func runNative() {
  let op = a[2]
  if op == "windows" {
    emit([
      "apps": NSWorkspace.shared.runningApplications.filter { $0.activationPolicy == .regular }
        .compactMap { $0.localizedName }
    ])
  }
  if op == "ocr" {
    let u = URL(fileURLWithPath: a[3])
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    let langs = (try? req.supportedRecognitionLanguages()) ?? []
    req.recognitionLanguages = ["ar-SA", "en-US"].filter { langs.contains($0) }
    req.automaticallyDetectsLanguage = true
    do { try VNImageRequestHandler(url: u).perform([req]) } catch { fail("OCR failed") }
    let lines: [[Any]] = (req.results ?? []).prefix(120).compactMap { ob in
      guard let candidate = ob.topCandidates(1).first else { return nil }
      let r = ob.boundingBox
      return [candidate.string, Double(r.midX), 1.0 - Double(r.midY), Double(candidate.confidence)]
    }
    emit(["lines": lines, "languages": req.recognitionLanguages] as [String: Any])
  }
  let (id, frame) = frontWindow()
  if op == "frame" {
    var info: [String: Any] = [
      "id": id, "rect": nums(frame), "pid": Int(p), "app": app.localizedName ?? "",
    ]
    if let f = focused() { info["focus"] = secure(f) ? "Secure" : text(f, "AXRole") }
    emit(info)
  }
  guard a.count >= 4, Int(a[3]) == id else { fail("Stale window") }
  active(id)
  if let f = focused(), secure(f) { fail("Protected field") }
  if op == "panes" || op == "raise" {
    let all = attr(ae, "AXWindows") as? [AXUIElement] ?? []
    if op == "panes" {
      emit([
        "windows": all.enumerated().map {
          [
            "index": $0.offset, "title": text($0.element, "AXTitle"),
            "rect": box($0.element).map(nums) ?? [],
          ] as [String: Any]
        }
      ])
    }
    guard let k = Int(a[4]), all.indices.contains(k), text(all[k], "AXTitle") == a[5] else {
      fail("Window changed")
    }
    guard AXUIElementPerformAction(all[k], "AXRaise" as CFString) == .success else {
      fail("Cannot raise")
    }
    emit(["raised": k])
  }
  if op == "key" && a[4] == "cmd+a", let f = focused(),
    ["AXTextArea", "AXTextField"].contains(text(f, "AXRole"))
  {
    var range = CFRange(location: 0, length: text(f, "AXValue").utf16.count)
    if let v = AXValueCreate(.cfRange, &range),
      AXUIElementSetAttributeValue(f, "AXSelectedTextRange" as CFString, v) == .success
    {
      emit(["selected": range.length])
    }
  }
  if op == "key" && ["cmd+c", "cmd+v", "cmd+x", "cmd+z", "cmd+shift+z"].contains(a[4]),
    let f = focused(), ["AXTextArea", "AXTextField"].contains(text(f, "AXRole"))
  {
    let action = [
      "cmd+c": "AXCopy", "cmd+v": "AXPaste", "cmd+x": "AXCut", "cmd+z": "AXUndo",
      "cmd+shift+z": "AXRedo",
    ][a[4]]!
    if AXUIElementPerformAction(f, action as CFString) == .success { emit(["performed": action]) }
  }

  if op == "document" {
    guard app.bundleIdentifier == "com.apple.TextEdit",
      app.bundleURL?.path == "/System/Applications/TextEdit.app",
      let field = focused(), text(field, "AXRole") == "AXTextArea", !secure(field),
      let win = attr(ae, "AXFocusedWindow"), let owner = attr(field, "AXWindow"),
      CFEqual(win, owner),
      attr(win as! AXUIElement, "AXDocument") == nil,
      (attr(field, "AXValue") as? String) == "",
      let value = String(data: FileHandle.standardInput.readDataToEndOfFile(), encoding: .utf8),
      !value.isEmpty, value.utf16.count <= 12000
    else { fail("Expected empty unsaved document") }
    active(id)
    guard let current = focused(), CFEqual(current, field),
      attr(current, "AXValue") as? String == "",
      AXUIElementSetAttributeValue(current, "AXValue" as CFString, value as CFString) == .success
    else { fail("Document changed or not writable") }
    active(id)
    guard let check = focused(), CFEqual(check, field),
      text(check, "AXValue").utf8.elementsEqual(value.utf8)
    else { fail("Uncertain document write. Inspect before retry") }
    emit(["verified": true, "saved": false])
  }
  if op == "type" {
    guard let s = String(data: FileHandle.standardInput.readDataToEndOfFile(), encoding: .utf8)
    else { fail("Invalid text") }
    typeString(s, id)
  } else if op == "key" {
    let parts = a[4].lowercased().split(separator: "+").map(String.init)
    let keys: [String: CGKeyCode] = [
      "a": 0, "c": 8, "v": 9, "x": 7, "z": 6, "f": 3, "g": 5, "l": 37, "n": 45, "t": 17, "r": 15,
      "s": 1, "b": 11, "i": 34, "u": 32, "k": 40, "p": 35, "o": 31, "w": 13, "tab": 48,
      "escape": 53, "space": 49, "return": 36, "left": 123, "right": 124, "down": 125, "up": 126,
      "delete": 51, "home": 115, "end": 119, "pageup": 116, "pagedown": 121, "minus": 27,
      "equal": 24, "0": 29,
    ]
    guard let code = keys[parts.last ?? ""] else { fail("Unknown key") }
    var flags = CGEventFlags()
    for m in parts.dropLast() {
      switch m {
      case "cmd": flags.insert(.maskCommand)
      case "shift": flags.insert(.maskShift)
      case "alt": flags.insert(.maskAlternate)
      case "ctrl": flags.insert(.maskControl)
      default: fail("Modifier")
      }
    }
    sendKey(code, flags)
  } else if op == "wheel" {
    let x = point(a[4], a[5], frame)
    tryMove(x)
    let e = CGEvent(
      scrollWheelEvent2Source: nil, units: .pixel, wheelCount: 2, wheel1: Int32(a[6])!,
      wheel2: Int32(a[7])!, wheel3: 0)!
    e.location = x
    e.post(tap: .cghidEventTap)
  } else if ["mark", "arrow", "box", "note"].contains(op) {
    let x = point(a[4], a[5], frame)
    let ns = NSApplication.shared
    ns.setActivationPolicy(.accessory)
    let h = NSScreen.screens[0].frame.height
    let r = NSRect(x: frame.minX, y: h - frame.maxY, width: frame.width, height: frame.height)
    let panel = NSPanel(
      contentRect: r, styleMask: [.borderless, .nonactivatingPanel], backing: .buffered,
      defer: false)
    panel.isOpaque = false
    panel.backgroundColor = .clear
    panel.ignoresMouseEvents = true
    panel.level = .floating
    panel.hasShadow = false
    let v = NSView(frame: NSRect(origin: .zero, size: r.size))
    v.wantsLayer = true
    func localPoint(_ t: CGPoint) -> CGPoint { CGPoint(x: t.x - frame.minX, y: frame.maxY - t.y) }
    let start = localPoint(x)
    let path = CGMutablePath()
    if op == "mark" {
      path.addEllipse(in: CGRect(x: start.x - 25, y: start.y - 25, width: 50, height: 50))
    }
    if op == "box" || op == "arrow" {
      let end = localPoint(point(a[6], a[7], frame))
      if op == "box" {
        path.addRoundedRect(
          in: CGRect(
            x: min(start.x, end.x), y: min(start.y, end.y), width: abs(end.x - start.x),
            height: abs(end.y - start.y)), cornerWidth: 8, cornerHeight: 8)
      } else {
        path.move(to: start)
        path.addLine(to: end)
        let angle = atan2(end.y - start.y, end.x - start.x)
        for delta: CGFloat in [-0.47, 0.47] {
          path.move(to: end)
          path.addLine(
            to: CGPoint(x: end.x - 22 * cos(angle + delta), y: end.y - 22 * sin(angle + delta)))
        }
      }
    }
    if op == "note" {
      let s = String(data: FileHandle.standardInput.readDataToEndOfFile(), encoding: .utf8) ?? ""
      let label = NSTextField(labelWithString: "  " + String(s.prefix(85)) + "  ")
      label.font = .boldSystemFont(ofSize: 17)
      label.textColor = .white
      label.backgroundColor = .black
      label.drawsBackground = true
      label.sizeToFit()
      let size = label.frame.size
      label.frame = NSRect(
        x: max(0, min(start.x, r.width - size.width)),
        y: max(0, min(start.y, r.height - size.height - 10)), width: min(r.width, size.width),
        height: size.height + 8)
      v.addSubview(label)
    } else {
      for line: CGFloat in [8, 4] {
        let shape = CAShapeLayer()
        shape.path = path
        shape.strokeColor =
          (line == 8 ? NSColor.black.withAlphaComponent(0.7) : NSColor.systemOrange).cgColor
        shape.lineWidth = line
        shape.lineCap = .round
        shape.lineJoin = .round
        shape.fillColor = nil
        v.layer?.addSublayer(shape)
      }
    }
    panel.contentView = v
    panel.orderFrontRegardless()
    let end = Date().addingTimeInterval(3)
    while Date() < end && app.isActive && !CGEventSource.keyState(.combinedSessionState, key: 53) {
      RunLoop.current.run(until: Date().addingTimeInterval(0.08))
    }
    panel.orderOut(nil)

  } else {
    let x = point(a[4], a[5], frame)
    tryMove(x)
    if op == "drag" {
      let y = point(a[6], a[7], frame)
      hit(y)
      active(id)
      mouse(.leftMouseDown, x)
      var curr = x
      for k in 1...24 {
        if !app.isActive || CGEventSource.keyState(.combinedSessionState, key: 53) {
          mouse(.leftMouseUp, curr)
          fail("Interrupted")
        }
        let f = CGFloat(k) / 24
        curr = CGPoint(x: x.x + (y.x - x.x) * f, y: x.y + (y.y - x.y) * f)
        mouse(.leftMouseDragged, curr)
        usleep(16000)
      }
      mouse(.leftMouseUp, curr)
    } else if op != "move" {
      let right = op == "right"
      for i in 1...(op == "double" ? 2 : 1) {
        active(id)
        hit(x)
        mouse(right ? .rightMouseDown : .leftMouseDown, x, i)
        mouse(right ? .rightMouseUp : .leftMouseUp, x, i)
        usleep(45000)
      }
    }
  }
  emit(["performed": op])
}
func mouse(_ kind: CGEventType, _ pt: CGPoint, _ count: Int = 1) {
  let b: CGMouseButton = (kind == .rightMouseDown || kind == .rightMouseUp) ? .right : .left
  let e = CGEvent(mouseEventSource: nil, mouseType: kind, mouseCursorPosition: pt, mouseButton: b)!
  e.setIntegerValueField(.mouseEventClickState, value: Int64(count))
  e.post(tap: .cghidEventTap)
}
func tryMove(_ pt: CGPoint) {
  hit(pt)
  mouse(.mouseMoved, pt)
  usleep(85000)
}
if a.count >= 3 && a[1] == "native" { runNative() }

guard let win = attr(ae, "AXFocusedWindow") ?? (attr(ae, "AXWindows") as? [AXUIElement])?.first
else { emit(["app": app.localizedName ?? "", "bundle_id": app.bundleIdentifier ?? "", "pid": p, "nodes": []] as [String: Any]) }
var nodes = [[String: Any]]()
var refs = [AXUIElement]()
var visits = 0
func walk(_ e: AXUIElement, _ depth: Int, _ parent: Int) {
  if depth > 18 || visits > 450 || nodes.count > 135 { return }
  visits += 1
  let role = String(text(e, "AXRole").dropFirst(2))
  let sub = text(e, "AXSubrole")
  if secure(e) || sub.contains("Secure")
    || ["CloseButton", "MinimizeButton", "ZoomButton"].contains(String(sub.dropFirst(2)))
  {
    return
  }
  let kids =
    (attr(e, "AXVisibleChildren") as? [AXUIElement]).flatMap { $0.isEmpty ? nil : $0 } ?? attr(
      e, "AXChildren") as? [AXUIElement] ?? []
  var bits = [String]()
  for k in ["AXTitle", "AXDescription", "AXPlaceholderValue", "AXHelp", "AXValue"] {
    let v = String(text(e, k).prefix(130))
    if !v.isEmpty && !bits.contains(v) { bits.append(v) }
  }
  var actions: CFArray?
  AXUIElementCopyActionNames(e, &actions)
  let acts = actions as? [String] ?? []
  var par = parent
  if !bits.isEmpty || acts.contains("AXPress")
    || ["TextField", "TextArea", "Row", "Cell", "Slider", "ScrollArea", "MenuButton"].contains(role)
  {
    par = refs.count
    var rec: [String: Any] = [
      "id": par, "role": role, "label": String(bits.joined(separator: " ").prefix(170)),
      "parent": parent,
    ]
    if app.bundleIdentifier == "com.apple.MobileSMS"
      && !["TextField", "TextArea", "ComboBox"].contains(role)
    {
      for key in ["AXDate", "AXValue"] {
        if let date = attr(e, key) as? Date {
          rec["dateEpoch"] = date.timeIntervalSince1970
          break
        }
      }
      // Accept an attached timestamp only when the whole attribute is a date label.
      for key in ["AXHelp", "AXTitle", "AXDescription", "AXValue"] {
        let stamp = text(e, key).trimmingCharacters(in: .whitespacesAndNewlines)
        if !stamp.isEmpty && stamp.count <= 64
          && stamp.range(
            of:
              #"^(?:Today|Yesterday|اليوم|أمس|امس|[0-9]{4}-[0-9]{2}-[0-9]{2})(?:(?:,? (?:at )?|، )(?:[0-9٠-٩]{1,2}:[0-9٠-٩]{2})(?:\s?[AP]M|\s?[صم])?)?$"#,
            options: [.regularExpression, .caseInsensitive]) != nil
        {
          rec["dateLabel"] = stamp
          break
        }
      }
    }
    if let r = box(e) { rec["rect"] = nums(r) }
    if attr(e, "AXFocused") as? Bool == true { rec["focused"] = true }
    if let u = attr(e, "AXURL") as? URL, ["https", "http"].contains(u.scheme ?? "") {
      rec["url"] = String(u.absoluteString.prefix(500))
    }
    if role == "Slider" { rec["level"] = attr(e, "AXValue") as? Double ?? -1 }
    if acts.contains("AXPress") {
      rec["press"] = true
      if let enabled = attr(e, "AXEnabled") as? Bool { rec["enabled"] = enabled }
    }
    if attr(e, "AXSelected") as? Bool == true
      || (role == "RadioButton" && (attr(e, "AXValue") as? NSNumber)?.intValue == 1)
    {
      rec["selected"] = true
    }
    if sub.contains("Search") { rec["search"] = true }
    if ["TextField", "TextArea", "ComboBox"].contains(role) {
      rec["content"] = String(text(e, "AXValue").prefix(12001))
    }
    if role == "TextField" { rec["value"] = text(e, "AXValue") }
    refs.append(e)
    nodes.append(rec)
  }
  for child in kids.prefix(55) { walk(child, depth + 1, par) }
}
walk(win as! AXUIElement, 0, -1)
// Resolve a draft editor in this snapshot. Never accept caller-supplied click coordinates.
if a.count == 3 && a[1] == "focus-composer" {
  struct Editor: Decodable {
    let pid, id, parent, window: Int
    let rect: [Int]
    let title: String
  }
  guard app.bundleIdentifier == "net.whatsapp.WhatsApp",
    let expected = try? JSONDecoder().decode(Editor.self, from: FileHandle.standardInput.readDataToEndOfFile()),
    expected.pid == Int(p), expected.window == Int(a[2]), refs.indices.contains(expected.id)
  else { fail("Composer context changed") }
  let editor = refs[expected.id]
  let siblings = nodes.filter { ($0["parent"] as? Int) == expected.parent }
  guard nodes[expected.id]["parent"] as? Int == expected.parent,
    siblings.filter({ $0["role"] as? String == "Button" && $0["label"] as? String == expected.title }).count == 1,
    let rect = box(editor), nums(rect) == expected.rect, !rect.isEmpty
  else { fail("Composer identity changed") }
  let center = CGPoint(x: rect.midX, y: rect.midY)
  func checkEditor() {
    active(expected.window)
    guard let current = attr(ae, "AXFocusedWindow"), CFEqual(current, win),
      let owner = attr(editor, "AXWindow"), CFEqual(owner, current),
      let focus = focused(), text(focus, "AXRole") == "AXGroup", !secure(focus),
      text(editor, "AXRole") == "AXTextArea", !secure(editor),
      !text(editor, "AXSubrole").contains("Search"), box(editor) == rect,
      (attr(editor, "AXValue") as? String == "" || attr(editor, "AXNumberOfCharacters") as? Int == 0)
    else { fail("Composer changed before click") }
    var target: AXUIElement?
    guard AXUIElementCopyElementAtPosition(AXUIElementCreateSystemWide(),
      Float(center.x), Float(center.y), &target) == .success,
      let target, CFEqual(target, editor) else { fail("Composer obscured") }
  }
  checkEditor()
  tryMove(center)
  checkEditor()
  mouse(.leftMouseDown, center)
  mouse(.leftMouseUp, center)
  emit(["clicked": true])
}
if a.count == 3 && a[1] == "dismiss" {
  guard app.isActive, Int32(a[2]) == p else { emit(["error": "changed"]) }
  let w = win as! AXUIElement
  let r = AXUIElementPerformAction(w, "AXCancel" as CFString)
  emit(["status": r.rawValue])
}
if a.count > 2 {
  guard Int32(a[1]) == p, let i = Int(a[2]), refs.indices.contains(i),
    nodes[i]["label"] as? String == a[3], nodes[i]["role"] as? String == a[4], app.isActive
  else { emit(["error": "changed"]) }
  let e = refs[i]
  var code = AXError.failure
  if a[5] == "focus" {
    code = AXUIElementSetAttributeValue(e, "AXFocused" as CFString, kCFBooleanTrue)
  } else if a[5] == "scroll" && a.count == 7 && ["down", "up"].contains(a[6]) {
    code = AXUIElementPerformAction(
      e, (a[6] == "down" ? "AXScrollDownByPage" : "AXScrollUpByPage") as CFString)
  } else if a[5] == "search" && a[4] == "TextField" && a.count == 7 {
    _ = AXUIElementSetAttributeValue(e, "AXFocused" as CFString, kCFBooleanTrue)
    code = AXUIElementSetAttributeValue(e, "AXValue" as CFString, a[6] as CFString)
  } else if a[5] == "press" {
    code = AXUIElementPerformAction(e, "AXPress" as CFString)
  } else if a[5] == "select" {
    code = AXUIElementSetAttributeValue(e, "AXSelected" as CFString, kCFBooleanTrue)
  }
  emit(["status": code.rawValue])
}
emit(["app": app.localizedName ?? "", "bundle_id": app.bundleIdentifier ?? "", "pid": p, "nodes": nodes] as [String: Any])
