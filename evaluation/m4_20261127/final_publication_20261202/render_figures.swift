import Foundation
import CoreGraphics
import CoreText
import ImageIO
import UniformTypeIdentifiers

struct Bar { let label: String; let value: Double; let color: (CGFloat, CGFloat, CGFloat) }
let navy = (CGFloat(0.12), CGFloat(0.27), CGFloat(0.42))
let blue = (CGFloat(0.20), CGFloat(0.51), CGFloat(0.70))
let teal = (CGFloat(0.16), CGFloat(0.58), CGFloat(0.48))
let orange = (CGFloat(0.84), CGFloat(0.39), CGFloat(0.18))
let gray = (CGFloat(0.53), CGFloat(0.58), CGFloat(0.63))

func color(_ c: (CGFloat, CGFloat, CGFloat)) -> CGColor { CGColor(red: c.0, green: c.1, blue: c.2, alpha: 1) }
func text(_ ctx: CGContext, _ value: String, _ x: CGFloat, _ y: CGFloat, _ size: CGFloat, _ c: CGColor = color(navy)) {
    let font = CTFontCreateWithName("Helvetica" as CFString, size, nil)
    let attrs = [kCTFontAttributeName: font, kCTForegroundColorAttributeName: c] as CFDictionary
    let line = CTLineCreateWithAttributedString(CFAttributedStringCreate(nil, value as CFString, attrs)!)
    ctx.textPosition = CGPoint(x: x, y: y)
    CTLineDraw(line, ctx)
}
func escape(_ s: String) -> String { s.replacingOccurrences(of: "&", with: "&amp;").replacingOccurrences(of: "<", with: "&lt;").replacingOccurrences(of: ">", with: "&gt;").replacingOccurrences(of: "\"", with: "&quot;") }
func pct(_ x: Double) -> String { String(format: "%.1f%%", x) }

func render(_ name: String, _ title: String, _ subtitle: String, _ bars: [Bar], _ maxValue: Double, _ footer: String, _ height: Int, _ out: String) {
    let width: CGFloat = 1500
    let h = CGFloat(height)
    let left: CGFloat = 510
    let barWidth: CGFloat = 760
    let top: CGFloat = h - 150
    let rowGap = min(70.0, (Double(height) - 260.0) / Double(max(1, bars.count)))
    let barHeight: CGFloat = 24
    func draw(_ ctx: CGContext) {
        ctx.setFillColor(CGColor(gray: 1, alpha: 1)); ctx.fill(CGRect(x: 0, y: 0, width: width, height: h))
        text(ctx, title, 58, h - 64, 30, color(navy))
        text(ctx, subtitle, 60, h - 96, 16, color(gray))
        let bottom = top - CGFloat(Double(bars.count) * rowGap) + 24
        ctx.setStrokeColor(CGColor(red: 0.87, green: 0.90, blue: 0.92, alpha: 1)); ctx.setLineWidth(1)
        for i in 0...4 {
            let x = left + barWidth * CGFloat(i) / 4
            ctx.move(to: CGPoint(x: x, y: bottom)); ctx.addLine(to: CGPoint(x: x, y: top + 20)); ctx.strokePath()
            text(ctx, pct(maxValue * Double(i) / 4), x - 20, bottom - 23, 12, color(gray))
        }
        for (i, bar) in bars.enumerated() {
            let y = top - CGFloat(Double(i) * rowGap)
            text(ctx, bar.label, 60, y - 1, 15, color(navy))
            ctx.setFillColor(CGColor(red: 0.94, green: 0.95, blue: 0.96, alpha: 1))
            ctx.fill(CGRect(x: left, y: y - 8, width: barWidth, height: barHeight))
            let amount = max(0, min(1, bar.value / maxValue))
            ctx.setFillColor(color(bar.color)); ctx.fill(CGRect(x: left, y: y - 8, width: barWidth * CGFloat(amount), height: barHeight))
            text(ctx, pct(bar.value), left + barWidth + 14, y - 1, 14, color(navy))
        }
        text(ctx, footer, 60, 30, 12, color(gray))
    }
    let base = URL(fileURLWithPath: out).appendingPathComponent(name)
    var box = CGRect(x: 0, y: 0, width: width, height: h)
    let pdf = CGContext(base.appendingPathExtension("pdf") as CFURL, mediaBox: nil, nil)!
    pdf.beginPage(mediaBox: &box); draw(pdf); pdf.endPDFPage(); pdf.closePDF()
    let bitmap = CGContext(data: nil, width: Int(width), height: height, bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)!
    draw(bitmap)
    let imageDestination = CGImageDestinationCreateWithURL(base.appendingPathExtension("png") as CFURL, UTType.png.identifier as CFString, 1, nil)!
    CGImageDestinationAddImage(imageDestination, bitmap.makeImage()!, nil); CGImageDestinationFinalize(imageDestination)
    var svg = "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"1500\" height=\"\(height)\" viewBox=\"0 0 1500 \(height)\"><rect width=\"100%\" height=\"100%\" fill=\"white\"/><style>text{font-family:Helvetica,Arial,sans-serif;fill:#1f456b}.muted{fill:#87949f}</style>"
    svg += "<text x=\"58\" y=\"58\" font-size=\"30\" font-weight=\"bold\">\(escape(title))</text><text class=\"muted\" x=\"60\" y=\"88\" font-size=\"16\">\(escape(subtitle))</text>"
    for (i, bar) in bars.enumerated() {
        let y = 150.0 + Double(i) * rowGap
        let w = barWidth * CGFloat(max(0, min(1, bar.value / maxValue)))
        let fill = String(format: "#%02x%02x%02x", Int(bar.color.0 * 255), Int(bar.color.1 * 255), Int(bar.color.2 * 255))
        svg += "<text x=\"60\" y=\"\(y+11)\" font-size=\"15\">\(escape(bar.label))</text><rect x=\"510\" y=\"\(y)\" width=\"760\" height=\"24\" fill=\"#f0f2f4\"/><rect x=\"510\" y=\"\(y)\" width=\"\(w)\" height=\"24\" fill=\"\(fill)\"/><text x=\"1285\" y=\"\(y+18)\" font-size=\"14\">\(pct(bar.value))</text>"
    }
    svg += "<text class=\"muted\" x=\"60\" y=\"\(height-26)\" font-size=\"12\">\(escape(footer))</text></svg>"
    try! svg.write(to: base.appendingPathExtension("svg"), atomically: true, encoding: .utf8)
}

let output = CommandLine.arguments[1]
try! FileManager.default.createDirectory(atPath: output, withIntermediateDirectories: true)
render("FINAL_RESULTS_OVERVIEW", "Empirical results across Traceable Safety-Case experiments", "Bounded results; denominators and limitations are documented in FINAL_SCIENTIFIC_AUDIT.md", [
    Bar(label: "RQ1 verified retrieval complete · 133/216", value: 133.0/216*100, color: blue),
    Bar(label: "RQ1 correct abstention · 71/216", value: 71.0/216*100, color: teal),
    Bar(label: "RQ1 evaluation unavailable · 12/216", value: 12.0/216*100, color: gray),
    Bar(label: "RQ2 Task 7C retrospective F1 · 7 TP / 18 executed", value: 82.35, color: blue),
    Bar(label: "RQ3 original Critic detection · T 8/24", value: 8.0/24*100, color: navy),
    Bar(label: "RQ3 original Critic detection · R 9/24", value: 9.0/24*100, color: blue),
    Bar(label: "RQ3 original Critic detection · C 10/24", value: 10.0/24*100, color: teal),
    Bar(label: "RQ4 Qwen correct repairs · 9/9", value: 100, color: teal),
    Bar(label: "RQ4 template correct repairs · 2/3", value: 200.0/3, color: orange),
    Bar(label: "Robustness mutations detected · 52/52", value: 100, color: navy),
    Bar(label: "Robustness clean controls accepted · 6/6", value: 100, color: blue)
], 100, "Rates summarize distinct experiments and are not pooled into a common effectiveness estimate.", 1050, output)
render("E1_FINDING_VARIABILITY", "E1 second-Critic findings vary across repeated reviews", "One fixed revised argument · model-backed repeats · no finding-count result is a correctness label", [
    Bar(label: "Repeat 1 · 10 findings", value: 10, color: blue),
    Bar(label: "Repeat 2 · 0 findings", value: 0, color: gray),
    Bar(label: "Repeat 3 · 11 findings", value: 11, color: orange)
], 12, "Mean 7.0, sample SD 6.08; pairwise shared-signature Jaccard: 0.00, 0.31, 0.00.", 440, output)
render("E2_FIVE_RUN_STABILITY", "E2 outputs are structurally stable under four additional seeds", "One recorded execution · five repeated generations including existing fresh seed 42", [
    Bar(label: "Accepted Drafter outputs · 5/5", value: 100, color: teal),
    Bar(label: "Object conclusions unchanged · 25/25", value: 100, color: blue),
    Bar(label: "Model-backed first Critic, zero findings · 5/5", value: 100, color: navy),
    Bar(label: "Citation-bearing nodes · 0/100", value: 0, color: orange)
], 100, "Same argument structure after removing only provenance run_id; this is repeat stability, not correctness.", 520, output)
render("E3_CRITIC_DETECTION", "E3 targeted Critic diagnostic under frozen exact-match scoring", "One parent · four development mutations · three repetitions per case · one clean control", [
    Bar(label: "Rules · precision", value: 100, color: teal),
    Bar(label: "Rules · recall", value: 25, color: teal),
    Bar(label: "Model proposals · precision", value: 0, color: orange),
    Bar(label: "Model proposals · recall", value: 0, color: orange),
    Bar(label: "Combined · precision", value: 23.08, color: blue),
    Bar(label: "Combined · recall", value: 25, color: blue),
    Bar(label: "Combined · F1", value: 24, color: navy)
], 100, "Deterministic rules scored once per mutation case; model and combined are 12 response opportunities. FP means frozen matching-rule FP.", 650, output)
render("E3_CRITIC_DETECTION_V2", "E3 corrected Critic scoring under frozen criteria", "Representation-aware v2 · one parent · four development mutations · three repeats/case", [
    Bar(label: "Deterministic rules · case-level precision", value: 100, color: teal),
    Bar(label: "Deterministic rules · case-level recall", value: 25, color: teal),
    Bar(label: "Accepted model · precision", value: 30, color: orange),
    Bar(label: "Accepted model · recall", value: 25, color: orange),
    Bar(label: "Accepted model · F1", value: 27.27, color: orange),
    Bar(label: "Combined accepted · precision", value: 46.15, color: blue),
    Bar(label: "Combined accepted · recall", value: 50, color: blue),
    Bar(label: "Combined accepted · F1", value: 48, color: navy)
], 100, "TP/FN are response slots; FP counts false-positive findings. Repetitions are not independent cases. See corrected tables for denominators.", 720, output)
