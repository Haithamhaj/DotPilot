import AVFoundation
import AppKit
import PDFKit
import Vision

func read(_ img: CGImage) -> String {
  let r = VNRecognizeTextRequest()
  r.recognitionLevel = .accurate
  if let languages = try? r.supportedRecognitionLanguages() {
    r.recognitionLanguages = ["ar-SA", "en-US"].filter { languages.contains($0) }
  }
  do { try VNImageRequestHandler(cgImage: img).perform([r]) } catch { return "" }
  return (r.results ?? []).compactMap { $0.topCandidates(1).first?.string }.joined(separator: "\n")
}
func cg(_ i: NSImage) -> CGImage? { i.cgImage(forProposedRect: nil, context: nil, hints: nil) }
let a = CommandLine.arguments
let url = URL(fileURLWithPath: a[1])
var data: [String: Any] = [:]
if a[2] == "pdf", let pdf = PDFDocument(url: url), !pdf.isLocked {
  var pages = [String]()
  for n in 0..<min(20, pdf.pageCount) {
    autoreleasepool {
      guard let p = pdf.page(at: n) else { return }
      var s = p.string ?? ""
      if s.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
        let im = cg(p.thumbnail(of: NSSize(width: 1200, height: 1600), for: .mediaBox))
      {
        s = read(im)
      }
      pages.append(String(s.prefix(15000)))
    }
  }
  data = [
    "pages": pdf.pageCount, "pages_checked": pages.count, "text": pages.joined(separator: "\n"),
  ]
} else if a[2] == "image", let i = NSImage(contentsOf: url), let im = cg(i) {
  data = ["text": read(im)]
} else if a[2] == "video" {
  let v = AVURLAsset(url: url)
  guard let duration = try? await v.load(.duration) else { exit(2) }
  let seconds = duration.seconds
  guard seconds.isFinite && seconds > 0 else { exit(2) }
  let gen = AVAssetImageGenerator(asset: v)
  gen.appliesPreferredTrackTransform = true
  gen.maximumSize = CGSize(width: 960, height: 720)
  gen.requestedTimeToleranceAfter = .zero
  gen.requestedTimeToleranceBefore = .zero
  let count = Int(min(8, max(1, ceil(seconds))))
  var frames = [[String: Any]]()
  var texts = [String]()
  for n in 0..<count {
    let sample = CMTime(
      seconds: seconds * (Double(n) + 0.5) / Double(count), preferredTimescale: 600)
    guard let (im, actual) = try? await gen.image(at: sample),
      let jpeg = NSBitmapImageRep(cgImage: im).representation(
        using: .jpeg, properties: [.compressionFactor: 0.8])
    else { continue }
    let file = "frame-\(n).jpg"
    do { try jpeg.write(to: URL(fileURLWithPath: a[3]).appendingPathComponent(file)) } catch {
      continue
    }
    frames.append(["file": file, "seconds": actual.seconds])
    texts.append(read(im))
  }
  data = [
    "seconds": seconds, "frames": frames, "text": texts.joined(separator: "\n"),
    "audio_checked": false,
  ]
}
print(String(data: try! JSONSerialization.data(withJSONObject: data), encoding: .utf8)!)
