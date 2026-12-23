import Foundation

/// One run through a study, kept in memory. Views read the answer through `reference`, which is nil until
/// the player has compared.
struct ChallengeState {
    enum Phase: Equatable {
        case choosing(TablePoint?)
        case compared(TablePoint)
        case finished
    }

    let study: RackStudy
    private(set) var index = 0
    private(set) var phase = Phase.choosing(nil)
    /// The compared position for each case, for the summary.
    private(set) var answers: [Int: TablePoint] = [:]

    /// A validated study always has a case.
    init(study: RackStudy) {
        self.study = study
    }

    var current: RackCase { study.cases[index] }

    var placement: TablePoint? {
        switch phase {
        case .choosing(let point): point
        case .compared(let point): point
        case .finished: nil
        }
    }

    var isCompared: Bool {
        if case .compared = phase { true } else { false }
    }

    var replayURL: URL? { isCompared ? study.replayURL(for: current) : nil }

    var reference: TablePoint? { isCompared ? current.cueReference : nil }

    /// The balls on the table: the target leaves once the player has compared.
    var balls: [Ball] { isCompared ? current.remaining : current.objects }

    /// Every case has a compared position, so the next step is the summary.
    var isComplete: Bool { answers.count == study.cases.count }

    /// Why the cue ball cannot rest at a point after the shot. The target and the cue ball have left their spots.
    func issue(at point: TablePoint) -> PlacementIssue? {
        TableSpec.issue(at: point, among: current.remaining)
    }

    /// Moves the cue ball, or reports why it cannot rest there and keeps the previous position.
    @discardableResult
    mutating func place(_ point: TablePoint) -> PlacementIssue? {
        guard case .choosing = phase else { return nil }
        if let issue = issue(at: point) { return issue }
        phase = .choosing(point)
        return nil
    }

    /// Moves the placed cue ball by an offset in diamonds.
    @discardableResult
    mutating func nudge(x: Double = 0, y: Double = 0) -> PlacementIssue? {
        guard let placement else { return nil }
        return place(TablePoint(x: placement.x + x, y: placement.y + y))
    }

    /// Places the cue ball at the free spot nearest the middle of the table, for players who cannot point.
    mutating func placeInMiddle() {
        let steps = stride(from: 0.0, through: 3.5, by: 0.25).flatMap { [$0, -$0] }
        let spot = steps.lazy
            .map { TablePoint(x: TableSpec.length / 2 + $0, y: TableSpec.width / 2) }
            .first { issue(at: $0) == nil }
        if let spot { place(spot) }
    }

    mutating func compare() {
        guard case .choosing(let point?) = phase else { return }
        answers[index] = point
        phase = .compared(point)
    }

    /// Clears the current case: an uncommitted position, or a compared one to try again.
    mutating func reset() {
        open(index)
    }

    mutating func advance() {
        guard isCompared else { return }
        if isComplete {
            phase = .finished
        } else {
            open(index + 1)
        }
    }

    mutating func open(_ newIndex: Int) {
        guard study.cases.indices.contains(newIndex) else { return }
        index = newIndex
        answers[newIndex] = nil
        phase = .choosing(nil)
    }

    mutating func startOver() {
        self = ChallengeState(study: study)
    }
}
