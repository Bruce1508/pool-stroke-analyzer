import XCTest

/// Drives the built app through the player's journey. Nothing here opens the network.
@MainActor
final class PracticeUITests: XCTestCase {
    private let app = XCUIApplication()

    override func setUp() async throws {
        continueAfterFailure = false
    }

    // MARK: Journeys

    func testExampleFromFirstTapToPlayingAgain() {
        launch(study: nil)
        XCTAssertEqual(app.staticTexts["progress"].label, "1 of 2")
        XCTAssertEqual(heading.label, "After the 7, where would you leave the cue ball for the 8?")
        XCTAssertFalse(primary.isEnabled)
        XCTAssertFalse(reference.exists)
        for button in [primary, app.buttons["Reset"], app.buttons["About these positions"]] { assertEasyToTap(button) }
        capture("1 first screen")

        tapTable(x: 2.5, y: 2.6)
        XCTAssertTrue(primary.isEnabled)
        XCTAssertFalse(reference.exists)
        XCTAssertEqual(heading.label, "After the 7, where would you leave the cue ball for the 8?")
        capture("2 placed")

        primary.tap()
        XCTAssertTrue(reference.waitForExistence(timeout: 2))
        XCTAssertEqual(heading.label, "Which position gives you the 8 you would rather shoot?")
        XCTAssertFalse(replay.exists)
        capture("3 compared")

        app.buttons["Retry"].tap()
        XCTAssertFalse(reference.exists)
        XCTAssertFalse(primary.isEnabled)
        XCTAssertEqual(placement.value as? String, "Not placed")

        tapTable(x: 2.5, y: 2.6)
        primary.tap()
        primary.tap()
        XCTAssertEqual(app.staticTexts["progress"].label, "2 of 2")
        XCTAssertFalse(reference.exists)
        XCTAssertEqual(placement.value as? String, "Not placed")

        tapTable(x: 6, y: 3.2)
        primary.tap()
        XCTAssertEqual(primary.label, "See all positions")
        primary.tap()
        XCTAssertTrue(app.buttons["summary-1"].waitForExistence(timeout: 2))
        capture("4 summary")

        app.buttons["summary-1"].tap()
        XCTAssertEqual(app.staticTexts["progress"].label, "2 of 2")
        tapTable(x: 3, y: 3)
        primary.tap()
        primary.tap()
        app.buttons["Play again"].tap()
        XCTAssertEqual(app.staticTexts["progress"].label, "1 of 2")
        XCTAssertFalse(reference.exists)
    }

    func testDraggingOntoABallKeepsTheLastFreeSpot() throws {
        launch(study: try file(Samples.json()))
        tapTable(x: 1.5, y: 2.5)
        XCTAssertEqual(app.staticTexts["message"].label, "Too close to the 2.")
        XCTAssertFalse(primary.isEnabled)

        tapTable(x: 5, y: 3)
        XCTAssertEqual(app.staticTexts["message"].label, "Drag it, or use the arrows for small moves.")
        tableCoordinate(x: 5, y: 3).press(forDuration: 0.1, thenDragTo: tableCoordinate(x: 1.5, y: 2.5))
        XCTAssertEqual(app.staticTexts["message"].label, "Too close to the 2.")
        let last = placement.value as? String
        XCTAssertNotEqual(last, spoken("5", "3"))
        capture("dragged onto a ball")
        try audit()

        tapTable(x: 0, y: 2)
        XCTAssertEqual(app.staticTexts["message"].label, "The cue ball has to stay on the cloth.")
        XCTAssertEqual(placement.value as? String, last)
    }

    /// Fingers rarely land on the center of the mark. A touch inside the ring keeps that offset, and one beside it
    /// moves the mark to the finger, however long it lasts.
    func testPickingUpAndCorrectingTheMark() throws {
        launch(study: try file(Samples.json()))
        tapTable(x: 5, y: 3)
        let offset = CGVector(dx: 0, dy: 9)
        tableCoordinate(x: 5, y: 3).withOffset(offset)
            .press(forDuration: 0.1, thenDragTo: tableCoordinate(x: 6, y: 1).withOffset(offset))
        XCTAssertEqual(placement.value as? String, spoken("6", "1"))

        let oneDiamond = placement.frame.height / 8
        tableCoordinate(x: 6, y: 1).withOffset(CGVector(dx: 18, dy: 0)).press(forDuration: 0.6)
        let quarters = Int(((1 + 18 / oneDiamond) * 4).rounded())
        XCTAssertEqual(placement.value as? String, spoken("6", quarters == 5 ? "1¼" : "1½"))
    }

    func testEveryArrowMovesTheCueBallItsOwnWay() throws {
        launch(study: try file(Samples.json()))
        tapTable(x: 4, y: 2)
        for (arrow, height, side) in [("up", "4¼", "2"), ("right", "4¼", "2¼"), ("down", "4", "2¼"), ("left", "4", "2")] {
            let button = app.buttons["Move \(arrow)"]
            assertEasyToTap(button)
            for _ in 0..<5 { button.tap() }
            XCTAssertEqual(placement.value as? String, spoken(height, side), arrow)
        }
    }

    /// Longer messages, the arrows and the replay link come and go. The table must not move under the finger.
    func testTheTableHoldsStillAtEveryStandardTextSize() throws {
        for (study, size) in [(try file(Samples.json()), "L"), (try file(Samples.json()), "XXXL"), (nil, "XXXL")] {
            let name = "steady \(size) \(study == nil ? "example" : "match")"
            launch(study: study, textSize: size)
            let start = placement.frame
            XCTAssertGreaterThan(start.height, 250, name)
            tapTable(x: 5, y: 2)
            XCTAssertTrue(primary.isEnabled, name)
            XCTAssertEqual(placement.frame, start, name)
            tapTable(x: 0, y: 2)
            XCTAssertEqual(app.staticTexts["message"].label, "The cue ball has to stay on the cloth.", name)
            XCTAssertEqual(placement.frame, start, name)
            capture("\(name) refused")
            primary.tap()
            XCTAssertTrue(reference.waitForExistence(timeout: 2))
            XCTAssertEqual(placement.frame, start, name)
            capture("\(name) compared")
        }
    }

    func testAComparedPositionSurvivesLeavingTheApp() throws {
        launch(study: try file(Samples.json()))
        tapTable(x: 5, y: 3)
        XCTAssertFalse(replay.exists)
        primary.tap()
        XCTAssertTrue(replay.exists)
        let before = placement.value as? String

        XCUIDevice.shared.press(.home)
        XCTAssertTrue(app.wait(for: .runningBackground, timeout: 5) || app.state == .runningBackgroundSuspended)
        app.activate()

        XCTAssertTrue(reference.waitForExistence(timeout: 5))
        XCTAssertEqual(placement.value as? String, before)
        XCTAssertEqual(app.staticTexts["progress"].label, "1 of 2")
    }

    func testABrokenLocalStudyIsReportedAndNotAttributed() throws {
        launch(study: try file(Samples.changingFirstCase { $0["target"] = 7 }))
        XCTAssertTrue(app.staticTexts["diagnostic"].label.contains("the ball to pocket or the next ball is missing"))
        XCTAssertTrue(app.staticTexts["Practice table"].exists)
        XCTAssertEqual(primary.label, "Compare with example")
        try audit()
        capture("broken study")
    }

    func testEveryCaseOfAnInventedMatch() throws {
        try walk(study: try file(Samples.json()))
    }

    /// Walks a study kept outside the repository.
    /// Run with TEST_RUNNER_STROKELAB_WALK_STUDY=/absolute/path/to/study.json.
    func testEveryCaseOfASuppliedStudy() throws {
        guard let path = ProcessInfo.processInfo.environment["STROKELAB_WALK_STUDY"] else {
            throw XCTSkip("no study supplied")
        }
        try walk(study: path)
    }

    private func walk(study path: String) throws {
        let study = try XCTUnwrap(JSONSerialization.jsonObject(with: Data(contentsOf: URL(filePath: path))) as? [String: Any])
        let cases = try XCTUnwrap(study["cases"] as? [[String: Any]])
        launch(study: path)
        for index in cases.indices {
            XCTAssertEqual(app.staticTexts["progress"].label, "\(index + 1) of \(cases.count)")
            XCTAssertFalse(reference.exists)
            capture("case \(index + 1) start")
            tapTable(x: 4.6, y: 1.4)
            capture("case \(index + 1) placed")
            primary.tap()
            XCTAssertTrue(reference.waitForExistence(timeout: 2))
            XCTAssertEqual(replay.exists, study["videoId"] is String && cases[index]["replaySeconds"] is Int)
            capture("case \(index + 1) compared")
            primary.tap()
        }
        XCTAssertTrue(app.buttons["summary-\(cases.count - 1)"].waitForExistence(timeout: 2))
        capture("summary")
    }

    // MARK: Accessibility

    func testLargestTextKeepsTheTableAndButtonsUsable() throws {
        launch(study: try file(Samples.json()), textSize: "AccessibilityXXXL")
        capture("largest text first screen")
        XCTAssertTrue(primary.isHittable)
        XCTAssertLessThan(placement.frame.minY, primary.frame.minY - 100, "the table shows without scrolling")
        XCTAssertGreaterThan(placement.frame.height, 300)
        XCTAssertGreaterThan(app.staticTexts["message"].frame.height, 60, "the large text size took effect")
        scrollTableIntoView()
        tapTable(x: 5, y: 3)
        XCTAssertTrue(primary.isEnabled)
        capture("largest text placed")
        primary.tap()
        XCTAssertTrue(reference.waitForExistence(timeout: 2))
        capture("largest text compared")
        let retry = app.buttons["Retry"]
        scroll { retry.exists && retry.frame.maxY <= primary.frame.minY }
        capture("largest text retry")
        retry.tap()
        XCTAssertFalse(reference.exists)
    }

    func testAccessibilityAudit() throws {
        try auditEveryScreen("light", in: .light)
        XCTAssertGreaterThan(try brightness(), 0.8, "the app is light")
    }

    func testAccessibilityAuditInDarkMode() throws {
        try auditEveryScreen("dark", in: .dark)
        XCTAssertLessThan(try brightness(), 0.2, "the app is dark")
    }

    private func auditEveryScreen(_ name: String, in appearance: XCUIDevice.Appearance) throws {
        let before = XCUIDevice.shared.appearance
        XCUIDevice.shared.appearance = appearance
        addTeardownBlock { @MainActor in XCUIDevice.shared.appearance = before }
        launch(study: try file(Samples.json()))
        try audit()
        for _ in 1...2 {
            tapTable(x: 5, y: 3)
            try audit()
            primary.tap()
            try audit()
            capture("\(name) compared")
            primary.tap()
        }
        try audit(pictures: 2)
        capture("\(name) summary")
        app.buttons["Play again"].tap()
        app.buttons["About these positions"].tap()
        XCTAssertTrue(app.buttons["Done"].waitForExistence(timeout: 2))
        capture("\(name) about")
        try audit()
    }

    /// The table itself needs a named element for each ball, in words that keep its doubt.
    func testVoiceOverNamesTheBalls() throws {
        launch(study: try file(Samples.json()))
        XCTAssertTrue(app.otherElements["1 ball, to pocket"].exists)
        XCTAssertTrue(app.otherElements["Possibly the 5 ball, number uncertain"].exists)
        XCTAssertTrue(app.otherElements["Cue ball before the shot"].exists)
        tapTable(x: 5, y: 3)
        primary.tap()
        XCTAssertTrue(app.otherElements["2 ball, next to shoot"].waitForExistence(timeout: 2))
        XCTAssertFalse(app.otherElements["1 ball, to pocket"].exists)
        XCTAssertFalse(app.otherElements["Cue ball before the shot"].exists)
    }

    // MARK: Helpers

    private var heading: XCUIElement { app.descendants(matching: .any)["heading"] }
    private var primary: XCUIElement { app.buttons["primary"] }
    private var replay: XCUIElement { app.descendants(matching: .any)["replay"] }
    private var placement: XCUIElement { app.otherElements["placement"] }
    private var reference: XCUIElement { app.otherElements["reference"] }

    /// An empty path makes the app ignore a study copied into the simulator by hand.
    private func launch(study path: String?, textSize: String? = nil) {
        app.launchEnvironment["STROKELAB_LOCAL_STUDY"] = path ?? ""
        if let textSize {
            app.launchArguments = ["-UIPreferredContentSizeCategoryName", "UICTContentSizeCategory\(textSize)"]
        }
        app.launch()
    }

    private func file(_ data: Data) throws -> String {
        let url = FileManager.default.temporaryDirectory.appending(path: "\(UUID().uuidString).json")
        try data.write(to: url)
        addTeardownBlock { try FileManager.default.removeItem(at: url) }
        return url.path
    }

    /// The placement element covers the cloth exactly, so diamonds map to fractions of its frame.
    private func tableCoordinate(x: Double, y: Double) -> XCUICoordinate {
        placement.coordinate(withNormalizedOffset: CGVector(dx: y / 4, dy: 1 - x / 8))
    }

    private func tapTable(x: Double, y: Double) {
        tableCoordinate(x: x, y: y).tap()
    }

    private func spoken(_ height: String, _ side: String) -> String {
        "\(height) diamonds up from the bottom rail, \(side) \(side == "1" ? "diamond" : "diamonds") in from the left rail"
    }

    private func assertEasyToTap(_ element: XCUIElement, line: UInt = #line) {
        XCTAssertGreaterThanOrEqual(element.frame.width.rounded(), 44, element.label, line: line)
        XCTAssertGreaterThanOrEqual(element.frame.height.rounded(), 44, element.label, line: line)
    }

    /// Left out: text size and clipping, because that audit changes the size mid-run, the layout rebuilds and
    /// every text is reported without an element (`testLargestTextKeepsTheTableAndButtonsUsable` covers part of
    /// it), and element detection, because labels on the table are hidden and named by other elements.
    /// Contrast is skipped for disabled controls, which have no requirement (WCAG 1.4.3). The audit also measures
    /// the summary's pictures of tables as text, so each of them may be reported once.
    private func audit(pictures: Int = 0) throws {
        // System buttons cross-fade their labels, which the audit measures as low contrast.
        _ = XCTWaiter.wait(for: [expectation(description: "the screen has settled")], timeout: 1)
        var pictures = pictures
        try app.performAccessibilityAudit(for: [.contrast, .hitRegion, .sufficientElementDescription, .trait]) { issue in
            guard issue.auditType == .contrast else { return false }
            if issue.element?.isEnabled == false { return true }
            guard issue.element?.label.hasPrefix("From the ") == true else { return false }
            pictures -= 1
            return pictures >= 0
        }
    }

    /// Scrolls from the page margin, because a drag on the table places the cue ball.
    private func scrollTableIntoView() {
        scroll { placement.frame.maxY <= primary.frame.minY }
    }

    private func scroll(until isDone: () -> Bool) {
        let margin = app.coordinate(withNormalizedOffset: CGVector(dx: 0.02, dy: 0.5))
        for _ in 0..<12 where !isDone() {
            margin.press(forDuration: 0.05, thenDragTo: margin.withOffset(CGVector(dx: 0, dy: -120)))
        }
        XCTAssertTrue(isDone())
    }

    /// The mean brightness of the bottom left corner, where only the background shows.
    private func brightness() throws -> Double {
        let image = try XCTUnwrap(app.screenshot().image.cgImage)
        let corner = try XCTUnwrap(image.cropping(to: CGRect(x: 2, y: image.height * 2 / 3, width: 1, height: 1)))
        var level: UInt8 = 255
        let context = try XCTUnwrap(CGContext(data: &level, width: 1, height: 1, bitsPerComponent: 8, bytesPerRow: 1,
                                              space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue))
        context.draw(corner, in: CGRect(x: 0, y: 0, width: 1, height: 1))
        return Double(level) / 255
    }

    private func capture(_ name: String) {
        let attachment = XCTAttachment(screenshot: app.screenshot())
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
