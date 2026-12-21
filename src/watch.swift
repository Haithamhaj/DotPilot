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
guard a.count == 5, let limit = Int(a[4]), (1...60).contains(limit), Int(a[3]) == id,
  ["text", "change"].contains(a[2]), CGPreflightScreenCaptureAccess()
else { fail("Capture unavailable") }
func norm(_ s: String) -> String {
  s.lowercased().split(whereSeparator: { $0.isWhitespace }).joined(separator: " ")
}
let query = norm(
  String(data: FileHandle.standardInput.readDataToEndOfFile(), encoding: .utf8) ?? "")
guard a[2] == "change" || !query.isEmpty else { fail("Missing label") }
let ns = NSApplication.shared
ns.setActivationPolicy(.accessory)
let stopWindow = NSPanel(
  contentRect: NSRect(x: 20, y: 45, width: 210, height: 48),
  styleMask: [.nonactivatingPanel, .titled], backing: .buffered, defer: false)
stopWindow.title = "DotPilot • Live"
stopWindow.level = .floating
stopWindow.hidesOnDeactivate = false
let started = Date()
class Monitor: NSObject, SCStreamOutput, SCStreamDelegate {
  var stream: SCStream?
  var frames = 0, done = false
  var previous = [UInt8]()
  var candidate = [UInt8]()
  var stableCount = 0
  var busy = false
  let worker = DispatchQueue(label: "dotpilot.vision")
  @objc func stop() { finish("stopped") }
  func finish(_ why: String) {
    if done { return }
    done = true
    stopWindow.orderOut(nil)
    let data: [String: Any] = [
      "event": why, "frames": frames, "elapsed_ms": Int(Date().timeIntervalSince(started) * 1000),
      "matched": why == "text" || why == "change",
    ]
    if let s = stream {
      s.stopCapture { _ in emit(data) }
      DispatchQueue.main.asyncAfter(deadline: .now() + 0.8) { emit(data) }
    } else {
      emit(data)
    }
  }
  func valid() -> Bool {
    guard NSWorkspace.shared.frontmostApplication?.processIdentifier == p,
      !CGEventSource.keyState(.combinedSessionState, key: 53),
      let w = visible().first(where: { $0.2 == p && $0.1.width >= 60 && $0.1.height >= 40 }),
      w.0 == id, w.1 == r
    else { return false }
    if let f = focused(), secure(f) { return false }
    return true
  }
  func stream(_ stream: SCStream, didStopWithError error: Error) {
    DispatchQueue.main.async { self.finish("interrupted") }
  }
  func stream(
    _ stream: SCStream, didOutputSampleBuffer sb: CMSampleBuffer, of type: SCStreamOutputType
  ) {
    guard !done, type == .screen, let buf = sb.imageBuffer,
      let meta = CMSampleBufferGetSampleAttachmentsArray(sb, createIfNecessary: false)
        as? [[SCStreamFrameInfo: Any]], let status = meta.first?[.status] as? Int,
      status == SCFrameStatus.complete.rawValue
    else { return }
    frames += 1
    guard !busy else { return }
    if a[2] == "change" {
      CVPixelBufferLockBaseAddress(buf, .readOnly)
      defer { CVPixelBufferUnlockBaseAddress(buf, .readOnly) }
      guard let raw = CVPixelBufferGetBaseAddress(buf) else { return }
      let width = CVPixelBufferGetWidth(buf)
      let height = CVPixelBufferGetHeight(buf)
      let stride = CVPixelBufferGetBytesPerRow(buf)
      let ptr = raw.assumingMemoryBound(to: UInt8.self)
      var samples = [UInt8]()
      for j in 0..<216 {
        for i in 0..<384 {
          let k = (j * height / 216) * stride + (i * width / 384) * 4
          samples.append(UInt8((Int(ptr[k]) + 2 * Int(ptr[k + 1]) + Int(ptr[k + 2])) / 4))
        }
      }
      func differs(_ left: [UInt8], _ right: [UInt8]) -> Bool {
        var count = 0
        for i in left.indices {
          if abs(Int(left[i]) - Int(right[i])) > 26 {
            count += 1
            if count > 90 { return true }
          }
        }
        return false
      }
      // Ignore startup motion. Require a stable baseline and stable changed image.
      if candidate.isEmpty || differs(samples, candidate) {
        candidate = samples
        stableCount = 1
        return
      }
      stableCount += 1
      if stableCount < 3 { return }
      if previous.isEmpty {
        previous = candidate
        return
      }
      if differs(candidate, previous) { finish(valid() ? "change" : "focus-lost") }
    } else {
      busy = true
      worker.async {
        let req = VNRecognizeTextRequest()
        req.recognitionLevel = .accurate
        let langs = (try? req.supportedRecognitionLanguages()) ?? []
        req.recognitionLanguages = ["ar-SA", "en-US"].filter { langs.contains($0) }
        do {
          try VNImageRequestHandler(cvPixelBuffer: buf).perform([req])
          let found = (req.results ?? []).contains { obs in
            guard let t = obs.topCandidates(1).first else { return false }
            return t.confidence >= 0.55 && norm(t.string) == query
          }
          DispatchQueue.main.async {
            self.busy = false
            if found { self.finish(self.valid() ? "text" : "focus-lost") }
          }
        } catch { DispatchQueue.main.async { self.finish("ocr-error") } }
      }
    }
  }
}
let monitor = Monitor()
let button = NSButton(
  title: "Stop  •  إيقاف البث", target: monitor, action: #selector(Monitor.stop))
button.frame = NSRect(x: 5, y: 6, width: 200, height: 36)
stopWindow.contentView!.addSubview(button)
stopWindow.orderFrontRegardless()
let timer = Timer.scheduledTimer(withTimeInterval: 0.15, repeats: true) { _ in
  if monitor.done { return }
  if !monitor.valid() {
    monitor.finish("focus-lost")
  } else if Date().timeIntervalSince(started) >= Double(limit) {
    monitor.finish("timeout")
  }
}
SCShareableContent.getExcludingDesktopWindows(true, onScreenWindowsOnly: true) { content, error in
  DispatchQueue.main.async {
    guard !monitor.done, monitor.valid(),
      let w = content?.windows.first(where: {
        $0.windowID == CGWindowID(id) && $0.owningApplication?.processID == p
      }), nums(w.frame) == nums(r)
    else {
      monitor.finish("window-changed")
      return
    }
    let config = SCStreamConfiguration()
    config.showsCursor = false
    config.capturesAudio = false
    config.includeChildWindows = false
    config.ignoreShadowsSingleWindow = true
    config.width = Int(r.width) * 2
    config.height = Int(r.height) * 2
    config.minimumFrameInterval = CMTime(value: 1, timescale: 8)
    config.queueDepth = 3
    config.pixelFormat = kCVPixelFormatType_32BGRA
    let s = SCStream(
      filter: SCContentFilter(desktopIndependentWindow: w), configuration: config, delegate: monitor
    )
    monitor.stream = s
    do {
      try s.addStreamOutput(monitor, type: .screen, sampleHandlerQueue: .main)
      s.startCapture { err in
        if err != nil { DispatchQueue.main.async { monitor.finish("capture-error") } }
      }
    } catch { monitor.finish("capture-error") }
  }
}
ns.run()
