import SwiftUI

/// Everything drawn on the table at true scale. The same content draws the main table, the loupe and the
/// summary, each with its own geometry.
struct TableContent {
    let balls: [Ball]
    /// The ball the player shoots next: the target before comparing, the next ball after.
    let shooting: Int
    /// The ball the player wants to be in position for.
    let next: Int
    let cueStart: TablePoint?
    let placement: TablePoint?
    let reference: TablePoint?

    init(state: ChallengeState) {
        balls = state.balls
        shooting = state.isCompared ? state.current.next : state.current.target
        next = state.current.next
        cueStart = state.isCompared ? nil : state.current.cueStart
        placement = state.placement
        reference = state.reference
    }

    init(answer: TablePoint, to rackCase: RackCase) {
        balls = rackCase.remaining
        shooting = rackCase.next
        next = rackCase.next
        cueStart = nil
        placement = answer
        reference = rackCase.cueReference
    }

    struct SightLine {
        let start: TablePoint
        let end: TablePoint
    }

    /// The straight view from the player's cue ball to the next ball, once compared. It is not a predicted path.
    var playerLine: SightLine? { reference == nil ? nil : line(from: placement) }
    var referenceLine: SightLine? { line(from: reference) }

    private func line(from start: TablePoint?) -> SightLine? {
        guard let start, let end = balls.first(where: { $0.number == shooting })?.position else { return nil }
        return SightLine(start: start, end: end)
    }
}

struct TableDrawing: View {
    let content: TableContent
    let geometry: TableGeometry

    var body: some View {
        ZStack {
            TableBed(geometry: geometry)
            if let line = content.playerLine {
                path(line).stroke(Theme.player, lineWidth: 1.5)
            }
            if let line = content.referenceLine {
                path(line).stroke(Theme.reference, style: StrokeStyle(lineWidth: 1.5, dash: [5, 4]))
            }
            ForEach(content.balls, id: \.number) { ball in
                BallView(ball: ball, radius: geometry.ballRadius, isShooting: ball.number == content.shooting)
                    .position(geometry.screen(ball.position))
                    .transition(.opacity)
            }
            if let start = content.cueStart {
                StartingCueBall(radius: geometry.ballRadius, isVacated: content.placement != nil)
                    .position(geometry.screen(start))
                    .transition(.opacity)
            }
            if let reference = content.reference {
                ReferenceMark(radius: geometry.ballRadius)
                    .position(geometry.screen(reference))
                    .transition(.opacity)
            }
            if let placement = content.placement {
                PlayerMark(radius: geometry.ballRadius)
                    .position(geometry.screen(placement))
            }
        }
    }

    private func path(_ line: TableContent.SightLine) -> Path {
        Path { path in
            path.move(to: geometry.screen(line.start))
            path.addLine(to: geometry.screen(line.end))
        }
    }
}

// MARK: - Table

private struct TableBed: View {
    let geometry: TableGeometry

    var body: some View {
        Canvas { context, _ in
            let cloth = geometry.cloth
            let scale = geometry.scale
            let cushions = cloth.insetBy(dx: -TableSpec.cushion * scale, dy: -TableSpec.cushion * scale)

            context.fill(Path(roundedRect: geometry.outline, cornerRadius: TableSpec.frame * scale, style: .continuous), with: .color(Theme.frame))
            context.fill(Path(cushions), with: .color(Theme.cushion))
            context.fill(Path(cloth), with: .color(Theme.cloth))
            context.stroke(grid, with: .color(Theme.chalk.opacity(0.13)), lineWidth: 1)
            for pocket in TableSpec.pockets {
                context.fill(circle(at: geometry.screen(pocket), radius: TableSpec.pocketRadius * scale), with: .color(Theme.pocket))
            }
            for sight in sights {
                context.fill(diamond(at: sight, radius: max(1.5, 0.035 * scale)), with: .color(Theme.chalk.opacity(0.8)))
            }
        }
        .accessibilityHidden(true)
    }

    private var grid: Path {
        Path { path in
            for x in stride(from: 1, to: TableSpec.length, by: 1) {
                path.move(to: geometry.screen(TablePoint(x: x, y: 0)))
                path.addLine(to: geometry.screen(TablePoint(x: x, y: TableSpec.width)))
            }
            for y in stride(from: 1, to: TableSpec.width, by: 1) {
                path.move(to: geometry.screen(TablePoint(x: 0, y: y)))
                path.addLine(to: geometry.screen(TablePoint(x: TableSpec.length, y: y)))
            }
        }
    }

    /// The diamonds inlaid in the rails. There is none at a pocket.
    private var sights: [CGPoint] {
        let inset = (TableSpec.frame + TableSpec.cushion) / 2
        let long = [1.0, 2, 3, 5, 6, 7].flatMap { x in
            [-inset, TableSpec.width + inset].map { TablePoint(x: x, y: $0) }
        }
        let short = [1.0, 2, 3].flatMap { y in
            [-inset, TableSpec.length + inset].map { TablePoint(x: $0, y: y) }
        }
        return (long + short).map(geometry.screen)
    }

    private func circle(at center: CGPoint, radius: Double) -> Path {
        Path(ellipseIn: CGRect(x: center.x - radius, y: center.y - radius, width: 2 * radius, height: 2 * radius))
    }

    private func diamond(at center: CGPoint, radius: Double) -> Path {
        Path { path in
            path.addLines([
                CGPoint(x: center.x, y: center.y - radius), CGPoint(x: center.x + radius, y: center.y),
                CGPoint(x: center.x, y: center.y + radius), CGPoint(x: center.x - radius, y: center.y),
            ])
            path.closeSubpath()
        }
    }
}
