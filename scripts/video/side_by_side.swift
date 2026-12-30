// Compose film clips and figure GIFs into one silent MP4, using only macOS frameworks.
//
// Run from the repo root:  swift scripts/video/side_by_side.swift scripts/video/<layout>.json
// Layout JSON: out, width, height, seconds, and panels. Each panel: file, x, y, w, h (pixels from the top left), label, and optional
// start (seconds into the source), delay (seconds before it starts moving), speed (1 = real time), from / until (seconds it is on
// screen), and hold (source second to freeze on). Sources are video files, GIFs or PNG stills; one that ends early holds its last frame. Panels keep their aspect ratio. Film goes in data/film/, which is gitignored: never commit it.

import AVFoundation
import AppKit

struct Panel: Decodable {
    let file: String, x: Double, y: Double, w: Double, h: Double, label: String
    let start: Double?, delay: Double?, speed: Double?, from: Double?, until: Double?, hold: Double?
}
struct Layout: Decodable { let out: String, width: Int, height: Int, seconds: Double, panels: [Panel] }

func stop(_ message: String) -> Never {
    FileHandle.standardError.write((message + "\n").data(using: .utf8)!)
    exit(1)
}

/// Frames of one source by time: a GIF or a video file.
final class Source {
    private var gif: [(end: Double, image: CGImage)] = []
    private var film: AVAssetImageGenerator?
    private var length = 0.0
    private var last: CGImage?

    init(_ path: String) {
        let url = URL(fileURLWithPath: path)
        guard FileManager.default.fileExists(atPath: path) else { stop("missing: \(path)") }
        if ["gif", "png"].contains(url.pathExtension.lowercased()) {
            guard let src = CGImageSourceCreateWithURL(url as CFURL, nil) else { stop("can't read \(path)") }
            for i in 0..<CGImageSourceGetCount(src) {
                let props = CGImageSourceCopyPropertiesAtIndex(src, i, nil) as? [CFString: Any]
                let info = props?[kCGImagePropertyGIFDictionary] as? [CFString: Any]
                length += (info?[kCGImagePropertyGIFUnclampedDelayTime] as? Double) ?? 0.1
                if let image = CGImageSourceCreateImageAtIndex(src, i, nil) { gif.append((length, image)) }
            }
        } else {
            let asset = AVURLAsset(url: url)
            length = CMTimeGetSeconds(asset.duration)
            guard length > 0 else { stop("no video in \(path)") }
            let g = AVAssetImageGenerator(asset: asset)
            g.appliesPreferredTrackTransform = true
            g.requestedTimeToleranceBefore = .zero
            g.requestedTimeToleranceAfter = CMTime(value: 1, timescale: 20)
            film = g
        }
    }

    func frame(at t: Double) -> CGImage? {
        if let g = film {
            if let image = try? g.copyCGImage(at: CMTime(seconds: min(t, length - 0.05), preferredTimescale: 600), actualTime: nil) { last = image }
            return last
        }
        return (gif.first { t < $0.end } ?? gif.last)?.image
    }
}

guard CommandLine.arguments.count == 2, let data = FileManager.default.contents(atPath: CommandLine.arguments[1]) else {
    stop("usage: swift scripts/video/side_by_side.swift <layout.json>")
}
let layout: Layout
do { layout = try JSONDecoder().decode(Layout.self, from: data) } catch { stop("bad layout: \(error)") }
let sources = layout.panels.map { Source($0.file) }
let W = layout.width, H = layout.height, fps = 30
let out = URL(fileURLWithPath: layout.out)
try FileManager.default.createDirectory(at: out.deletingLastPathComponent(), withIntermediateDirectories: true)
try? FileManager.default.removeItem(at: out)

let writer = try AVAssetWriter(outputURL: out, fileType: .mp4)
let input = AVAssetWriterInput(mediaType: .video, outputSettings: [
    AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: W, AVVideoHeightKey: H,
    AVVideoCompressionPropertiesKey: [AVVideoAverageBitRateKey: 8_000_000]])
let adaptor = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: input, sourcePixelBufferAttributes: [
    kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA,
    kCVPixelBufferWidthKey as String: W, kCVPixelBufferHeightKey as String: H])
writer.add(input)
guard writer.startWriting() else { stop("can't write \(layout.out)") }
writer.startSession(atSourceTime: .zero)

for k in 0..<Int(layout.seconds * Double(fps)) {
    autoreleasepool {
        let t = Double(k) / Double(fps)
        while !input.isReadyForMoreMediaData { usleep(2000) }
        var made: CVPixelBuffer?
        CVPixelBufferPoolCreatePixelBuffer(nil, adaptor.pixelBufferPool!, &made)
        guard let buffer = made else { stop("no frame buffer") }
        CVPixelBufferLockBaseAddress(buffer, [])
        let ctx = CGContext(data: CVPixelBufferGetBaseAddress(buffer), width: W, height: H, bitsPerComponent: 8,
                            bytesPerRow: CVPixelBufferGetBytesPerRow(buffer), space: CGColorSpaceCreateDeviceRGB(),
                            bitmapInfo: CGImageAlphaInfo.premultipliedFirst.rawValue | CGBitmapInfo.byteOrder32Little.rawValue)!
        ctx.setFillColor(CGColor(red: 1, green: 1, blue: 1, alpha: 1))
        ctx.fill(CGRect(x: 0, y: 0, width: W, height: H))
        ctx.interpolationQuality = .high
        NSGraphicsContext.current = NSGraphicsContext(cgContext: ctx, flipped: false)
        for (p, s) in zip(layout.panels, sources) where t >= (p.from ?? 0) && t < (p.until ?? layout.seconds) {
            let at = min(p.hold ?? .infinity, (p.start ?? 0) + max(0, t - (p.delay ?? 0)) * (p.speed ?? 1))
            if let image = s.frame(at: at) {
                let scale = min(p.w / Double(image.width), p.h / Double(image.height))
                let w = Double(image.width) * scale, h = Double(image.height) * scale
                ctx.draw(image, in: CGRect(x: p.x + (p.w - w) / 2, y: Double(H) - p.y - p.h + (p.h - h) / 2, width: w, height: h))
            }
            NSAttributedString(string: p.label, attributes: [.font: NSFont.boldSystemFont(ofSize: 26), .foregroundColor: NSColor.black])
                .draw(at: NSPoint(x: p.x, y: Double(H) - p.y + 6))
        }
        ctx.flush()
        CVPixelBufferUnlockBaseAddress(buffer, [])
        if !adaptor.append(buffer, withPresentationTime: CMTime(value: CMTimeValue(k), timescale: CMTimeScale(fps))) {
            stop("write failed: \(String(describing: writer.error))")
        }
    }
}
input.markAsFinished()
let done = DispatchSemaphore(value: 0)
writer.finishWriting { done.signal() }
done.wait()
guard writer.status == .completed else { stop("failed: \(String(describing: writer.error))") }
print("wrote \(layout.out): \(W)x\(H), \(layout.seconds) s, \(sources.count) panels")
