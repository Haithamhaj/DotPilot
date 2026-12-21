import AppKit
import ApplicationServices
import ScreenCaptureKit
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
guard a.count >= 3, Int32(a[1]) == p, app.isActive else { fail("App changed") }
if let f = focused(), secure(f) { fail("Protected input") }
typealias Win = (Int, CGRect, Int32)
func visible() -> [Win] {
  let items =
    CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], 0)
    as? [[String: Any]] ?? []
  return items.compactMap { r in
    guard let owner = r["kCGWindowOwnerPID"] as? Int32, let id = r["kCGWindowNumber"] as? Int,
      let b = r["kCGWindowBounds"] as? NSDictionary, let rect = CGRect(dictionaryRepresentation: b),
      rect.width > 1, rect.height > 1, (r["kCGWindowAlpha"] as? Double ?? 1) > 0
    else { return nil }
    return (id, rect, owner)
  }
}
func current() -> Win {
  guard app.isActive,
    let w = visible().first(where: { $0.2 == p && $0.1.width >= 60 && $0.1.height >= 40 })
  else { fail("No visible window") }
  return w
}
let (id, r, _) = current()
if a[2] == "view" { emit(["id": id, "pid": Int(p), "rect": nums(r)] as [String: Any]) }
if a[2] == "capture" {
  guard a.count == 6, Int(a[3]) == id,
    nums(r) == a[4].split(separator: ",").compactMap({ Int($0) }), CGPreflightScreenCaptureAccess()
  else { fail("Capture unavailable or window changed") }
  SCShareableContent.getExcludingDesktopWindows(true, onScreenWindowsOnly: true) { content, error in
    guard
      let target = content?.windows.first(where: {
        $0.windowID == CGWindowID(id) && $0.owningApplication?.processID == p
      }), nums(target.frame) == nums(r)
    else { fail("Cannot match exact capture window") }
    let filter = SCContentFilter(desktopIndependentWindow: target)
    let config = SCStreamConfiguration()
    config.includeChildWindows = false
    config.ignoreShadowsSingleWindow = true
    config.showsCursor = false
    let scale = Double(filter.pointPixelScale)
    guard scale > 0, abs(filter.contentRect.width - r.width) < 1,
      abs(filter.contentRect.height - r.height) < 1
    else { fail("Window capture geometry mismatch") }
    config.width = Int((r.width * scale).rounded())
    config.height = Int((r.height * scale).rounded())
    SCScreenshotManager.captureImage(contentFilter: filter, configuration: config) { image, error in
      guard let img = image, img.width == config.width, img.height == config.height,
        let dest = CGImageDestinationCreateWithURL(
          URL(fileURLWithPath: a[5]) as CFURL, "public.png" as CFString, 1, nil)
      else { fail("Capture dimensions not verified") }
      CGImageDestinationAddImage(dest, img, nil)
      guard CGImageDestinationFinalize(dest) else { fail("PNG failed") }
      emit(["id": id, "pixels": [img.width, img.height], "scale": scale] as [String: Any])
    }
  }
  dispatchMain()
}

guard a.count == 9, a[2] == "navigate", Int(a[3]) == id,
  nums(r) == a[4].split(separator: ",").compactMap({ Int($0) }), let x = Int(a[5]),
  let y = Int(a[6]), x >= 0, y >= 0, x < Int(r.width), y < Int(r.height)
else { fail("Stale window or invalid point") }
let pt = CGPoint(x: r.minX + CGFloat(x), y: r.minY + CGFloat(y))
func patch(_ file: String) -> Data {
  guard let src = CGImageSourceCreateWithURL(URL(fileURLWithPath: file) as CFURL, nil),
    let im = CGImageSourceCreateImageAtIndex(src, 0, nil)
  else { fail("View expired") }
  let sx = CGFloat(im.width) / r.width
  let sy = CGFloat(im.height) / r.height
  guard abs(sx - sy) < 0.03 else { fail("Image scale mismatch") }
  let rect = CGRect(
    x: (CGFloat(x) - 30) * sx, y: (CGFloat(y) - 18) * sy, width: 60 * sx, height: 36 * sy
  ).integral
  guard let part = im.cropping(to: rect),
    let ctx = CGContext(
      data: nil, width: part.width, height: part.height, bitsPerComponent: 8,
      bytesPerRow: part.width * 4, space: CGColorSpaceCreateDeviceRGB(),
      bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue), let ptr = ctx.data
  else { fail("No visual match") }
  ctx.draw(part, in: CGRect(x: 0, y: 0, width: part.width, height: part.height))
  return Data(bytes: ptr, count: part.width * part.height * 4)
}
guard patch(a[7]) == patch(a[8]) else { fail("Target pixels changed. Look again") }
let latest = current()
guard latest.0 == id, latest.1 == r,
  visible().first(where: { $0.2 == p && $0.1.contains(pt) })?.0 == id
else { fail("Window changed or point covered") }
var hit: AXUIElement?
guard
  AXUIElementCopyElementAtPosition(AXUIElementCreateSystemWide(), Float(pt.x), Float(pt.y), &hit)
    == .success, let item = hit
else { fail("No hit") }
var owner: pid_t = 0
AXUIElementGetPid(item, &owner)
guard owner == p, !secure(item) else { fail("Wrong app or protected target") }
let risk =
  #"(?i)\b(send|share|call|pay|purchase|buy|approve|confirm|allow|delete|remove|erase|submit|publish|install|إرسال|ارسال|مشاركة|حذف|تأكيد|اتصال|دفع|سماح)\b"#
for key in ["AXTitle", "AXDescription", "AXHelp"] {
  if text(item, key).range(of: risk, options: .regularExpression) != nil {
    fail("Sensitive control")
  }
}
guard app.isActive, !CGEventSource.keyState(.combinedSessionState, key: 53),
  let down = CGEvent(
    mouseEventSource: nil, mouseType: .leftMouseDown, mouseCursorPosition: pt, mouseButton: .left),
  let up = CGEvent(
    mouseEventSource: nil, mouseType: .leftMouseUp, mouseCursorPosition: pt, mouseButton: .left)
else { fail("Cancelled") }
for e in [down, up] {
  e.setIntegerValueField(.mouseEventClickState, value: 1)
  e.post(tap: .cghidEventTap)
  usleep(40000)
}
emit(["performed": "click"])
