import Foundation
import Testing
@testable import StrokeLab

extension Samples {
    static func study() throws -> RackStudy { try RackStudy(validating: json()) }
}

struct RackStudyTests {
    private func failure(_ data: Data) -> String? {
        do {
            _ = try RackStudy(validating: data)
            return nil
        } catch {
            return error.localizedDescription
        }
    }

    @Test func bundledExampleIsValidAndUnattributed() throws {
        let study = try StudyLibrary.bundledExample()
        #expect(study.cases.count == 2)
        #expect(study.referenceName == "Example")
        #expect(study.title == "Practice table")
        #expect(study.cases.allSatisfy { study.replayURL(for: $0) == nil })
    }

    @Test func matchStudyIsAttributed() throws {
        let study = try Samples.study()
        #expect(study.referenceTag == "Vale · estimated")
        #expect(study.title == "Stone 4–7 Vale, rack 9")
        #expect(study.setDescription == "2 selected moments")
        #expect(study.replayURL(for: study.cases[0])?.absoluteString
            == "https://www.youtube.com/watch?v=abc_DEF-123&t=110s")
    }

    @Test(arguments: ["formatVersion": 2, "geometry": "foot-left-8x4-v1", "verified": true, "distribution": "public"]
        as [String: any Sendable])
    func unknownContractsAreRejected(key: String, value: any Sendable) {
        #expect(failure(Samples.json { $0[key] = value }) != nil)
    }

    @Test(arguments: ["players", "playerIndex", "scoreBefore", "cases", "verified"])
    func missingFieldsAreRejected(key: String) {
        #expect(failure(Samples.json { $0[key] = nil }) != nil)
    }

    @Test(arguments: ["short", "abc/DEF-123", "abcDEF-12345", "abc&t=1DEF1", ""])
    func malformedVideoIDsAreRejected(id: String) {
        #expect(failure(Samples.json { $0["videoId"] = id }) == "The study is not valid: the video id is malformed.")
        #expect(Replay.url(videoID: id, seconds: 10) == nil)
    }

    @Test func playerIndexMustNameAPlayer() {
        #expect(failure(Samples.json { $0["playerIndex"] = 2 }) != nil)
        #expect(failure(Samples.json { $0["playerIndex"] = -1 }) != nil)
        #expect(failure(Samples.json { $0["players"] = ["Avery Stone", " "] }) != nil)
    }

    private static let matchFields: [String: any Sendable] = [
        "players": ["Avery Stone", "Jordan Vale"], "playerIndex": 1, "scoreBefore": [4, 7], "rack": 9, "videoId": "abc_DEF-123",
    ]
    private static let timeFields = ["beforeSeconds", "replaySeconds", "afterSeconds"]

    /// An invented position with one real detail would pass for a real one, so each detail alone is refused.
    @Test(arguments: [nil] + matchFields.keys.sorted() + timeFields)
    func anExampleCannotNameAMatch(field: String?) {
        let data = Samples.json { study in
            study["distribution"] = "example"
            for key in Self.matchFields.keys where key != field { study[key] = nil }
            study["cases"] = (study["cases"] as! [[String: Any]]).map { rackCase in
                rackCase.filter { !Self.timeFields.contains($0.key) || $0.key == field }
            }
        }
        #expect(failure(data) == (field == nil ? nil : "The study is not valid: an example cannot name a match, a player or a video."))
    }

    @Test func casesNeedDistinctIDs() {
        #expect(failure(Samples.changingFirstCase { $0["id"] = "second" })
            == "The study is not valid: two positions share an id.")
        #expect(failure(Samples.json { $0["cases"] = [Any]() }) != nil)
    }

    private static func ball(_ number: Int, _ x: Double, _ y: Double) -> [String: Any] {
        ["number": number, "position": ["x": x, "y": y], "labelConfidence": "estimated"]
    }

    @Test func brokenLayoutsNameTheFirstProblem() {
        func layout(_ balls: [[String: Any]]) -> String? {
            failure(Samples.changingFirstCase { $0["objects"] = balls })
        }
        let one = Self.ball(1, 6, 1), two = Self.ball(2, 1.5, 2.5)
        #expect(layout([one, two]) == nil)
        #expect(layout([one, two, Self.ball(2, 5, 3)]) == "Position “first” is not valid: a ball number appears twice.")
        #expect(failure(Samples.changingFirstCase { $0["next"] = 1 }) != nil)
        #expect(layout([one]) == "Position “first” is not valid: the ball to pocket or the next ball is missing.")
        #expect(layout([one, two, Self.ball(10, 5, 3)]) == "Position “first” is not valid: ball numbers must be 1 to 9.")
        #expect(layout([one, two, Self.ball(5, 1.5, 2.6)]) == "Position “first” is not valid: the 5 ball overlaps the 2 ball.")
        #expect(layout([one, two, Self.ball(5, 8.5, 2)]) == "Position “first” is not valid: the 5 ball is outside the playing surface.")
        #expect(layout([one, two, Self.ball(5, 4, 0.1)]) == "Position “first” is not valid: the 5 ball is in a pocket.")
        #expect(layout([one, two, Self.ball(5, 4, 2.1)]) == "Position “first” is not valid: the cue ball overlaps the 5 ball.")
        #expect(layout([one, two, Self.ball(5, 2, 3.1)]) == "Position “first” is not valid: the reference position overlaps the 5 ball.")
    }

    @Test func aPositionMayBringItsOwnPrompt() throws {
        let plain = try Samples.study()
        #expect(plain.prompt(for: plain.cases[0]) == "Which position gives you the 2 you would rather shoot?")
        let written = try RackStudy(validating: Samples.changingFirstCase { $0["prompt"] = "Is the 5 in your way?" })
        #expect(written.prompt(for: written.cases[0]) == "Is the 5 in your way?")
        #expect(failure(Samples.changingFirstCase { $0["prompt"] = " " }) != nil)
        #expect(failure(Samples.changingFirstCase { $0["prompt"] = String(repeating: "a", count: 121) }) != nil)
    }

    @Test func theQuestionNamesTheTargetThenTheNextBall() throws {
        #expect(try Samples.study().cases[0].question == "After the 1, where would you leave the cue ball for the 2?")
    }

    @Test(arguments: [
        (2.5, 1.25, "2½ diamonds up from the bottom rail, 1¼ diamonds in from the left rail"),
        (0.76, 1, "¾ diamond up from the bottom rail, 1 diamond in from the left rail"),
    ])
    func spokenPositionsGiveHeightThenSide(x: Double, y: Double, text: String) {
        #expect(TablePoint(x: x, y: y).spokenPosition == text)
    }

    @Test func aLocalStudyIsFoundWhereTheReadmeSaysToCopyIt() throws {
        let support = FileManager.default.temporaryDirectory.appending(path: UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: support) }
        let folder = support.appending(path: "LocalStudy")
        #expect(StudyLibrary.localStudyURL(environment: [:], support: support) == nil)
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        try Samples.json().write(to: folder.appending(path: "study.json"))
        let found = try #require(StudyLibrary.localStudyURL(environment: [:], support: support))
        #expect(try RackStudy(validating: Data(contentsOf: found)).event == "Invented Open")
        #expect(StudyLibrary.localStudyURL(environment: ["STROKELAB_LOCAL_STUDY": ""], support: support) == nil)
    }

    @Test func theReferenceMayRestWhereTheTargetWas() {
        #expect(failure(Samples.changingFirstCase { $0["cueReference"] = ["x": 6.0, "y": 1.0] }) == nil)
    }

    @Test func videoTimesMustBeInOrder() {
        #expect(failure(Samples.changingFirstCase { $0["replaySeconds"] = 0 }) != nil)
        #expect(failure(Samples.changingFirstCase { $0["replaySeconds"] = 120 }) != nil)
        #expect(failure(Samples.changingFirstCase { $0["beforeSeconds"] = 130 }) != nil)
    }

    @Test(arguments: [
        ("", "The study file could not be read: it is not valid JSON."),
        ("[]", "The study file could not be read: a value has the wrong type."),
        ("{\"formatVersion\": 1}", "The study file could not be read: “id” is missing."),
    ])
    func unreadableFilesExplainThemselves(text: String, message: String) {
        #expect(failure(Data(text.utf8)) == message)
    }

    @Test func numbersThatDoNotFitAreRejected() {
        let data = Samples.changingFirstCase { $0["cueStart"] = ["x": 12345, "y": 2] }
        let text = String(decoding: data, as: UTF8.self).replacingOccurrences(of: "12345", with: "1e999")
        #expect(text.contains("1e999"))
        #expect(failure(Data(text.utf8)) != nil)
    }

    @Test func tentativeNumbersCarryAQuestionMark() throws {
        let ball = Ball(number: 3, position: TablePoint(x: 1, y: 1), labelConfidence: .tentative)
        #expect(ball.label == "3?")
    }

    @Test(arguments: [
        (0.1, "Nearly the same spot."), (0.13, "About ¼ diamond apart."), (1, "About 1 diamond apart."),
        (1.2, "About 1¼ diamonds apart."), (2.55, "About 2½ diamonds apart."),
    ])
    func separationIsRoundedToAQuarter(distance: Double, text: String) {
        #expect(TablePoint(x: 2, y: 1).separation(from: TablePoint(x: 2 + distance, y: 1)) == text)
    }
}
