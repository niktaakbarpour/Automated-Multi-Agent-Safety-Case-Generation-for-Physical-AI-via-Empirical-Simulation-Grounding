import Foundation
import CoreGraphics
import CoreText
import ImageIO
import UniformTypeIdentifiers

struct Entry { let label: String; let numerator: Double; let denominator: Double }
func loadEntries(_ path: String, family: Bool) throws -> [Entry] {
    let lines = try String(contentsOfFile: path, encoding: .utf8).split(whereSeparator: \.isNewline).dropFirst()
    return lines.compactMap { line in
        let c = line.split(separator: ",", omittingEmptySubsequences: false).map(String.init)
        if family {
            guard c.count >= 4, let d = Double(c[2]), let n = Double(c[3]) else { return nil }
            return Entry(label: c[1], numerator: n, denominator: d)
        }
        guard c.count >= 4, let d = Double(c[1]), let n = Double(c[2]), d > 0 else { return nil }
        return Entry(label: c[0].replacingOccurrences(of: "_", with: " "), numerator: n, denominator: d)
    }
}
func color(_ r: CGFloat,_ g: CGFloat,_ b: CGFloat) -> CGColor { CGColor(red:r,green:g,blue:b,alpha:1) }
func drawText(_ ctx: CGContext, _ value: String, _ x: CGFloat, _ y: CGFloat, _ size: CGFloat, _ fill: CGColor = color(0.14,0.19,0.27)) {
    let font = CTFontCreateWithName("Helvetica" as CFString, size, nil)
    let attrs = [kCTFontAttributeName:font,kCTForegroundColorAttributeName:fill] as CFDictionary
    let line = CTLineCreateWithAttributedString(CFAttributedStringCreate(nil,value as CFString,attrs)!)
    ctx.textPosition=CGPoint(x:x,y:y); CTLineDraw(line,ctx)
}
func draw(_ ctx: CGContext, _ entries: [Entry], _ title: String, _ subtitle: String, _ family: Bool, _ width: Int, _ height: Int) {
    ctx.setFillColor(color(1,1,1));ctx.fill(CGRect(x:0,y:0,width:width,height:height))
    drawText(ctx,title,58,CGFloat(height)-52,24)
    drawText(ctx,subtitle,58,CGFloat(height)-77,14,color(0.34,0.40,0.48))
    let x0:CGFloat=430, barW:CGFloat=620
    let top:CGFloat=CGFloat(height)-118
    let rowGap:CGFloat=family ? 40 : 54
    let bottom=top-CGFloat(entries.count)*rowGap-12
    ctx.setStrokeColor(color(0.86,0.89,0.92));ctx.setLineWidth(1)
    for tick in 0...4 {
        let f=CGFloat(tick)/4, x=x0+f*barW
        ctx.move(to:CGPoint(x:x,y:bottom));ctx.addLine(to:CGPoint(x:x,y:top+2));ctx.strokePath()
        drawText(ctx,"\(tick*25)%",x-13,bottom-23,12,color(0.34,0.40,0.48))
    }
    for (i,e) in entries.enumerated() {
        let y=top-CGFloat(i)*rowGap-19
        drawText(ctx,e.label,58,y+5,family ? 15 : 17)
        ctx.setFillColor(color(0.91,0.93,0.95));ctx.fill(CGRect(x:x0,y:y-4,width:barW,height:24))
        let rate=e.denominator == 0 ? 0 : e.numerator/e.denominator
        ctx.setFillColor(family ? color(0.16,0.47,0.61) : color(0.28,0.53,0.41))
        ctx.fill(CGRect(x:x0,y:y-4,width:barW*CGFloat(rate),height:24))
        drawText(ctx,"\(Int(e.numerator))/\(Int(e.denominator))",x0+barW+16,y+1,15)
    }
    drawText(ctx,family ? "Repeated object graphs belong to one parent execution; rates are descriptive coverage." : "First detection stage only; five absolute-claim variants reach deterministic Critic rules.",58,34,12,color(0.34,0.40,0.48))
}
func export(_ entries:[Entry],_ title:String,_ subtitle:String,_ family:Bool,_ base:URL,_ width:Int,_ height:Int) {
    let colorSpace=CGColorSpaceCreateDeviceRGB()
    var box=CGRect(x:0,y:0,width:width,height:height)
    let pdf=CGContext(base.appendingPathExtension("pdf") as CFURL,mediaBox:nil,nil)!
    pdf.beginPage(mediaBox:&box);draw(pdf,entries,title,subtitle,family,width,height);pdf.endPDFPage();pdf.closePDF()
    let bitmap=CGContext(data:nil,width:width,height:height,bitsPerComponent:8,bytesPerRow:0,space:colorSpace,bitmapInfo:CGImageAlphaInfo.noneSkipLast.rawValue)!
    draw(bitmap,entries,title,subtitle,family,width,height)
    let dest=CGImageDestinationCreateWithURL(base.appendingPathExtension("png") as CFURL,UTType.png.identifier as CFString,1,nil)!
    CGImageDestinationAddImage(dest,bitmap.makeImage()!,nil);CGImageDestinationFinalize(dest)
}
let args=CommandLine.arguments
guard args.count==2 else { fputs("usage: render_figures.swift RESULTS_DIRECTORY\n",stderr);exit(2) }
let dir=URL(fileURLWithPath:args[1])
do {
    let fam=try loadEntries(dir.appendingPathComponent("MUTATION_FAMILY_SUMMARY.csv").path,family:true)
    let stages=try loadEntries(dir.appendingPathComponent("VALIDATOR_STAGE_SUMMARY.csv").path,family:false)
    export(fam,"Integrated evidence-grounding mutation detection","Genuine Task 8A argument · 52 mutation cases · one execution cluster",true,dir.appendingPathComponent("MUTATION_FAMILY_DETECTION"),1200,700)
    export(stages,"Detections by first validation stage","A staged deterministic CPU path; no model inference",false,dir.appendingPathComponent("VALIDATOR_STAGE_DETECTION"),1200,420)
} catch { fputs("\(error)\n",stderr);exit(1) }
