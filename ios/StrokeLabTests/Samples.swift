import Foundation

/// Invented studies for the unit and UI tests. No real match, player or video. The number on the 5 is uncertain.
enum Samples {
    static func json(_ change: (inout [String: Any]) -> Void = { _ in }) -> Data {
        var study: [String: Any] = [
            "formatVersion": 1, "id": "sample", "revision": 1, "distribution": "internal-preview",
            "event": "Invented Open", "round": "Final", "rack": 9,
            "players": ["Avery Stone", "Jordan Vale"], "scoreBefore": [4, 7], "playerIndex": 1,
            "videoId": "abc_DEF-123", "verified": false, "geometry": "head-left-8x4-v1",
            "cases": [
                position("first", target: 1, next: 2, start: (4, 2), reference: (2, 3),
                         balls: [(1, 6, 1), (2, 1.5, 2.5), (5, 1.5, 2.7)]),
                position("second", target: 2, next: 5, start: (2, 3), reference: (3, 1),
                         balls: [(2, 1.5, 2.5), (5, 1.5, 2.7)], replay: 115),
            ],
        ]
        change(&study)
        return try! JSONSerialization.data(withJSONObject: study)
    }

    static func position(_ id: String, target: Int, next: Int, start: (Double, Double), reference: (Double, Double),
                         balls: [(Int, Double, Double)], replay: Int = 110) -> [String: Any] {
        [
            "id": id, "target": target, "next": next,
            "cueStart": ["x": start.0, "y": start.1], "cueReference": ["x": reference.0, "y": reference.1],
            "beforeSeconds": 100, "replaySeconds": replay, "afterSeconds": 120,
            "objects": balls.map {
                ["number": $0.0, "position": ["x": $0.1, "y": $0.2], "labelConfidence": $0.0 == 5 ? "tentative" : "estimated"] as [String: Any]
            },
        ]
    }

    static func changingFirstCase(_ change: (inout [String: Any]) -> Void) -> Data {
        json { study in
            var cases = study["cases"] as! [[String: Any]]
            change(&cases[0])
            study["cases"] = cases
        }
    }
}
