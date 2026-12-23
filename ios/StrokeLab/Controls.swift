import SwiftUI

/// The one filled button on a screen. It stops growing before it would hide the table, and a long press
/// shows its title at full size.
struct PrimaryButton: View {
    let title: String
    let action: () -> Void

    @Environment(\.isEnabled) private var isEnabled

    var body: some View {
        Button(action: action) {
            Text(title)
                .fontWeight(.semibold)
                .lineLimit(1)
                .minimumScaleFactor(0.7)
                .foregroundStyle(isEnabled ? Theme.onAction : Theme.mutedInk)
                .frame(maxWidth: .infinity)
                // The button animates its release, which would show the old and the new title on top of each other.
                .transaction { $0.animation = nil }
        }
        .buttonStyle(.borderedProminent)
        .dynamicTypeSize(...DynamicTypeSize.accessibility1)
        .accessibilityShowsLargeContentViewer()
    }
}

/// Small moves for a placed cue ball.
struct NudgePad: View {
    let nudge: (_ x: Double, _ y: Double) -> Void

    /// About a quarter of a ball: small enough to matter, large enough to see.
    private static let step = 0.05

    var body: some View {
        HStack(spacing: 4) {
            arrow("Move left", "arrow.left", y: -Self.step)
            arrow("Move up", "arrow.up", x: Self.step)
            arrow("Move down", "arrow.down", x: -Self.step)
            arrow("Move right", "arrow.right", y: Self.step)
        }
    }

    /// The minimum frame gives every arrow the same 44 point target whatever the shape of its symbol.
    private func arrow(_ title: String, _ symbol: String, x: Double = 0, y: Double = 0) -> some View {
        Button { nudge(x, y) } label: {
            Image(systemName: symbol).frame(minWidth: 20, minHeight: 30)
        }
        .accessibilityLabel(title)
        .buttonStyle(.bordered)
        .buttonRepeatBehavior(.enabled)
    }
}

extension View {
    /// For a scrolling screen: a pinned button below, and paper behind the status bar.
    func pinnedBelow(_ button: some View) -> some View {
        safeAreaInset(edge: .top, spacing: 0) { Color.clear.frame(height: 0).background(Theme.paper) }
            .safeAreaInset(edge: .bottom) {
                button.controlSize(.large).padding(.horizontal, 16).padding(.vertical, 8).background(Theme.paper)
            }
    }
}
