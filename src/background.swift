import AppKit
import ApplicationServices

let ws = NSWorkspace.shared
func emit(_ data: [String: Any]) -> Never {
  print(String(data: try! JSONSerialization.data(withJSONObject: data), encoding: .utf8)!)
  exit(data["error"] == nil ? 0 : 1)
}
func stop(_ why: String) -> Never { emit(["error": why]) }
func attr(_ node: AXUIElement, _ key: String) -> AnyObject? {
  var v: CFTypeRef?
  guard AXUIElementCopyAttributeValue(node, key as CFString, &v) == .success else { return nil }
  return v
}
func str(_ n: AXUIElement, _ k: String) -> String { attr(n, k) as? String ?? "" }
func front() -> pid_t { ws.frontmostApplication?.processIdentifier ?? -1 }
func point() -> CGPoint { CGEvent(source: nil)?.location ?? .zero }
struct MatchFailure: Error {
  let reason: String
  let index: Int
}

func resolve(_ labels: [String], names: [[String]]) throws -> [Int] {
  try labels.enumerated().map { offset, label in
    let hits = names.indices.filter { names[$0].contains(label) }
    guard hits.count == 1 else {
      throw MatchFailure(
        reason: hits.isEmpty ? "Label not found" : "Ambiguous label", index: offset)
    }
    return hits[0]
  }
}
func selection(_ role: String, _ value: NSNumber?) -> Bool? {
  guard ["AXRadioButton", "AXCheckBox"].contains(role), let value = value,
    value == 0 || value == 1
  else { return nil }
  return value.boolValue
}
func enabled(_ node: AXUIElement) -> Bool? {
  guard let raw = attr(node, "AXEnabled"), CFGetTypeID(raw) == CFBooleanGetTypeID() else {
    return nil
  }
  return raw as? Bool
}

func checkResult(_ role: String, _ value: NSNumber?, _ first: Bool? = nil, _ last: Bool? = nil) -> [String: Any] {
  var row: [String: Any] = ["role": role]
  if let selected = selection(role, value) { row["selected"] = selected }
  if let first, first == last { row["enabled"] = first }
  return row
}
func singleReport(_ role: String, _ value: NSNumber?, _ first: Bool?, _ last: Bool?, _ sameMouse: Bool) -> [String: Any] {
  var row = checkResult(role, value, first, last)
  row["verified"] = true
  row["scope"] = "background_label_only"
  row["sameMouse"] = sameMouse
  return row
}
func expired(_ elapsed: TimeInterval) -> Bool { elapsed >= 5 }
func validLabels(_ labels: [String]) -> Bool {
  (1...16).contains(labels.count) && Set(labels).count == labels.count
    && labels.allSatisfy {
      !$0.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty && $0.count <= 95
    }
}
func selfTest() {
  let names = [["Export", "Export"], ["Include notes"], ["Previous"], ["Previous"]]
  guard (try? resolve(["Include notes", "Export"], names: names)) == [1, 0],
    singleReport("AXButton", nil, true, true, true)["enabled"] as? Bool == true,
    singleReport("AXButton", nil, false, false, true)["enabled"] as? Bool == false,
    singleReport("AXButton", nil, false, true, true)["enabled"] == nil,
    singleReport("AXButton", nil, nil, nil, true)["enabled"] == nil,
    validLabels(["A", "B"]), !validLabels(["A", "A"]),
    !validLabels(Array(repeating: "A", count: 17)),
    checkResult("AXButton", nil, true, true)["enabled"] as? Bool == true,
    checkResult("AXButton", nil, false, false)["enabled"] as? Bool == false,
    checkResult("AXButton", nil, true, false)["enabled"] == nil,
    checkResult("AXButton", nil, nil, true)["enabled"] == nil,
    checkResult("AXRadioButton", 1)["selected"] as? Bool == true,
    checkResult("AXCheckBox", 0)["selected"] as? Bool == false,
    checkResult("AXCheckBox", 1)["selected"] as? Bool == true,
    checkResult("AXCheckBox", 2)["selected"] == nil,
    selection("AXButton", 1) == nil, selection("AXRadioButton", nil) == nil,
    !expired(4.99), expired(5), expired(6)
  else { stop("Invalid check result") }
  for (label, reason) in [("Missing", "Label not found"), ("Previous", "Ambiguous label")] {
    do {
      _ = try resolve(["Export", label], names: names)
      stop("Unexpected match")
    } catch let e as MatchFailure where e.reason == reason && e.index == 1 { continue } catch {
      stop("Wrong failure")
    }
  }
  emit(["verified": true, "scope": "synthetic"])
}
if CommandLine.arguments.dropFirst().elementsEqual(["--self-test"]) { selfTest() }
guard AXIsProcessTrusted() else { stop("Accessibility unavailable") }
let args = CommandLine.arguments
guard args.count == 3 || (args.count == 4 && ["clock-tab", "checks"].contains(args[3])) else {
  stop("Expected app path and label")
}
let expected = URL(fileURLWithPath: args[1]).resolvingSymlinksInPath()
let running = ws.runningApplications.filter {
  $0.bundleURL?.resolvingSymlinksInPath().path == expected.path
}
guard running.count == 1, let target = running.first else { stop("Expected one running app") }
let pid = target.processIdentifier
let original = front()
let mouse = point()
guard original > 0, ws.frontmostApplication?.bundleIdentifier != "com.apple.loginwindow" else {
  stop("Session unavailable")
}
guard pid != original else { stop("Expected background application") }
let ax = AXUIElementCreateApplication(pid)
AXUIElementSetMessagingTimeout(ax, 0.5)
guard let windows = attr(ax, "AXWindows") as? [AXUIElement], windows.count == 1,
  let win = windows.first
else { stop("Expected a single window") }
let started = ProcessInfo.processInfo.systemUptime
func guardState() {
  if front() != original || target.isTerminated
    || CGEventSource.keyState(.combinedSessionState, key: 53)
  {
    stop("Stopped: focus or application changed")
  }
  if expired(ProcessInfo.processInfo.systemUptime - started) { stop("Inspection timed out") }
}
func nodes() -> [AXUIElement] {
  guardState()
  guard let windows = attr(ax, "AXWindows") as? [AXUIElement], windows.count == 1,
    CFEqual(windows[0], win)
  else { stop("Window changed") }
  var all = [win]
  var i = 0
  while i < all.count {
    if i % 12 == 0 { guardState() }
    let el = all[i]
    i += 1
    var owner: pid_t = 0
    guard AXUIElementGetPid(el, &owner) == .success, owner == pid else { stop("Unexpected owner") }
    let role = str(el, "AXRole")
    if ["AXTextArea", "AXTextField", "AXWebArea"].contains(role)
      || str(el, "AXSubrole") == "AXSecureTextField"
    {
      continue
    }
    all += attr(el, "AXChildren") as? [AXUIElement] ?? []
    if all.count > 600 { stop("Inspection limit") }
  }
  guardState()
  return all
}
func lookup(_ labels: [String]) -> [AXUIElement] {
  let controls = nodes().filter {
    ["AXButton", "AXRadioButton", "AXTab", "AXCheckBox"].contains(str($0, "AXRole"))
  }
  var names = [[String]]()
  for (index, el) in controls.enumerated() {
    if index % 12 == 0 { guardState() }
    names.append([str(el, "AXTitle"), str(el, "AXDescription")])
  }
  guardState()
  do { return try resolve(labels, names: names).map { controls[$0] } } catch let error
    as MatchFailure
  { emit(["error": error.reason, "index": error.index]) } catch { stop("Invalid checks") }
}
let grouped = args.count == 4 && args[3] == "checks"
let labels: [String]
if grouped {
  guard let list = try? JSONDecoder().decode([String].self, from: Data(args[2].utf8)),
    validLabels(list)
  else { stop("Invalid checks") }
  labels = list
} else {
  labels = [args[2]]
}
let initial = lookup(labels)
let initialEnabled = initial.map(enabled)
usleep(120000)
let confirmed = lookup(labels)
for i in initial.indices where !CFEqual(initial[i], confirmed[i]) {
  emit(["error": "Target changed", "index": i])
}
guardState()
if grouped {
  let results = confirmed.enumerated().map { i, el in
    checkResult(str(el, "AXRole"), attr(el, "AXValue") as? NSNumber, initialEnabled[i], enabled(el))
  }
  guardState()
  emit(["verified": true, "owner": original, "checks": results])
}
let x = initial[0]
guardState()
let value = attr(x, "AXValue") as? NSNumber
var report = singleReport(
  str(x, "AXRole"), value, initialEnabled[0], enabled(confirmed[0]), point() == mouse)
if args.count == 4 {
  guard expected.path == "/System/Applications/Clock.app",
    target.bundleIdentifier == "com.apple.clock",
    ["World Clock", "Stopwatch"].contains(args[2]), str(x, "AXRole") == "AXRadioButton",
    let v = value
  else { stop("Unsupported background tab") }
  report["scope"] = "clock_tab"
  report["performed"] = false
  if !v.boolValue {
    guardState()
    guard point() == mouse && !CGEventSource.buttonState(.combinedSessionState, button: .left)
    else { stop("Input changed") }
    let code = AXUIElementPerformAction(x, "AXPress" as CFString)
    guard code == .success else { stop("Tab not confirmed. Inspect before retry") }
    usleep(350000)
    guardState()
    let y = lookup(labels)[0]
    guard str(y, "AXRole") == "AXRadioButton", (attr(y, "AXValue") as? NSNumber)?.boolValue == true
    else { stop("Selection unconfirmed. Do not replay") }
    report["performed"] = true
    report["selected"] = true
  }
}
guardState()
report["sameMouse"] = point() == mouse
report["elapsed_ms"] = Int((ProcessInfo.processInfo.systemUptime - started) * 1000)
emit(report)
