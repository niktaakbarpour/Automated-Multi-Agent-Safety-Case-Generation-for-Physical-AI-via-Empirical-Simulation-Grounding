import Foundation
import PDFKit
import CoreGraphics
import ImageIO
import UniformTypeIdentifiers

// Rasterize an exported vector PDF page for visual QA without changing the PDF.
// Usage: swift render_pdf_review.swift input.pdf output.png [dpi]
guard CommandLine.arguments.count >= 3 else {
    fputs("usage: swift render_pdf_review.swift input.pdf output.png [dpi]\n", stderr)
    exit(2)
}
let input = URL(fileURLWithPath: CommandLine.arguments[1])
let output = URL(fileURLWithPath: CommandLine.arguments[2])
let dpi = CommandLine.arguments.count > 3 ? (Double(CommandLine.arguments[3]) ?? 600.0) : 600.0
guard let document = PDFDocument(url: input), let page = document.page(at: 0) else {
    fputs("could not open PDF page: \(input.path)\n", stderr)
    exit(1)
}
let bounds = page.bounds(for: .mediaBox)
let width = Int((bounds.width * dpi / 72.0).rounded())
let height = Int((bounds.height * dpi / 72.0).rounded())
guard width > 0, height > 0,
      let colorSpace = CGColorSpace(name: CGColorSpace.sRGB),
      let context = CGContext(data: nil, width: width, height: height,
                              bitsPerComponent: 8, bytesPerRow: width * 4,
                              space: colorSpace,
                              bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else {
    fputs("could not allocate raster review canvas\n", stderr)
    exit(1)
}
context.setFillColor(CGColor(red: 1, green: 1, blue: 1, alpha: 1))
context.fill(CGRect(x: 0, y: 0, width: width, height: height))
context.saveGState()
context.scaleBy(x: dpi / 72.0, y: dpi / 72.0)
page.draw(with: .mediaBox, to: context)
context.restoreGState()
guard let image = context.makeImage(),
      let destination = CGImageDestinationCreateWithURL(output as CFURL, UTType.png.identifier as CFString, 1, nil) else {
    fputs("could not encode review image\n", stderr)
    exit(1)
}
CGImageDestinationAddImage(destination, image, [kCGImagePropertyDPIWidth: dpi,
                                                kCGImagePropertyDPIHeight: dpi] as CFDictionary)
guard CGImageDestinationFinalize(destination) else {
    fputs("could not save review image\n", stderr)
    exit(1)
}
print("media_box_pt=\(bounds.width)x\(bounds.height) raster_px=\(width)x\(height) dpi=\(dpi)")
