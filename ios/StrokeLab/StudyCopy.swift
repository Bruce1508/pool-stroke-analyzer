import Foundation

/// The words on screen and for VoiceOver. They describe positions and never rate the player.
extension RackStudy {
    private var isMatch: Bool { distribution == .internalPreview }

    private func surname(_ index: Int) -> String {
        players?[index].split(separator: " ").last.map(String.init) ?? ""
    }

    /// Whose position the player compares with.
    var referenceName: String {
        playerIndex.map(surname) ?? "Example"
    }

    var referenceTag: String { isMatch ? "\(referenceName) · estimated" : referenceName }

    var spokenReference: String {
        isMatch ? "\(referenceName)’s cue ball, estimated position" : "Example cue ball"
    }

    var compareTitle: String { isMatch ? "Compare with \(referenceName)" : "Compare with example" }

    var title: String {
        guard let score = scoreBefore else { return event }
        let line = "\(surname(0)) \(score[0])–\(score[1]) \(surname(1))"
        return rack.map { "\(line), rack \($0)" } ?? line
    }

    var setDescription: String {
        isMatch ? "\(cases.count) selected moments" : "\(cases.count) practice positions"
    }

    var referenceCaveat: String {
        isMatch ? "\(referenceName)’s position is an estimate." : "The example is one option, not the answer."
    }

    /// Shown in the information sheet.
    var notes: [String] {
        let shared = "Lines show the straight view to the next ball, not a path. The distance between the marks is not a score."
        guard isMatch else {
            return ["These layouts were written for practice. They do not come from a match.", shared]
        }
        return [
            "Ball positions were estimated by hand from video. They were not measured, and shots between these moments are left out.",
            "A question mark means the number on that ball could not be confirmed.",
            shared,
        ]
    }

    func replayURL(for rackCase: RackCase) -> URL? {
        guard let videoId, let seconds = rackCase.replaySeconds else { return nil }
        return Replay.url(videoID: videoId, seconds: seconds)
    }

    /// A neutral question about the next shot, shown after comparing.
    func prompt(for rackCase: RackCase) -> String {
        rackCase.prompt ?? "Which position gives you the \(rackCase.next) you would rather shoot?"
    }
}

extension RackCase {
    var question: String { "After the \(target), where would you leave the cue ball for the \(next)?" }
}

extension PlacementIssue {
    var message: String {
        switch self {
        case .offTable: "The cue ball has to stay on the cloth."
        case .inPocket: "That spot is in a pocket."
        case .touchesBall(let number): "Too close to the \(number)."
        }
    }
}

extension TablePoint {
    /// The gap to another point, rounded to a quarter diamond because the reference is an estimate.
    func separation(from other: TablePoint) -> String {
        let quarters = Int((distance(to: other) * 4).rounded())
        guard quarters > 0 else { return "Nearly the same spot." }
        return "About \(Self.diamonds(quarters: quarters)) apart."
    }

    /// Where the point is on the upright table, for VoiceOver.
    var spokenPosition: String {
        let up = Self.diamonds(quarters: Int((x * 4).rounded()))
        let across = Self.diamonds(quarters: Int((y * 4).rounded()))
        return "\(up) up from the bottom rail, \(across) in from the left rail"
    }

    private static func diamonds(quarters: Int) -> String {
        let fraction = ["", "¼", "½", "¾"][quarters % 4]
        let whole = quarters / 4
        let number = whole == 0 && !fraction.isEmpty ? fraction : "\(whole)\(fraction)"
        return "\(number) \(quarters > 0 && quarters <= 4 ? "diamond" : "diamonds")"
    }
}
