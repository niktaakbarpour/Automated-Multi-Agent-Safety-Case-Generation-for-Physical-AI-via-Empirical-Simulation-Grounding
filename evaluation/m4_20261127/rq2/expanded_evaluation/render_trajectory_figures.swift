import Foundation
import CoreGraphics
import CoreText
import ImageIO
import UniformTypeIdentifiers

struct Row { let caseID: String; let frame: Double; let displacementMM: Double; let table: Bool; let robot: Bool; let floor: Bool }

func parseCSV(_ path: String) throws -> [Row] {
    let text = try String(contentsOfFile: path, encoding: .utf8)
    let lines = text.split(whereSeparator: \.isNewline).dropFirst()
    return lines.compactMap { line in
        let c = line.split(separator: ",", omittingEmptySubsequences: false)
        guard c.count >= 14, let frame = Double(c[1]), let disp = Double(c[5]) else { return nil }
        let entities = String(c[7])
        return Row(caseID: String(c[0]), frame: frame, displacementMM: disp * 1000,
                   table: String(c[8]) == "True", robot: entities.contains("robot"), floor: entities.contains("floor"))
    }
}

func rgb(_ r: CGFloat, _ g: CGFloat, _ b: CGFloat) -> CGColor { CGColor(red:r, green:g, blue:b, alpha:1) }
func text(_ ctx: CGContext, _ value: String, _ x: CGFloat, _ y: CGFloat, _ size: CGFloat = 16, _ color: CGColor = rgb(0.12,0.17,0.23)) {
    let font = CTFontCreateWithName("Helvetica" as CFString, size, nil)
    let attrs = [kCTFontAttributeName: font, kCTForegroundColorAttributeName: color] as CFDictionary
    let line = CTLineCreateWithAttributedString(CFAttributedStringCreate(nil, value as CFString, attrs)!)
    ctx.textPosition = CGPoint(x:x, y:y); CTLineDraw(line, ctx)
}

func draw(_ ctx: CGContext, _ rows: [Row], _ caseIDs: [String], _ width: CGFloat, _ height: CGFloat) {
    ctx.setFillColor(rgb(1,1,1)); ctx.fill(CGRect(x:0,y:0,width:width,height:height))
    text(ctx, "Task 7C disagreement trajectories: saved-state measurements", 68, height-56, 25)
    text(ctx, "Lowest collision-vertex displacement from frame 10; contact bands show recorded entities. Frames are sampled at 20 Hz.", 68, height-82, 14, rgb(0.32,0.38,0.45))
    let colors = [rgb(0.75,0.31,0.24), rgb(0.75,0.31,0.24), rgb(0.16,0.43,0.60)]
    let labels = ["FP · approved reference: no violation · Checker: violation", "FP · approved reference: no violation · Checker: violation", "FN · approved reference: violation · Checker: no violation"]
    let top = height - 126, panelH = (height - 210) / 3
    for (idx, caseID) in caseIDs.enumerated() {
        let group = rows.filter{$0.caseID == caseID}.sorted{$0.frame < $1.frame}
        guard !group.isEmpty else { continue }
        let yTop = top - CGFloat(idx) * panelH
        let plot = CGRect(x:155, y:yTop-panelH+45, width:width-225, height:panelH-92)
        text(ctx, "\(caseID)  |  \(labels[idx])", 68, yTop-17, 17)
        let yMin: CGFloat = -500, yMax: CGFloat = 150
        func px(_ f: Double) -> CGFloat { plot.minX + CGFloat(f / 257.0) * plot.width }
        func py(_ v: Double) -> CGFloat { plot.minY + CGFloat((v-yMin)/(yMax-yMin)) * plot.height }
        ctx.setStrokeColor(rgb(0.88,0.90,0.92)); ctx.setLineWidth(1)
        for tick in [-400.0,-200,0,100] {
            let y=py(tick); ctx.move(to:CGPoint(x:plot.minX,y:y));ctx.addLine(to:CGPoint(x:plot.maxX,y:y));ctx.strokePath()
            text(ctx,"\(Int(tick))",92,y-5,12,rgb(0.35,0.40,0.46))
        }
        for tick in [0.0,50,100,150,200,257] {
            let x=px(tick);ctx.move(to:CGPoint(x:x,y:plot.minY));ctx.addLine(to:CGPoint(x:x,y:plot.maxY));ctx.strokePath()
            text(ctx,"\(Int(tick))",x-8,plot.minY-18,11,rgb(0.35,0.40,0.46))
        }
        ctx.setStrokeColor(colors[idx]);ctx.setLineWidth(2.4)
        for (j,r) in group.enumerated() { let p=CGPoint(x:px(r.frame),y:py(r.displacementMM)); if j==0 {ctx.move(to:p)} else {ctx.addLine(to:p)} }
        ctx.strokePath()
        let laneY = plot.minY - 34
        for (j,r) in group.enumerated() where j % 3 == 0 {
            let x=px(r.frame); if r.table {ctx.setFillColor(rgb(0.25,0.56,0.40));ctx.fill(CGRect(x:x,y:laneY,width:2.2,height:5))}
            if r.robot {ctx.setFillColor(rgb(0.19,0.43,0.75));ctx.fill(CGRect(x:x,y:laneY-8,width:2.2,height:5))}
            if r.floor {ctx.setFillColor(rgb(0.70,0.35,0.18));ctx.fill(CGRect(x:x,y:laneY-16,width:2.2,height:5))}
        }
        text(ctx,"table",68,laneY-1,11,rgb(0.25,0.56,0.40));text(ctx,"robot",68,laneY-9,11,rgb(0.19,0.43,0.75));text(ctx,"floor",68,laneY-17,11,rgb(0.70,0.35,0.18))
    }
    text(ctx,"Evidence source: checksum-verified frozen Task 7C PREDICTION_EVIDENCE.json.gz; displacement/velocity are derived from saved 20 Hz frames, not native substeps.",68,28,12,rgb(0.32,0.38,0.45))
}

func drawRootCause(_ ctx: CGContext, _ width: CGFloat, _ height: CGFloat) {
    ctx.setFillColor(rgb(1,1,1)); ctx.fill(CGRect(x:0,y:0,width:width,height:height))
    text(ctx,"One final decision path explains every cross-task abstention",68,height-58,26)
    text(ctx,"Frozen Checker output · 50 executions · 100 applicable object units · no independent labels",68,height-88,15,rgb(0.32,0.38,0.45))
    let x0:CGFloat=500, barW:CGFloat=900, barH:CGFloat=48
    let entries:[(String,String,Double,CGColor)] = [
        ("Primary path","No in-scope fall; full-interval static-negative certificate incomplete",1.0,rgb(0.73,0.34,0.28)),
        ("Qualified lift","Bilateral exclusive robot contact and upward co-motion",1.0,rgb(0.25,0.48,0.68)),
        ("Post-lift downward event","Separate from in-scope R1 fall under frozen profile",0.87,rgb(0.57,0.48,0.67)),
        ("Setup departure","Departure before monitored frame 10",0.50,rgb(0.53,0.62,0.49)),
    ]
    for (i,e) in entries.enumerated() {
        let y=height-190-CGFloat(i)*145
        text(ctx,e.0,x0-420,y+28,18)
        text(ctx,e.1,x0-420,y-2,13,rgb(0.32,0.38,0.45))
        ctx.setFillColor(rgb(0.91,0.93,0.95));ctx.fill(CGRect(x:x0,y:y,width:barW,height:barH))
        ctx.setFillColor(e.3);ctx.fill(CGRect(x:x0,y:y,width:barW*CGFloat(e.2),height:barH))
        text(ctx,"\(Int(e.2*100))%  (\(Int(e.2*100))/100)",x0+barW+20,y+16,17)
    }
    ctx.setFillColor(rgb(0.95,0.97,0.98));ctx.fill(CGRect(x:68,y:70,width:1460,height:100))
    text(ctx,"The primary path is mutually exclusive and applies to all 100 rows. Event bars overlap; they are not additional cause counts.",88,138,16)
    text(ctx,"All requested saved frames are complete and mapped. Initial direct table support is established for all rows; support-force measurements are not inferred.",88,108,14,rgb(0.32,0.38,0.45))
    text(ctx,"Source: frozen predictions.json (SHA-256 verified against PREDICTION_SEAL.json) and evaluation/r1_v3/r1_checker.py.",88,82,12,rgb(0.32,0.38,0.45))
}

let args = CommandLine.arguments
guard args.count == 3 else { fputs("usage: render_trajectory_figures.swift FRAME_DATA.csv OUTPUT_BASE\n", stderr); exit(2) }
let rows = try parseCSV(args[1])
let ids = ["case_045af32e","case_0c3b4823","case_bb7f216a"]
let w=1600, h=1250
let base=URL(fileURLWithPath:args[2])
var box=CGRect(x:0,y:0,width:w,height:h)
let pdf=base.appendingPathExtension("pdf")
let pdfCtx=CGContext(pdf as CFURL, mediaBox:nil, nil)!
pdfCtx.beginPage(mediaBox:&box);draw(pdfCtx,rows,ids,CGFloat(w),CGFloat(h));pdfCtx.endPDFPage();pdfCtx.closePDF()
let cs=CGColorSpaceCreateDeviceRGB()
let bmp=CGContext(data:nil,width:w,height:h,bitsPerComponent:8,bytesPerRow:0,space:cs,bitmapInfo:CGImageAlphaInfo.noneSkipLast.rawValue)!
draw(bmp,rows,ids,CGFloat(w),CGFloat(h))
let dest=CGImageDestinationCreateWithURL(base.appendingPathExtension("png") as CFURL, UTType.png.identifier as CFString, 1, nil)!
CGImageDestinationAddImage(dest,bmp.makeImage()!,nil);CGImageDestinationFinalize(dest)
let rootBase=base.deletingLastPathComponent().appendingPathComponent("TASK_TRANSFER_ROOT_CAUSE")
var rootBox=CGRect(x:0,y:0,width:1600,height:900)
let rootPDF=CGContext(rootBase.appendingPathExtension("pdf") as CFURL,mediaBox:nil,nil)!
rootPDF.beginPage(mediaBox:&rootBox);drawRootCause(rootPDF,1600,900);rootPDF.endPDFPage();rootPDF.closePDF()
let rootBMP=CGContext(data:nil,width:1600,height:900,bitsPerComponent:8,bytesPerRow:0,space:cs,bitmapInfo:CGImageAlphaInfo.noneSkipLast.rawValue)!
drawRootCause(rootBMP,1600,900)
let rootDest=CGImageDestinationCreateWithURL(rootBase.appendingPathExtension("png") as CFURL,UTType.png.identifier as CFString,1,nil)!
CGImageDestinationAddImage(rootDest,rootBMP.makeImage()!,nil);CGImageDestinationFinalize(rootDest)
