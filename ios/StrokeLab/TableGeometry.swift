import CoreGraphics

/// A position in diamond units, measured at the cushion noses: x runs from the head rail (0) to the foot
/// rail (8), y from the left rail (0) to the right rail (4). See docs/ARCHITECTURE.md.
struct TablePoint: Codable, Hashable, Sendable {
    var x: Double
    var y: Double

    func distance(to other: TablePoint) -> Double {
        hypot(x - other.x, y - other.y)
    }
}

/// Schematic table dimensions in diamond units, shared by validation, hit testing and drawing.
/// They are interface approximations, not equipment measurements.
enum TableSpec {
    static let length = 8.0
    static let width = 4.0
    static let ballRadius = 0.09
    static let pocketRadius = 0.17
    static let cushion = 0.12
    static let frame = 0.34
    static let outerWidth = width + 2 * frame
    static let outerLength = length + 2 * frame

    static let pockets = [0.0, length / 2, length].flatMap { x in
        [0.0, width].map { TablePoint(x: x, y: $0) }
    }
}

/// Why the cue ball cannot rest at a point.
enum PlacementIssue: Hashable {
    case offTable
    case inPocket
    case touchesBall(Int)
}

/// Maps diamond units to screen points on an upright table with the head rail at the bottom.
struct TableGeometry {
    /// Screen position of the top left corner of the playing surface.
    var origin: CGPoint
    /// Screen points per diamond.
    var scale: Double

    init(origin: CGPoint, scale: Double) {
        self.origin = origin
        self.scale = scale
    }

    /// The largest table, frame included, centred in `size`.
    init(fitting size: CGSize) {
        scale = max(0, min(size.width / TableSpec.outerWidth, size.height / TableSpec.outerLength))
        origin = CGPoint(
            x: (size.width - TableSpec.width * scale) / 2,
            y: (size.height - TableSpec.length * scale) / 2
        )
    }

    var cloth: CGRect {
        CGRect(x: origin.x, y: origin.y, width: TableSpec.width * scale, height: TableSpec.length * scale)
    }

    /// The cloth with its rails.
    var outline: CGRect {
        cloth.insetBy(dx: -TableSpec.frame * scale, dy: -TableSpec.frame * scale)
    }

    var ballRadius: Double { TableSpec.ballRadius * scale }

    func screen(_ point: TablePoint) -> CGPoint {
        CGPoint(x: origin.x + point.y * scale, y: origin.y + (TableSpec.length - point.x) * scale)
    }

    func table(_ point: CGPoint) -> TablePoint {
        TablePoint(x: TableSpec.length - (point.y - origin.y) / scale, y: (point.x - origin.x) / scale)
    }

    /// The same table enlarged so that `point` lands on `target`, for the loupe.
    func magnified(by factor: Double, placing point: TablePoint, at target: CGPoint) -> TableGeometry {
        let zoom = scale * factor
        return TableGeometry(
            origin: CGPoint(x: target.x - point.y * zoom, y: target.y - (TableSpec.length - point.x) * zoom),
            scale: zoom
        )
    }
}

extension TableSpec {
    /// Absorbs rounding in decimal coordinates, so balls written exactly one diameter apart are legal.
    private static let tolerance = 1e-9

    /// The first reason a ball cannot rest at `point` among `balls`, or nil when it can.
    static func issue(at point: TablePoint, among balls: [Ball]) -> PlacementIssue? {
        let rows = ballRadius - tolerance ... length - ballRadius + tolerance
        let columns = ballRadius - tolerance ... width - ballRadius + tolerance
        guard rows.contains(point.x), columns.contains(point.y) else { return .offTable }
        guard pockets.allSatisfy({ $0.distance(to: point) >= pocketRadius }) else { return .inPocket }
        let touched = balls.first { $0.position.distance(to: point) < 2 * ballRadius - tolerance }
        return touched.map { .touchesBall($0.number) }
    }
}
