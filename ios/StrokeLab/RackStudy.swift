import Foundation

struct Ball: Codable, Hashable, Sendable {
    enum Confidence: String, Codable { case authored, estimated, tentative }

    let number: Int
    let position: TablePoint
    let labelConfidence: Confidence

    /// The number as shown on the table. A question mark flags a number that could not be read.
    var label: String { labelConfidence == .tentative ? "\(number)?" : "\(number)" }
}

/// One decision: the balls before the shot, and where the cue ball came to rest in the reference.
struct RackCase: Codable, Hashable, Sendable {
    let id: String
    let target: Int
    let next: Int
    let cueStart: TablePoint
    let cueReference: TablePoint
    let objects: [Ball]
    let beforeSeconds: Int?
    let afterSeconds: Int?
    let replaySeconds: Int?
    /// A question about this position. Without one the app asks a general question.
    let prompt: String?

    /// The balls left after the target is pocketed. The study assumes they did not move.
    var remaining: [Ball] { objects.filter { $0.number != target } }
}

struct RackStudy: Codable, Sendable {
    enum Distribution: String, Codable {
        case example
        case internalPreview = "internal-preview"
    }

    let formatVersion: Int
    let id: String
    let revision: Int
    let distribution: Distribution
    let event: String
    let round: String
    let rack: Int?
    let players: [String]?
    let scoreBefore: [Int]?
    let playerIndex: Int?
    let videoId: String?
    let verified: Bool
    let geometry: String
    let cases: [RackCase]
}

// MARK: - Validation

/// Every message names the first problem found, in a fixed order of checks, so the same file always fails the same way.
enum StudyError: LocalizedError {
    case unreadable(String)
    case unsupported(String)
    case invalid(caseID: String?, String)

    var errorDescription: String? {
        switch self {
        case .unreadable(let reason): "The study file could not be read: \(reason)."
        case .unsupported(let reason): "This study is not supported: \(reason)."
        case .invalid(let caseID?, let reason): "Position “\(caseID)” is not valid: \(reason)."
        case .invalid(nil, let reason): "The study is not valid: \(reason)."
        }
    }
}

extension RackStudy {
    init(validating data: Data) throws {
        do {
            self = try JSONDecoder().decode(RackStudy.self, from: data)
        } catch let error as DecodingError {
            throw StudyError.unreadable(error.summary)
        }
        try validate()
    }

    private func validate() throws {
        guard formatVersion == 1 else { throw StudyError.unsupported("format version \(formatVersion)") }
        guard geometry == "head-left-8x4-v1" else { throw StudyError.unsupported("geometry “\(geometry)”") }
        guard !verified else { throw StudyError.unsupported("positions marked as verified") }
        guard !cases.isEmpty else { throw StudyError.invalid(caseID: nil, "it has no positions") }
        guard Set(cases.map(\.id)).count == cases.count else {
            throw StudyError.invalid(caseID: nil, "two positions share an id")
        }
        switch distribution {
        case .example: try validateExample()
        case .internalPreview: try validateMatch()
        }
        try cases.forEach { try $0.validate() }
    }

    private func validateExample() throws {
        guard players == nil, playerIndex == nil, scoreBefore == nil, rack == nil, videoId == nil,
              cases.allSatisfy({ $0.replaySeconds == nil && $0.beforeSeconds == nil && $0.afterSeconds == nil })
        else { throw StudyError.invalid(caseID: nil, "an example cannot name a match, a player or a video") }
    }

    private func validateMatch() throws {
        guard let players, players.count == 2, players.allSatisfy({ !$0.trimmingCharacters(in: .whitespaces).isEmpty }),
              let playerIndex, players.indices.contains(playerIndex)
        else { throw StudyError.invalid(caseID: nil, "the players are missing or incomplete") }
        guard let scoreBefore, scoreBefore.count == 2, scoreBefore.allSatisfy({ $0 >= 0 }) else {
            throw StudyError.invalid(caseID: nil, "the score is missing or incomplete")
        }
        guard videoId.map(Replay.isVideoID) ?? true else {
            throw StudyError.invalid(caseID: nil, "the video id is malformed")
        }
    }
}

private extension RackCase {
    func validate() throws {
        func require(_ condition: Bool, _ reason: @autoclosure () -> String) throws {
            guard condition else { throw StudyError.invalid(caseID: id, reason()) }
        }
        let numbers = objects.map(\.number)
        try require(numbers.allSatisfy((1...9).contains), "ball numbers must be 1 to 9")
        try require(Set(numbers).count == numbers.count, "a ball number appears twice")
        try require(target != next && numbers.contains(target) && numbers.contains(next),
                    "the ball to pocket or the next ball is missing")
        for (index, ball) in objects.enumerated() {
            if let issue = TableSpec.issue(at: ball.position, among: Array(objects[..<index])) {
                throw StudyError.invalid(caseID: id, "the \(ball.number) ball \(issue.reason)")
            }
        }
        if let issue = TableSpec.issue(at: cueStart, among: objects) {
            throw StudyError.invalid(caseID: id, "the cue ball \(issue.reason)")
        }
        if let issue = TableSpec.issue(at: cueReference, among: remaining) {
            throw StudyError.invalid(caseID: id, "the reference position \(issue.reason)")
        }
        try require(prompt.map { (1...120).contains($0.trimmingCharacters(in: .whitespacesAndNewlines).count) } ?? true,
                    "the prompt is empty or longer than 120 characters")
        let times = [beforeSeconds, replaySeconds, afterSeconds].compactMap(\.self)
        try require(times.allSatisfy { $0 > 0 }, "a video time is not positive")
        if let afterSeconds {
            try require((beforeSeconds ?? 0) < afterSeconds && (replaySeconds ?? 0) < afterSeconds,
                        "the video times are out of order")
        }
    }
}

private extension PlacementIssue {
    var reason: String {
        switch self {
        case .offTable: "is outside the playing surface"
        case .inPocket: "is in a pocket"
        case .touchesBall(let number): "overlaps the \(number) ball"
        }
    }
}

private extension DecodingError {
    var summary: String {
        let (context, problem): (Context, String) = switch self {
        case .keyNotFound(let key, let context): (context, "“\(key.stringValue)” is missing")
        case .valueNotFound(_, let context): (context, "a value is missing")
        case .typeMismatch(_, let context): (context, "a value has the wrong type")
        case .dataCorrupted(let context): (context, context.codingPath.isEmpty ? "it is not valid JSON" : "a value is not recognised")
        @unknown default: (Context(codingPath: [], debugDescription: ""), "it is not valid")
        }
        let path = context.codingPath.map { $0.intValue.map(String.init) ?? $0.stringValue }.joined(separator: ".")
        return path.isEmpty ? problem : "\(problem) at \(path)"
    }
}

// MARK: - Replay

/// Builds the only external link in the app. The host and path are fixed; a study supplies an id and a time.
enum Replay {
    static func isVideoID(_ id: String) -> Bool {
        id.wholeMatch(of: /[A-Za-z0-9_\-]{11}/) != nil
    }

    static func url(videoID: String, seconds: Int) -> URL? {
        guard isVideoID(videoID), seconds > 0 else { return nil }
        var parts = URLComponents()
        parts.scheme = "https"
        parts.host = "www.youtube.com"
        parts.path = "/watch"
        parts.queryItems = [URLQueryItem(name: "v", value: videoID), URLQueryItem(name: "t", value: "\(seconds)s")]
        return parts.url
    }
}
