import SwiftUI

/// Every compared position side by side. A tap returns to that decision.
struct SummaryView: View {
    let state: ChallengeState
    let retry: (Int) -> Void
    let startOver: () -> Void

    @Environment(\.dynamicTypeSize) private var typeSize

    private var columns: [GridItem] {
        Array(repeating: GridItem(.flexible(), spacing: 16), count: typeSize.isAccessibilitySize ? 1 : 2)
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                VStack(alignment: .leading, spacing: 6) {
                    Text(state.study.setDescription)
                        .font(.title2.weight(.semibold))
                        .accessibilityAddTraits(.isHeader)
                    Text("Tap a table to try that position again.")
                        .font(.subheadline)
                        .foregroundStyle(Theme.mutedInk)
                }
                key
                LazyVGrid(columns: columns, spacing: 20) {
                    ForEach(Array(state.study.cases.enumerated()), id: \.element.id) { index, rackCase in
                        if let answer = state.answers[index] {
                            position(rackCase, answer: answer, index: index)
                        }
                    }
                }
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 12)
        }
        .pinnedBelow(PrimaryButton(title: "Play again", action: startOver))
    }

    private var key: some View {
        HStack(spacing: 8) {
            tag("You", "circle", Theme.player)
            tag(state.study.referenceTag, "diamond", Theme.reference)
        }
    }

    /// The symbol has the shape of the mark on the table, so the key works without color.
    private func tag(_ text: String, _ symbol: String, _ color: Color) -> some View {
        Label(text, systemImage: symbol)
            .font(.footnote.weight(.semibold))
            .foregroundStyle(Theme.onMark)
            .padding(.horizontal, 8)
            .padding(.vertical, 3)
            .background(color, in: RoundedRectangle(cornerRadius: 6, style: .continuous))
    }

    private func position(_ rackCase: RackCase, answer: TablePoint, index: Int) -> some View {
        Button { retry(index) } label: {
            VStack(alignment: .leading, spacing: 8) {
                GeometryReader { proxy in
                    TableDrawing(content: TableContent(answer: answer, to: rackCase), geometry: TableGeometry(fitting: proxy.size))
                }
                .aspectRatio(TableSpec.outerWidth / TableSpec.outerLength, contentMode: .fit)
                Text("From the \(rackCase.target) to the \(rackCase.next)").font(.subheadline.weight(.semibold))
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityElement()
        .accessibilityLabel("From the \(rackCase.target) to the \(rackCase.next)")
        .accessibilityValue(answer.separation(from: rackCase.cueReference))
        .accessibilityHint("Tries this position again")
        .accessibilityAddTraits(.isButton)
        .accessibilityIdentifier("summary-\(index)")
    }
}
