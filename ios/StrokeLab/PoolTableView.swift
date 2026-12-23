import SwiftUI

/// The interactive table: tap or drag to place the cue ball, with a loupe above the finger.
struct PoolTableView: View {
    let state: ChallengeState
    let place: (TablePoint) -> Void
    let nudge: (_ x: Double, _ y: Double) -> Void
    let placeInMiddle: () -> Void

    /// Set while a finger is down. SwiftUI resets it even when the system cancels the touch.
    @GestureState private var isPressing = false
    /// Where the drag points, which can be a spot the cue ball cannot take.
    @State private var pointer: TablePoint?
    /// Keeps the mark from jumping to the finger when the player picks it up off-centre.
    @State private var grip: CGSize?

    var body: some View {
        let content = TableContent(state: state)
        GeometryReader { proxy in
            let geometry = TableGeometry(fitting: proxy.size)
            ZStack {
                TableDrawing(content: content, geometry: geometry)
                TableLabels(content: content, geometry: geometry, referenceTag: state.study.referenceTag,
                            isDragging: pointer != nil)
                spokenTable(content: content, geometry: geometry)
                if let pointer, !state.isCompared {
                    Loupe(content: content, geometry: geometry, pointer: pointer, isBlocked: state.issue(at: pointer) != nil,
                          width: proxy.size.width, visibleTop: max(0, -proxy.frame(in: .scrollView).minY))
                }
            }
            .contentShape(Path(geometry.outline))
            .highPriorityGesture(drag(in: geometry), isEnabled: !state.isCompared)
        }
        .onChange(of: isPressing) { if !isPressing { release() } }
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("table")
    }

    private func drag(in geometry: TableGeometry) -> some Gesture {
        DragGesture(minimumDistance: 0)
            .updating($isPressing) { _, isPressing, _ in isPressing = true }
            .onChanged { value in
                let grip = grip ?? grip(at: value.startLocation, in: geometry)
                let point = geometry.table(CGPoint(x: value.location.x + grip.width, y: value.location.y + grip.height))
                self.grip = grip
                pointer = point
                place(point)
            }
            .onEnded { _ in release() }
    }

    /// Only a touch inside the ring picks the mark up. Anywhere else the mark goes to the finger at once.
    private func grip(at start: CGPoint, in geometry: TableGeometry) -> CGSize {
        guard let mark = state.placement.map(geometry.screen) else { return .zero }
        let offset = CGSize(width: mark.x - start.x, height: mark.y - start.y)
        return hypot(offset.width, offset.height) <= TableMetrics.clearance(player: geometry.ballRadius) ? offset : .zero
    }

    private func release() {
        pointer = nil
        grip = nil
    }

    // MARK: VoiceOver

    /// The reference is spoken only once it is on the table.
    @ViewBuilder
    private func spokenTable(content: TableContent, geometry: TableGeometry) -> some View {
        spokenPlacement
            .frame(width: geometry.cloth.width, height: geometry.cloth.height)
            .position(x: geometry.cloth.midX, y: geometry.cloth.midY)
        if let start = content.cueStart {
            spokenItem("Cue ball before the shot", at: start, in: geometry)
        }
        ForEach(content.balls, id: \.number) { ball in
            spokenItem(spokenName(ball, shooting: content.shooting), at: ball.position, in: geometry)
        }
        if let reference = content.reference {
            spokenItem(state.study.spokenReference, at: reference, in: geometry)
                .accessibilityIdentifier("reference")
        }
    }

    @ViewBuilder
    private var spokenPlacement: some View {
        let element = Color.clear
            .accessibilityElement()
            .accessibilityLabel("Your cue ball")
            .accessibilityValue(state.placement?.spokenPosition ?? "Not placed")
            .accessibilityIdentifier("placement")
        if state.isCompared {
            element
        } else if state.placement == nil {
            element.accessibilityAction(named: "Place in the middle", placeInMiddle)
        } else {
            element
                .accessibilityAction(named: "Move up a quarter diamond") { nudge(0.25, 0) }
                .accessibilityAction(named: "Move down a quarter diamond") { nudge(-0.25, 0) }
                .accessibilityAction(named: "Move left a quarter diamond") { nudge(0, -0.25) }
                .accessibilityAction(named: "Move right a quarter diamond") { nudge(0, 0.25) }
        }
    }

    private func spokenName(_ ball: Ball, shooting: Int) -> String {
        let name = ball.labelConfidence == .tentative ? "Possibly the \(ball.number) ball, number uncertain" : "\(ball.number) ball"
        guard ball.number == shooting else { return name }
        return state.isCompared ? "\(name), next to shoot" : "\(name), to pocket"
    }

    private func spokenItem(_ label: String, at point: TablePoint, in geometry: TableGeometry) -> some View {
        Color.clear
            .frame(width: 24, height: 24)
            .accessibilityElement()
            .accessibilityLabel(label)
            .accessibilityValue(point.spokenPosition)
            .position(geometry.screen(point))
    }
}

/// An enlarged view of the cloth around the pointer, held clear of the finger.
private struct Loupe: View {
    let content: TableContent
    let geometry: TableGeometry
    let pointer: TablePoint
    let isBlocked: Bool
    let width: Double
    /// The table can be scrolled partly out of view at accessibility text sizes.
    let visibleTop: Double

    private static let diameter = 116.0
    private static let magnification = 3.0
    private static let lift = 96.0

    var body: some View {
        let center = CGPoint(x: Self.diameter / 2, y: Self.diameter / 2)
        TableDrawing(content: content, geometry: geometry.magnified(by: Self.magnification, placing: pointer, at: center))
            .overlay(crosshair)
            .frame(width: Self.diameter, height: Self.diameter)
            .background(Theme.frame)
            .clipShape(Circle())
            .overlay(Circle().stroke(isBlocked ? Theme.reference : Theme.chalk, lineWidth: 3))
            .position(position)
            .allowsHitTesting(false)
            .accessibilityHidden(true)
    }

    private var crosshair: some View {
        Image(systemName: isBlocked ? "xmark" : "plus")
            .font(.system(size: 18, weight: .semibold)) // unslop-anything-ignore fixed-text-size
            .foregroundStyle(isBlocked ? Theme.reference : Theme.onMark)
    }

    /// Above the finger, or beside it when the finger is near the top.
    private var position: CGPoint {
        let finger = geometry.screen(pointer)
        let half = Self.diameter / 2
        if finger.y - visibleTop > Self.lift + half / 2 {
            return CGPoint(x: min(max(finger.x, half), width - half), y: finger.y - Self.lift)
        }
        let side = finger.x > width / 2 ? -Self.lift : Self.lift
        return CGPoint(x: min(max(finger.x + side, half), width - half), y: max(finger.y, visibleTop + half / 2))
    }
}
