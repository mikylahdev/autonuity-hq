// AUTONUITY™ HQ · makes the HQ app icon and favicon sizes from the founder's own artwork,
// 01_Company_Brain/Brand_Assets/Originals/Aurora North Star HQ icon.png (Fri Dec 18, 2026, at the founder's request:
// "Update our desktop icon and favicon to the attached").
// The artwork is scaled only. Its rounded card is found from its transparency; loose specks outside the card are cleared.
//   --mode app      the card fills 824 of 1024 (the macOS app-icon grid), centred on a transparent square
//   --mode favicon  the card fills the whole square, so it stays legible at 16 and 32 pixels
// Usage: render_aurora_icon --in art.png --mode app|favicon --size N --out file.png
import Foundation
import CoreGraphics
import ImageIO
import UniformTypeIdentifiers

var a: [String: String] = [:]
var i = 1
let args = CommandLine.arguments
while i + 1 < args.count { a[args[i]] = args[i + 1]; i += 2 }
guard let inp = a["--in"], let mode = a["--mode"], let sizeS = a["--size"], let size = Int(sizeS), let out = a["--out"],
      let src = CGImageSourceCreateWithURL(URL(fileURLWithPath: inp) as CFURL, nil),
      let img = CGImageSourceCreateImageAtIndex(src, 0, nil) else { fputs("usage or unreadable input\n", stderr); exit(2) }

let w = img.width, h = img.height
let cs = CGColorSpace(name: CGColorSpace.sRGB)!
let info = CGImageAlphaInfo.premultipliedLast.rawValue
let ctx = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w * 4, space: cs, bitmapInfo: info)!
ctx.draw(img, in: CGRect(x: 0, y: 0, width: w, height: h))
let px = ctx.data!.bindMemory(to: UInt8.self, capacity: w * h * 4)

// The card: rows and columns where most pixels are nearly opaque.
func solidRow(_ y: Int) -> Bool { var n = 0; for x in 0..<w where px[(y * w + x) * 4 + 3] > 230 { n += 1 }; return n > w / 3 }
func solidCol(_ x: Int) -> Bool { var n = 0; for y in 0..<h where px[(y * w + x) * 4 + 3] > 230 { n += 1 }; return n > h / 3 }
var top = 0; while top < h && !solidRow(top) { top += 1 }
var bot = h - 1; while bot > 0 && !solidRow(bot) { bot -= 1 }
var lef = 0; while lef < w && !solidCol(lef) { lef += 1 }
var rig = w - 1; while rig > 0 && !solidCol(rig) { rig -= 1 }
guard top < bot, lef < rig else { fputs("no card found\n", stderr); exit(3) }

// Clear specks: keep only pixels within a soft margin (the card's outer glow) of the card's rounded rectangle.
let card = CGRect(x: lef, y: top, width: rig - lef + 1, height: bot - top + 1)
let radius = min(card.width, card.height) * 0.2
let glow = 14.0
for y in 0..<h {
    for x in 0..<w {
        let fx = Double(x) + 0.5, fy = Double(y) + 0.5
        let cx = min(max(fx, card.minX + radius), card.maxX - radius)
        let cy = min(max(fy, card.minY + radius), card.maxY - radius)
        let d = hypot(fx - cx, fy - cy) - radius          // distance outside the rounded card (negative inside)
        if d <= 0 { continue }
        let k = d >= glow ? 0.0 : 1.0 - d / glow
        let o = (y * w + x) * 4
        for c in 0..<4 { px[o + c] = UInt8(Double(px[o + c]) * k) }
    }
}
let clean = ctx.makeImage()!
// Bitmap rows run top-down in memory; CGImage keeps that order, so the card rectangle maps directly when cropping.
let pad = glow
// --mode fullbleed (Fri Dec 18, 2026, after the founder saw a grey frame on the Desktop): macOS 26 puts an app icon that
// leaves see-through margins on a grey plate, and rounds an icon that fills its square itself. So the card fills the
// whole square, and the corners outside it take the card's own navy, so the Mac's rounding shows no seam.
let full = mode == "fullbleed"
let tile = mode == "favicon" ? card.insetBy(dx: -2, dy: -2) : full ? card.insetBy(dx: 3, dy: 3) : card.insetBy(dx: -pad, dy: -pad)
guard let cropped = clean.cropping(to: tile.integral) else { exit(4) }

let S = CGFloat(size)
let octx = CGContext(data: nil, width: size, height: size, bitsPerComponent: 8, bytesPerRow: size * 4, space: cs, bitmapInfo: info)!
octx.interpolationQuality = .high
if full {
    // The navy just inside the card's top edge, at its middle.
    let o = ((Int(card.minY) + Int(card.height * 0.06)) * w + Int(card.midX) - Int(card.width * 0.2)) * 4
    let a = max(Double(px[o + 3]), 1) / 255
    octx.setFillColor(red: Double(px[o]) / 255 / a, green: Double(px[o + 1]) / 255 / a, blue: Double(px[o + 2]) / 255 / a, alpha: 1)
    octx.fill(CGRect(x: 0, y: 0, width: S, height: S))
}
let k = full ? max(S / tile.width, S / tile.height) : 1     // fullbleed covers the square: scaled only, the same in both directions
let span = mode == "favicon" ? S : full ? tile.width * k : S * 824.0 / 1024.0 * (tile.width / card.width)
let tall = full ? tile.height * k : span * tile.height / tile.width   // scaled only: the artwork keeps its proportions
let r = CGRect(x: (S - span) / 2, y: (S - tall) / 2, width: span, height: tall)
octx.draw(cropped, in: r)
let dst = CGImageDestinationCreateWithURL(URL(fileURLWithPath: out) as CFURL, UTType.png.identifier as CFString, 1, nil)!
CGImageDestinationAddImage(dst, octx.makeImage()!, nil)
guard CGImageDestinationFinalize(dst) else { exit(5) }
print("card \(Int(card.minX)),\(Int(card.minY)) \(Int(card.width))x\(Int(card.height)) -> \(out)")
