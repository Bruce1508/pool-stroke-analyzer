import SwiftUI
import Testing
@testable import StrokeLab

@MainActor
struct TableDrawingTests {
    private let mine = TablePoint(x: 5, y: 3)

    private func compared() throws -> ChallengeState {
        var state = ChallengeState(study: try Samples.study())
        state.place(mine)
        state.compare()
        return state
    }

    @Test func beforeComparingOnlyTheShotIsShown() throws {
        var state = ChallengeState(study: try Samples.study())
        state.place(mine)
        let content = TableContent(state: state)
        #expect(content.shooting == 1 && content.next == 2)
        #expect(content.cueStart == TablePoint(x: 4, y: 2))
        #expect(content.placement == mine && content.reference == nil)
        #expect(content.playerLine == nil && content.referenceLine == nil)
    }

    @Test func comparingShowsBothMarksAndTheNextBall() throws {
        let state = try compared()
        for content in [TableContent(state: state), TableContent(answer: mine, to: state.current)] {
            #expect(content.shooting == 2)
            #expect(content.cueStart == nil)
            #expect(content.placement == mine && content.reference == TablePoint(x: 2, y: 3))
            #expect(content.playerLine?.start == mine && content.playerLine?.end == TablePoint(x: 1.5, y: 2.5))
            #expect(content.referenceLine?.start == TablePoint(x: 2, y: 3))
        }
    }

    /// Reads real pixels: the ring to the right of the player's ball, and the center of the reference.
    @Test func bothMarksAreDrawnInTheirOwnColors() throws {
        let geometry = TableGeometry(fitting: CGSize(width: 234, height: 434))
        let drawing = TableDrawing(content: TableContent(state: try compared()), geometry: geometry).frame(width: 234, height: 434)
        let image = try #require(ImageRenderer(content: drawing).cgImage)
        let ring = geometry.screen(mine)
        let beside = CGPoint(x: ring.x + geometry.ballRadius + TableMetrics.markGap, y: ring.y)
        #expect(try distance(image.pixel(at: beside), Theme.player) < 0.12)
        #expect(try distance(image.pixel(at: geometry.screen(TablePoint(x: 2, y: 3))), Theme.reference) < 0.05)
    }

    @Test(arguments: [UIUserInterfaceStyle.light, .dark])
    func textStandsOutFromWhatIsBehindIt(style: UIUserInterfaceStyle) {
        let pairs = [
            (Theme.ink, Theme.paper), (Theme.mutedInk, Theme.paper), (Theme.alert, Theme.paper), (Theme.chalk, Theme.cloth),
            (Theme.onMark, Theme.chalk), (Theme.onMark, Theme.player), (Theme.onMark, Theme.reference),
            (Theme.onAction, Color("AccentColor")),
        ]
        for (index, pair) in pairs.enumerated() {
            let light = [pair.0, pair.1].map { luminance($0, style) }.sorted()
            #expect((light[1] + 0.05) / (light[0] + 0.05) >= 4.5, "pair \(index)")
        }
    }

    private func components(_ color: Color, _ style: UIUserInterfaceStyle = .light) -> [Double] {
        var red = CGFloat.zero, green = CGFloat.zero, blue = CGFloat.zero
        UIColor(color).resolvedColor(with: UITraitCollection(userInterfaceStyle: style)).getRed(&red, green: &green, blue: &blue, alpha: nil)
        return [red, green, blue]
    }

    /// Relative luminance as defined by WCAG 2.
    private func luminance(_ color: Color, _ style: UIUserInterfaceStyle) -> Double {
        let linear = components(color, style).map { $0 <= 0.04045 ? $0 / 12.92 : pow(($0 + 0.055) / 1.055, 2.4) }
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]
    }

    private func distance(_ pixel: [Double], _ color: Color) -> Double {
        zip(pixel, components(color)).map { abs($0 - $1) }.max() ?? 1
    }
}

private extension CGImage {
    /// The red, green and blue of one pixel of an image drawn at scale 1.
    func pixel(at point: CGPoint) throws -> [Double] {
        var bytes = [UInt8](repeating: 0, count: 4)
        let context = try #require(CGContext(
            data: &bytes, width: 1, height: 1, bitsPerComponent: 8, bytesPerRow: 4,
            space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue
        ))
        context.draw(self, in: CGRect(x: -point.x.rounded(.down), y: point.y.rounded(.down) + 1 - Double(height),
                                      width: Double(width), height: Double(height)))
        return bytes[..<3].map { Double($0) / 255 }
    }
}
