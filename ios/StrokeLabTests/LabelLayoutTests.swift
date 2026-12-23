import CoreGraphics
import Testing
@testable import StrokeLab

struct LabelLayoutTests {
    private let bounds = CGRect(x: 0, y: 0, width: 200, height: 400)
    private let size = CGSize(width: 14, height: 16)

    private func spots(_ centers: [CGPoint], radius: Double = 5) -> [CGRect] {
        let requests = centers.enumerated().map {
            LabelLayout.Request(id: "\($0)", anchor: $1, clearance: radius, size: size)
        }
        let obstacles = centers.map { LabelLayout.Obstacle(center: $0, radius: radius) }
        let spots = LabelLayout.spots(for: requests, avoiding: obstacles, in: bounds)
        return requests.compactMap { spots[$0.id]?.frame }
    }

    private func expectReadable(_ frames: [CGRect], around centers: [CGPoint], radius: Double = 5) {
        #expect(frames.count == centers.count)
        for (index, frame) in frames.enumerated() {
            #expect(bounds.contains(frame))
            #expect(frames[(index + 1)...].allSatisfy { !$0.intersects(frame) })
            for center in centers {
                let dx = max(frame.minX - center.x, 0, center.x - frame.maxX)
                let dy = max(frame.minY - center.y, 0, center.y - frame.maxY)
                #expect((dx * dx + dy * dy).squareRoot() >= radius - 1e-9)
            }
        }
    }

    @Test func aLoneBallIsLabelledOnTheRight() {
        let frame = spots([CGPoint(x: 100, y: 200)])[0]
        #expect(frame.minX > 105 && abs(frame.midY - 200) < 1e-9)
    }

    @Test func touchingBallsGetSeparateLabels() {
        let centers = [CGPoint(x: 100, y: 200), CGPoint(x: 110, y: 200), CGPoint(x: 105, y: 209)]
        expectReadable(spots(centers), around: centers)
    }

    @Test func labelsStayOnTheTableInTheCorners() {
        let centers = [CGPoint(x: 195, y: 6), CGPoint(x: 5, y: 395), CGPoint(x: 195, y: 395)]
        expectReadable(spots(centers), around: centers)
    }

    @Test func aWideTagSlidesToStayOnTheTable() {
        let anchor = CGPoint(x: 150, y: 200)
        let tag = LabelLayout.Request(id: "tag", anchor: anchor, clearance: 14, size: CGSize(width: 130, height: 22))
        let spot = LabelLayout.spots(for: [tag], avoiding: [.init(center: anchor, radius: 14)], in: bounds)["tag"]
        #expect(spot.map { bounds.contains($0.frame) } == true)
        #expect(spot.map { !$0.frame.contains(anchor) } == true)
    }

    @Test func labelsPreferToLeaveLinesUncovered() {
        let anchor = CGPoint(x: 60, y: 200)
        let line = LabelLayout.Line(start: anchor, end: CGPoint(x: 190, y: 200))
        let request = LabelLayout.Request(id: "ball", anchor: anchor, clearance: 5, size: size)
        let frame = LabelLayout.spots(for: [request], avoiding: [], lines: [line], in: bounds)["ball"]?.frame
        #expect(frame.map { $0.minY > 200 || $0.maxY < 200 || $0.maxX < 60 } == true)
    }

    /// Two touching balls near a rail with a wide tag beside them. A leader through the wrong ball or through
    /// a label names the wrong thing, so the lower ball is turned all the way around the upper one.
    @Test func aLeaderNeverCrossesAnotherBallOrLabel() {
        let leaders = stride(from: 0.0, to: 360, by: 15).map(checkLeaders).reduce(0, +)
        #expect(leaders > 10)
    }

    /// Returns how many labels needed a leader. The limit is the ball radius on the smallest phone.
    private func checkLeaders(turn: Double) -> Int {
        let upper = CGPoint(x: 130, y: 300), mark = CGPoint(x: 162, y: 297)
        let lower = CGPoint(x: upper.x + 11.5 * cos(turn * .pi / 180), y: upper.y + 11.5 * sin(turn * .pi / 180))
        let requests = [
            LabelLayout.Request(id: "upper", anchor: upper, clearance: 8, size: CGSize(width: 19, height: 17)),
            LabelLayout.Request(id: "lower", anchor: lower, clearance: 5, size: CGSize(width: 9, height: 17)),
            LabelLayout.Request(id: "tag", anchor: mark, clearance: 13, size: CGSize(width: 127, height: 17)),
        ]
        let spots = LabelLayout.spots(
            for: requests, avoiding: requests.map { .init(center: $0.anchor, radius: $0.clearance) },
            lines: [.init(start: CGPoint(x: 66, y: 170), end: upper), .init(start: mark, end: upper)],
            in: CGRect(x: 0, y: 0, width: 187, height: 373)
        )
        for request in requests {
            guard let leader = spots[request.id]?.leader else { continue }
            for step in 0...100 {
                let part = Double(step) / 100
                let point = CGPoint(x: leader.start.x + (leader.end.x - leader.start.x) * part,
                                    y: leader.start.y + (leader.end.y - leader.start.y) * part)
                for other in requests where other.id != request.id {
                    #expect(hypot(point.x - other.anchor.x, point.y - other.anchor.y) > 4.2, "\(request.id) crosses the ball of \(other.id)")
                    #expect(spots[other.id]?.frame.contains(point) == false, "\(request.id) crosses the label of \(other.id)")
                }
            }
        }
        return spots.values.count { $0.leader != nil }
    }

    @Test func coincidentMarkersGetSeparateLabels() {
        let centers = [CGPoint(x: 100, y: 200), CGPoint(x: 100, y: 200)]
        expectReadable(spots(centers, radius: 12), around: centers, radius: 12)
    }
}
