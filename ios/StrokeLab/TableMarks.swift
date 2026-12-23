import SwiftUI

struct BallView: View {
    let ball: Ball
    let radius: Double
    let isShooting: Bool

    /// Large enough to carry its own number, which happens only in the loupe.
    private var showsNumber: Bool { radius > 8 }

    var body: some View {
        ZStack {
            Circle().fill(ball.number == 9 ? Theme.chalk : Theme.ball(ball.number))
            if ball.number == 9 {
                Rectangle().fill(Theme.ball(9)).frame(height: radius * 0.95)
            }
            if showsNumber {
                Circle().fill(Theme.chalk).frame(width: radius * 1.1)
                Text(ball.label)
                    .font(.system(size: radius * 0.85, weight: .bold)) // unslop-anything-ignore fixed-text-size
                    .foregroundStyle(Theme.onMark)
            }
        }
        .frame(width: radius * 2, height: radius * 2)
        .clipShape(Circle())
        .overlay(Circle().stroke(Theme.chalk, lineWidth: 1))
        .background {
            if isShooting {
                Circle().stroke(Theme.chalk, lineWidth: 1.5).padding(-TableMetrics.ringGap)
            }
        }
    }
}

struct CueBall: View {
    let radius: Double

    var body: some View {
        Circle().fill(Theme.chalk).frame(width: radius * 2, height: radius * 2)
    }
}

/// The cue ball before the shot. It becomes an outline once the player has placed theirs, so only one looks real.
struct StartingCueBall: View {
    let radius: Double
    let isVacated: Bool

    var body: some View {
        if isVacated {
            Circle().stroke(Theme.chalk, style: StrokeStyle(lineWidth: 1.5, dash: [2.5, 2]))
                .frame(width: radius * 2, height: radius * 2)
        } else {
            CueBall(radius: radius)
        }
    }
}

/// The player's cue ball at true size inside a round ring.
struct PlayerMark: View {
    let radius: Double

    var body: some View {
        CueBall(radius: radius)
            .background(Circle().stroke(Theme.player, lineWidth: 3).padding(-TableMetrics.markGap))
    }
}

/// The reference cue ball at true size inside a diamond, so the two marks differ in shape and still read
/// when they coincide.
struct ReferenceMark: View {
    let radius: Double

    var body: some View {
        Circle().fill(Theme.reference)
            .frame(width: radius * 2, height: radius * 2)
            .background(
                Rectangle().stroke(Theme.reference, lineWidth: 2.5)
                    .padding(-TableMetrics.markGap)
                    .rotationEffect(.degrees(45))
            )
    }
}

/// Screen-space distances that keep marks visible at any table size.
enum TableMetrics {
    static let ringGap = 4.0
    static let markGap = 5.0

    static func clearance(ball radius: Double, isShooting: Bool) -> Double {
        isShooting ? radius + ringGap + 1 : radius + 1
    }

    static func clearance(player radius: Double) -> Double { radius + markGap + 2 }

    /// The corner of the diamond around the reference.
    static func clearance(reference radius: Double) -> Double { (radius + markGap) * 2.squareRoot() + 2 }
}
