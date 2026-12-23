import CoreGraphics
import Testing
@testable import StrokeLab

struct TableGeometryTests {
    /// Expected values come from the contract in the milestone brief, not from this implementation.
    @Test(arguments: [
        (0, 0, 20, 690),
        (8, 4, 340, 50),
        (4.54, 3.04, 263.2, 326.8),
        (1.82, 3.46, 296.8, 544.4),
    ] as [(Double, Double, Double, Double)])
    func contractExamples(x: Double, y: Double, screenX: Double, screenY: Double) {
        let geometry = TableGeometry(origin: CGPoint(x: 20, y: 50), scale: 80)
        let screen = geometry.screen(TablePoint(x: x, y: y))
        #expect(abs(screen.x - screenX) < 1e-9)
        #expect(abs(screen.y - screenY) < 1e-9)
    }

    @Test(arguments: [
        TableGeometry(origin: CGPoint(x: 20, y: 50), scale: 80),
        TableGeometry(origin: CGPoint(x: -13.5, y: 207.25), scale: 41.3),
        TableGeometry(origin: CGPoint(x: 3, y: 0), scale: 233.7),
    ])
    func screenToTableInvertsTableToScreen(geometry: TableGeometry) {
        for x in stride(from: 0.0, through: 8, by: 0.37) {
            for y in stride(from: 0.0, through: 4, by: 0.29) {
                let point = TablePoint(x: x, y: y)
                #expect(geometry.table(geometry.screen(point)).distance(to: point) < 1e-9)
            }
        }
    }

    @Test(arguments: [CGSize(width: 343, height: 430), CGSize(width: 200, height: 900), CGSize(width: 900, height: 500)])
    func fittedTableKeepsItsShapeInsideTheSpace(size: CGSize) {
        let geometry = TableGeometry(fitting: size)
        let cloth = geometry.cloth, outline = geometry.outline
        #expect(abs(outline.width - size.width) < 1e-9 || abs(outline.height - size.height) < 1e-9)
        #expect(outline.width <= size.width + 1e-9 && outline.height <= size.height + 1e-9)
        #expect(abs(cloth.height / cloth.width - 2) < 1e-9)
        #expect(abs(cloth.midX - size.width / 2) < 1e-9)
        #expect(abs(cloth.midY - size.height / 2) < 1e-9)
        #expect(cloth.minX > 0 && cloth.minY > 0)
    }

    @Test func loupeCentresTheChosenPoint() {
        let point = TablePoint(x: 1.82, y: 3.46)
        let loupe = TableGeometry(origin: CGPoint(x: 9, y: 31), scale: 50)
            .magnified(by: 3, placing: point, at: CGPoint(x: 60, y: 60))
        #expect(loupe.scale == 150)
        #expect(abs(loupe.screen(point).x - 60) < 1e-9)
        #expect(abs(loupe.screen(point).y - 60) < 1e-9)
    }

    private static let five = Ball(number: 5, position: TablePoint(x: 3, y: 2), labelConfidence: .authored)

    @Test(arguments: [
        (4, 2.5, nil),
        (0.09, 2, nil), (7.91, 2, nil), (3, 0.09, nil), (3, 3.91, nil),
        (0.08, 2, .offTable), (7.92, 2, .offTable), (3, 0.08, .offTable), (3, 3.92, .offTable),
        (-1, 2, .offTable), (.nan, 2, .offTable), (4, .infinity, .offTable),
        (0.1, 0.1, .inPocket), (0.1, 3.9, .inPocket), (7.9, 0.1, .inPocket), (7.9, 3.9, .inPocket),
        (4, 0.1, .inPocket), (4, 3.9, .inPocket), (4.14, 0.09, .inPocket), (4.15, 0.09, nil),
        (3, 2.18, nil), (3, 2.17, .touchesBall(5)), (3, 2, .touchesBall(5)),
    ] as [(Double, Double, PlacementIssue?)])
    func placementRules(x: Double, y: Double, expected: PlacementIssue?) {
        #expect(TableSpec.issue(at: TablePoint(x: x, y: y), among: [Self.five]) == expected)
    }
}
