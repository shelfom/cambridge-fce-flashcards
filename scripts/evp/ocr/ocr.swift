import Foundation
import Vision
import AppKit
// usage: ocr <file>...  -> prints "file\ttext" for each image with recognised text
for path in CommandLine.arguments.dropFirst() {
    guard let img = NSImage(contentsOfFile: path), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { continue }
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    req.usesLanguageCorrection = false
    req.minimumTextHeight = 0.03
    try? VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
    let words = (req.results ?? []).compactMap { $0.topCandidates(1).first }.filter { $0.confidence > 0.4 }.map { $0.string }
    if !words.isEmpty { print("\(path)\t\(words.joined(separator: " | "))") }
}
