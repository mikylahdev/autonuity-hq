// AUTONUITY HQ · Desktop icon renderer (Thu Dec 17, 2026, at the founder's request:
// "make me a new desktop shortcut icon for HQ ... so it has the logo and beautiful mountains or stars").
//
// It makes one full-bleed square picture; macOS rounds it into the app-icon shape itself, as it does today.
//   * Behind: the HQ night scenery (Brand_Assets/Scenery), cropped square and scaled.
//   * In front: the official North Star symbol file, scaled only, kept square on its own navy-to-blue
//     background, with the HQ Today header's halo, glow and 1 px line behind and around it
//     (hq.css: .hero-mark .halo and .hero-mark img). Nothing in the symbol is redrawn, recoloured or cropped.
//
// Usage: render_icon --scenery F --symbol F --out F.png [--size 1024] [--crop x,y,side]
//                    [--tile 0.43] [--cy 0.39] [--halo 1] [--stars 0] [--sky 0]
import Foundation
import CoreGraphics
import ImageIO
import UniformTypeIdentifiers

struct Opts {
    var scenery = "", symbol = "", out = ""
    var size = 1024
    var crop = CGRect.zero      // in scenery pixels, top-left origin; zero = the top-left square
    var tile: CGFloat = 0.43    // symbol width, as a fraction of the icon
    var cy: CGFloat = 0.39      // symbol centre, as a fraction from the top
    var halo: CGFloat = 1       // strength of the halo and glow (1 = as in the HQ header)
    var stars = 0               // a few extra faint stars in the sky above the mountains
    var sky: CGFloat = 0        // darken the top of the sky (0 = untouched)
}

func parse() -> Opts {
    var o = Opts()
    var it = CommandLine.arguments.dropFirst().makeIterator()
    while let k = it.next() {
        guard let v = it.next() else { fatalError("missing value for \(k)") }
        switch k {
        case "--scenery": o.scenery = v
        case "--symbol": o.symbol = v
        case "--out": o.out = v
        case "--size": o.size = Int(v)!
        case "--crop":
            let p = v.split(separator: ",").map { CGFloat(Double($0)!) }
            o.crop = CGRect(x: p[0], y: p[1], width: p[2], height: p[2])
        case "--tile": o.tile = CGFloat(Double(v)!)
        case "--cy": o.cy = CGFloat(Double(v)!)
        case "--halo": o.halo = CGFloat(Double(v)!)
        case "--stars": o.stars = Int(v)!
        case "--sky": o.sky = CGFloat(Double(v)!)
        default: fatalError("unknown option \(k)")
        }
    }
    return o
}

func load(_ path: String) -> CGImage {
    guard let src = CGImageSourceCreateWithURL(URL(fileURLWithPath: path) as CFURL, nil),
          let img = CGImageSourceCreateImageAtIndex(src, 0, nil) else { fatalError("cannot read \(path)") }
    return img
}

let o = parse()
let scenery = load(o.scenery)
let symbol = load(o.symbol)
let N = o.size
let S = CGFloat(N)
let srgb = CGColorSpace(name: CGColorSpace.sRGB)!
guard let ctx = CGContext(data: nil, width: N, height: N, bitsPerComponent: 8, bytesPerRow: 0, space: srgb,
                          bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else { fatalError("context") }
ctx.interpolationQuality = .high
ctx.translateBy(x: 0, y: S); ctx.scaleBy(x: 1, y: -1)   // top-left coordinates from here on

func rgba(_ r: CGFloat, _ g: CGFloat, _ b: CGFloat, _ a: CGFloat) -> CGColor {
    CGColor(colorSpace: srgb, components: [r / 255, g / 255, b / 255, a])!
}
func drawImage(_ img: CGImage, _ r: CGRect) {
    ctx.saveGState()
    ctx.translateBy(x: r.minX, y: r.maxY); ctx.scaleBy(x: 1, y: -1)
    ctx.draw(img, in: CGRect(origin: .zero, size: r.size))
    ctx.restoreGState()
}

// 1. The scenery, square, filling the icon.
let side = CGFloat(min(scenery.width, scenery.height))
let crop = (o.crop == .zero ? CGRect(x: 0, y: 0, width: side, height: side) : o.crop).integral
guard let sc = scenery.cropping(to: crop) else { fatalError("crop outside the scenery") }
drawImage(sc, CGRect(x: 0, y: 0, width: S, height: S))

if o.sky > 0 {   // a gentle deepening of the upper sky, so the symbol's glow reads
    let g = CGGradient(colorsSpace: srgb, colors: [rgba(2, 8, 22, o.sky), rgba(2, 8, 22, 0)] as CFArray, locations: [0, 1])!
    ctx.drawLinearGradient(g, start: CGPoint(x: 0, y: 0), end: CGPoint(x: 0, y: S * 0.55), options: [])
}

// 2. A few extra faint stars in the sky (deterministic).
var seed: UInt64 = 20_261_217
func rnd() -> CGFloat {
    seed = seed &* 6_364_136_223_846_793_005 &+ 1_442_695_040_888_963_407
    return CGFloat((seed >> 33) & 0xFF_FFFF) / CGFloat(0xFF_FFFF)
}
let k = S / 1024
for _ in 0..<o.stars {
    let x = rnd() * S, y = pow(rnd(), 1.5) * S * 0.5
    let m = rnd(), a = 0.30 + 0.55 * rnd()
    let r = (0.7 + 1.5 * m * m * m) * k
    let g = CGGradient(colorsSpace: srgb,
                       colors: [rgba(232, 246, 255, a), rgba(150, 210, 255, a * 0.30), rgba(150, 210, 255, 0)] as CFArray,
                       locations: [0, 0.4, 1])!
    ctx.drawRadialGradient(g, startCenter: CGPoint(x: x, y: y), startRadius: 0,
                           endCenter: CGPoint(x: x, y: y), endRadius: r * 3, options: [])
}

// 3. The symbol's halo, glow and line, as in the HQ header (.hero-mark at 212 px), scaled.
let T = (o.tile * S).rounded()
let c = CGPoint(x: S / 2, y: (o.cy * S).rounded())
let tile = CGRect(x: (c.x - T / 2).rounded(), y: (c.y - T / 2).rounded(), width: T, height: T)
let f = T / 212
let h = o.halo
let haloG = CGGradient(colorsSpace: srgb,
                       colors: [rgba(128, 212, 247, 0.46 * h), rgba(3, 134, 205, 0.16 * h), rgba(3, 134, 205, 0)] as CFArray,
                       locations: [0, 0.58, 1])!
ctx.drawRadialGradient(haloG, startCenter: c, startRadius: 0, endCenter: c, endRadius: 0.86 * T, options: [])

ctx.saveGState()   // box-shadow: 0 30px 80px -24px rgba(var(--logo),.75)  (offsets are in device space: y up)
ctx.setShadow(offset: CGSize(width: 0, height: -30 * f), blur: 80 * f, color: rgba(3, 134, 205, min(1, 0.75 * h)))
ctx.setFillColor(rgba(3, 134, 205, 1))
ctx.fill(tile.insetBy(dx: 24 * f, dy: 24 * f))
ctx.restoreGState()
ctx.saveGState()   // box-shadow: 0 0 60px rgba(var(--ib),.12)
ctx.setShadow(offset: .zero, blur: 60 * f, color: rgba(128, 212, 247, min(1, 0.12 * h)))
ctx.setFillColor(rgba(3, 134, 205, 1))
ctx.fill(tile)
ctx.restoreGState()

let lw = max(0.75, f)   // box-shadow: 0 0 0 1px var(--line-2)
ctx.setStrokeColor(rgba(128, 212, 247, 0.30))
ctx.setLineWidth(lw)
ctx.stroke(tile.insetBy(dx: -lw / 2, dy: -lw / 2))

// 4. The official symbol, scaled only.
drawImage(symbol, tile)

guard let img = ctx.makeImage(),
      let dst = CGImageDestinationCreateWithURL(URL(fileURLWithPath: o.out) as CFURL, UTType.png.identifier as CFString, 1, nil)
else { fatalError("output") }
CGImageDestinationAddImage(dst, img, nil)
guard CGImageDestinationFinalize(dst) else { fatalError("write \(o.out)") }
print("wrote \(o.out) \(N)x\(N) tile \(Int(T)) at y \(Int(c.y))")
