import SwiftUI

/// Upright names beside the balls and marks. The table cannot grow with the text size, so labels stop
/// growing where they would start to cover it.
struct TableLabels: View {
    let content: TableContent
    let geometry: TableGeometry
    let referenceTag: String
    /// While the player drags, labels hold still instead of dodging the mark.
    let isDragging: Bool

    @ScaledMetric(relativeTo: .footnote) private var scaledSize = 14
    private var fontSize: Double { min(scaledSize, 19) }

    private struct Item: Identifiable {
        let text: String
        let fill: Color?
        let request: LabelLayout.Request
        var id: String { request.id }
    }

    var body: some View {
        let items = items
        let spots = LabelLayout.spots(
            for: items.map(\.request),
            avoiding: obstacles,
            lines: sightLines,
            in: geometry.cloth.insetBy(dx: 2, dy: 2)
        )
        ZStack {
            ForEach(items) { item in
                if let spot = spots[item.id] {
                    if let leader = spot.leader { path(leader).stroke(item.fill ?? Theme.chalk, lineWidth: 1) }
                    label(item).position(x: spot.frame.midX, y: spot.frame.midY)
                }
            }
        }
        .accessibilityHidden(true)
    }

    private func label(_ item: Item) -> some View {
        Text(item.text)
            .font(.system(size: fontSize, weight: .semibold)) // unslop-anything-ignore fixed-text-size
            .foregroundStyle(item.fill == nil ? Theme.chalk : Theme.onMark)
            .fixedSize()
            .frame(width: item.request.size.width, height: item.request.size.height)
            .background {
                if let fill = item.fill {
                    RoundedRectangle(cornerRadius: 5, style: .continuous).fill(fill)
                }
            }
    }

    private func path(_ line: LabelLayout.Line) -> Path {
        Path { path in
            path.move(to: line.start)
            path.addLine(to: line.end)
        }
    }

    /// Ball numbers first, so they keep their places when the marks and their tags appear.
    private var items: [Item] {
        let radius = geometry.ballRadius
        let nextFirst = content.balls.sorted { $0.number == content.next && $1.number != content.next }
        var items = nextFirst.map { ball in
            item("ball \(ball.number)", ball.label, ball.number == content.next ? Theme.chalk : nil, ball.position,
                 TableMetrics.clearance(ball: radius, isShooting: ball.number == content.shooting))
        }
        if let reference = content.reference {
            if let placement = content.placement {
                items.append(item("you", "You", Theme.player, placement, TableMetrics.clearance(player: radius)))
            }
            items.append(item("reference", referenceTag, Theme.reference, reference, TableMetrics.clearance(reference: radius)))
        }
        return items
    }

    private func item(_ id: String, _ text: String, _ fill: Color?, _ point: TablePoint, _ clearance: Double) -> Item {
        let font = UIFont.systemFont(ofSize: fontSize, weight: .semibold)
        let measured = (text as NSString).size(withAttributes: [.font: font])
        let padding = fill == nil ? 0.0 : 5.0
        let size = CGSize(width: ceil(measured.width) + 2 * padding, height: ceil(measured.height))
        return Item(text: text, fill: fill, request: .init(id: id, anchor: geometry.screen(point), clearance: clearance, size: size))
    }

    private var sightLines: [LabelLayout.Line] {
        [content.playerLine, content.referenceLine].compactMap(\.self).map {
            LabelLayout.Line(start: geometry.screen($0.start), end: geometry.screen($0.end))
        }
    }

    private var obstacles: [LabelLayout.Obstacle] {
        let radius = geometry.ballRadius
        var obstacles = content.balls.map {
            LabelLayout.Obstacle(center: geometry.screen($0.position),
                                 radius: TableMetrics.clearance(ball: radius, isShooting: $0.number == content.shooting))
        }
        obstacles += TableSpec.pockets.map {
            LabelLayout.Obstacle(center: geometry.screen($0), radius: TableSpec.pocketRadius * geometry.scale)
        }
        if let start = content.cueStart {
            obstacles.append(.init(center: geometry.screen(start), radius: radius + 1))
        }
        if let placement = content.placement, !isDragging {
            obstacles.append(.init(center: geometry.screen(placement), radius: TableMetrics.clearance(player: radius)))
        }
        if let reference = content.reference {
            obstacles.append(.init(center: geometry.screen(reference), radius: TableMetrics.clearance(reference: radius)))
        }
        return obstacles
    }
}
