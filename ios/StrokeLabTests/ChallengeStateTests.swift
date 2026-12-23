import Testing
@testable import StrokeLab

struct ChallengeStateTests {
    private let free = TablePoint(x: 5, y: 3)

    private func start() throws -> ChallengeState { ChallengeState(study: try Samples.study()) }

    @Test func theAnswerStaysHiddenUntilCompare() throws {
        var state = try start()
        #expect(state.reference == nil)
        state.place(free)
        #expect(state.reference == nil)
        state.compare()
        #expect(state.reference == state.current.cueReference)
        state.reset()
        #expect(state.reference == nil)
    }

    @Test func theReplayBelongsToTheComparedCase() throws {
        var state = try start()
        #expect(state.replayURL == nil)
        for seconds in ["110s", "115s"] {
            state.place(free)
            #expect(state.replayURL == nil)
            state.compare()
            #expect(state.replayURL?.query()?.hasSuffix("t=\(seconds)") == true)
            state.advance()
        }
    }

    @Test func compareNeedsAPlacement() throws {
        var state = try start()
        state.compare()
        #expect(state.phase == .choosing(nil))
        state.advance()
        #expect(state.index == 0)
    }

    @Test func anInvalidPointKeepsThePreviousOne() throws {
        var state = try start()
        #expect(state.place(TablePoint(x: 1.5, y: 2.5)) == .touchesBall(2))
        #expect(state.placement == nil)
        #expect(state.place(free) == nil)
        #expect(state.place(TablePoint(x: 9, y: 1)) == .offTable)
        #expect(state.placement == free)
    }

    @Test func theCueBallAndTheTargetVacateTheirSpots() throws {
        var state = try start()
        #expect(state.place(state.current.cueStart) == nil)
        #expect(state.place(TablePoint(x: 6, y: 1)) == nil)
    }

    @Test func comparingLocksThePlacementAndRemovesTheTarget() throws {
        var state = try start()
        #expect(state.balls.map(\.number) == [1, 2, 5])
        state.place(free)
        state.compare()
        state.place(TablePoint(x: 2, y: 1))
        state.nudge(x: 0.05)
        #expect(state.placement == free)
        #expect(state.balls.map(\.number) == [2, 5])
    }

    @Test func aPlacementMayCoincideWithTheReference() throws {
        var state = try start()
        #expect(state.place(state.current.cueReference) == nil)
        state.compare()
        #expect(state.placement == state.reference)
    }

    @Test func nudgeMovesOnlyAPlacedBallAndRespectsTheRails() throws {
        var state = try start()
        state.nudge(x: 0.05)
        #expect(state.placement == nil)
        state.place(TablePoint(x: 5, y: 3.9))
        #expect(state.nudge(x: 0.05) == nil)
        #expect(state.nudge(y: 0.05) == .offTable)
        #expect(state.placement == TablePoint(x: 5.05, y: 3.9))
    }

    @Test func placingInTheMiddleFindsAFreeSpot() throws {
        var state = ChallengeState(study: try RackStudy(validating: Samples.changingFirstCase {
            $0 = Samples.position("first", target: 1, next: 2, start: (6, 2), reference: (2, 3),
                                  balls: [(1, 6, 1), (2, 4, 2)])
        }))
        state.placeInMiddle()
        #expect(state.placement == TablePoint(x: 4.25, y: 2))
    }

    @Test func retryAndNextLeaveNoStaleAnswer() throws {
        var state = try start()
        state.place(free)
        state.compare()
        state.reset()
        #expect(state.phase == .choosing(nil))
        #expect(state.answers.isEmpty)
        state.place(free)
        state.compare()
        state.advance()
        #expect(state.index == 1)
        #expect(state.phase == .choosing(nil))
        #expect(state.reference == nil)
    }

    @Test func theLastCaseFinishesAndASingleCaseCanBeTriedAgain() throws {
        var state = try start()
        for _ in state.study.cases {
            state.place(free)
            state.compare()
            state.advance()
        }
        #expect(state.phase == .finished)
        #expect(state.answers == [0: free, 1: free])

        state.open(0)
        #expect(state.phase == .choosing(nil))
        #expect(state.answers == [1: free])
        state.place(TablePoint(x: 3, y: 3))
        state.compare()
        state.advance()
        #expect(state.phase == .finished)
        #expect(state.answers[0] == TablePoint(x: 3, y: 3))

        state.startOver()
        #expect(state.index == 0 && state.answers.isEmpty)
    }
}
