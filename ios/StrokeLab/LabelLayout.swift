import CoreGraphics
import Foundation

/// Finds a readable spot for each label around the thing it names, without covering balls, markers or
/// other labels. Pure and deterministic, so the same table always gets the same labels.
enum LabelLayout {
    struct Request {
        let id: String
        let anchor: CGPoint
        /// Radius around the anchor that the label must leave free.
        let clearance: Double
        let size: CGSize
    }

    struct Obstacle {
        let center: CGPoint
        let radius: Double
    }

    /// A line that labels should leave visible when they have another choice.
    struct Line {
        let start: CGPoint
        let end: CGPoint
    }

    struct Spot {
        let frame: CGRect
        /// A line back to the thing it names, for a label that sits away from it.
        let leader: Line?
    }

    /// Right first, then the other sides, then the diagonals. Degrees clockwise from the right on screen.
    private static let angles = [0.0, 180, 270, 90, 315, 45, 225, 135]
    private static let gaps = [3.0, 12, 24, 40]

    /// Places labels in order: earlier requests get the better spots.
    static func spots(
        for requests: [Request], avoiding obstacles: [Obstacle], lines: [Line] = [], in bounds: CGRect
    ) -> [String: Spot] {
        var placed: [String: Spot] = [:]
        var lines = lines
        for request in requests {
            let candidates = gaps.enumerated().flatMap { tier, gap in
                angles.enumerated().map { rank, angle in
                    let frame = frame(for: request, angle: angle, gap: gap).slid(into: bounds)
                    let leader = tier > 0 ? leader(from: request, to: frame) : nil
                    let taken = placed.values.map(\.frame)
                    let blocked = faults(of: frame, obstacles: obstacles, taken: taken)
                        + (leader.map { faults(of: $0, from: request.anchor, obstacles: obstacles, taken: taken) } ?? 0)
                    let cost = blocked * 1_000 + lines.count { $0.crosses(frame) } * 100 + tier * 10 + rank
                    return (spot: Spot(frame: frame, leader: leader), cost: cost)
                }
            }
            let best = candidates.min { $0.cost < $1.cost }?.spot
            placed[request.id] = best
            if let leader = best?.leader { lines.append(leader) }
        }
        return placed
    }

    /// The frame whose nearest edge is `gap` beyond the clearance circle in the given direction.
    private static func frame(for request: Request, angle: Double, gap: Double) -> CGRect {
        let direction = CGVector(dx: cos(angle * .pi / 180), dy: sin(angle * .pi / 180))
        let reach = request.clearance + gap
        let center = CGPoint(
            x: request.anchor.x + direction.dx * reach + direction.dx.unit * request.size.width / 2,
            y: request.anchor.y + direction.dy * reach + direction.dy.unit * request.size.height / 2
        )
        return CGRect(x: center.x - request.size.width / 2, y: center.y - request.size.height / 2,
                      width: request.size.width, height: request.size.height)
    }

    /// From the edge of the clearance circle to the nearest point of the label.
    private static func leader(from request: Request, to frame: CGRect) -> Line {
        let end = frame.nearest(to: request.anchor)
        let part = request.clearance / max(end.distance(to: request.anchor), request.clearance)
        return Line(start: request.anchor.moved(part, towards: end), end: end)
    }

    /// Balls, marks and labels that a label would cover. Each costs far more than a covered line,
    /// distance or an unusual side.
    private static func faults(of frame: CGRect, obstacles: [Obstacle], taken: [CGRect]) -> Int {
        obstacles.count { frame.nearest(to: $0.center).distance(to: $0.center) < $0.radius }
            + taken.count { $0.insetBy(dx: -2, dy: -1).intersects(frame) }
    }

    /// Things a leader would run through. One that only leads away from a neighbour is fine.
    private static func faults(of leader: Line, from anchor: CGPoint, obstacles: [Obstacle], taken: [CGRect]) -> Int {
        let points = Line(start: anchor, end: leader.end).points
        return obstacles.count { obstacle in
            let start = anchor.distance(to: obstacle.center)
            return start > 0 && points.contains { $0.distance(to: obstacle.center) < min(obstacle.radius, start * 0.9) }
        } + taken.count { frame in points.contains(where: frame.contains) }
    }
}

private extension CGRect {
    func nearest(to point: CGPoint) -> CGPoint {
        CGPoint(x: min(max(point.x, minX), maxX), y: min(max(point.y, minY), maxY))
    }

    /// Moved the least distance that puts it inside `bounds`.
    func slid(into bounds: CGRect) -> CGRect {
        offsetBy(dx: max(bounds.minX - minX, 0) + min(bounds.maxX - maxX, 0),
                 dy: max(bounds.minY - minY, 0) + min(bounds.maxY - maxY, 0))
    }
}

private extension LabelLayout.Line {
    /// Points along the line, closer together than a ball is wide or a label is tall.
    var points: [CGPoint] {
        let steps = max(1, Int(start.distance(to: end) / 2))
        return (0...steps).map { start.moved(Double($0) / Double(steps), towards: end) }
    }

    func crosses(_ frame: CGRect) -> Bool { points.contains(where: frame.contains) }
}

private extension CGPoint {
    func distance(to other: CGPoint) -> Double { hypot(other.x - x, other.y - y) }

    /// The point a given part of the way to another point.
    func moved(_ part: Double, towards end: CGPoint) -> CGPoint {
        CGPoint(x: x + (end.x - x) * part, y: y + (end.y - y) * part)
    }
}

private extension CGFloat {
    /// -1, 0 or 1, treating the rounding of cos and sin at right angles as 0.
    var unit: CGFloat { abs(self) < 1e-6 ? 0 : (self > 0 ? 1 : -1) }
}
