import SwiftUI

/// One decision at a time: place the cue ball, compare, then retry or move on.
struct ChallengeView: View {
    let diagnostic: String?

    @State private var state: ChallengeState
    @State private var issue: PlacementIssue?
    @State private var isShowingInfo = false
    @AccessibilityFocusState private var isHeadingFocused: Bool
    @Environment(\.dynamicTypeSize) private var typeSize
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    init(loaded: LoadedStudy) {
        diagnostic = loaded.diagnostic
        _state = State(initialValue: ChallengeState(study: loaded.study))
    }

    var body: some View {
        Group {
            if state.phase == .finished {
                SummaryView(state: state, retry: { index in change { $0.open(index) } }, startOver: { change { $0.startOver() } })
            } else {
                practice
            }
        }
        .background(Theme.paper.ignoresSafeArea())
        .foregroundStyle(Theme.ink)
        .sheet(isPresented: $isShowingInfo) { StudyInfoView(study: state.study) }
        .sensoryFeedback(.impact(weight: .medium), trigger: state.isCompared) { _, isCompared in isCompared }
        .sensoryFeedback(.selection, trigger: issue) { _, issue in issue != nil }
    }

    /// At accessibility text sizes the words scroll and the primary button stays in reach.
    @ViewBuilder
    private var practice: some View {
        if typeSize.isAccessibilitySize {
            ScrollView {
                VStack(spacing: 16) {
                    header.dynamicTypeSize(...DynamicTypeSize.accessibility2)
                    table.containerRelativeFrame(.vertical) { height, _ in height * 0.85 }
                    row(message, replay: state.replayURL, showsArrows: isAdjustable)
                    secondaryButton.controlSize(.large)
                }
                .padding(.horizontal, 16)
            }
            .pinnedBelow(primaryButton)
        } else {
            VStack(spacing: 8) {
                header.padding(.horizontal, 16)
                table.padding(.horizontal, 8)
                strip.padding(.horizontal, 16)
                HStack(spacing: 12) {
                    secondaryButton
                    primaryButton
                }
                .controlSize(.large)
                .padding(.horizontal, 16)
            }
            .padding(.bottom, 8)
        }
    }

    // MARK: Header

    private var header: some View {
        VStack(alignment: .leading, spacing: 2) {
            HStack(spacing: 4) {
                if !typeSize.isAccessibilitySize {
                    Text(state.study.title).fontWeight(.semibold)
                    Spacer(minLength: 8)
                }
                Text("\(state.index + 1) of \(state.study.cases.count)")
                    .monospacedDigit()
                    .foregroundStyle(Theme.mutedInk)
                    .accessibilityIdentifier("progress")
                Button { isShowingInfo = true } label: {
                    Image(systemName: "info.circle").frame(minWidth: 44, minHeight: 44).contentShape(Rectangle())
                }
                .accessibilityLabel("About these positions")
                .padding(.trailing, -12)
                if typeSize.isAccessibilitySize { Spacer(minLength: 0) }
            }
            .font(.subheadline)
            if typeSize.isAccessibilitySize {
                Text(state.study.title).font(.subheadline.weight(.semibold))
            }
            if let diagnostic {
                Label("\(diagnostic) Showing the example.", systemImage: "exclamationmark.triangle.fill")
                    .font(.footnote)
                    .foregroundStyle(Theme.alert)
                    .fixedSize(horizontal: false, vertical: true)
                    .accessibilityIdentifier("diagnostic")
                    .padding(.bottom, 6)
            }
            heading
        }
    }

    /// The other sentence takes up space unseen, so the table keeps its size when one replaces the other.
    private var heading: some View {
        ZStack(alignment: .topLeading) {
            let prompt = state.study.prompt(for: state.current)
            Text(state.isCompared ? prompt : state.current.question)
            Text(state.isCompared ? state.current.question : prompt).hidden()
        }
        .font(.title3.weight(.semibold))
        .fixedSize(horizontal: false, vertical: true)
        .frame(maxWidth: .infinity, alignment: .leading)
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(.isHeader)
        .accessibilityIdentifier("heading")
        .accessibilityFocused($isHeadingFocused)
    }

    /// Only comparing is animated. Moving on replaces the table at once, so nothing from the last position lingers.
    private var table: some View {
        PoolTableView(state: state, place: { issue = state.place($0) }, nudge: nudge, placeInMiddle: {
            issue = nil
            state.placeInMiddle()
        })
        .animation(state.isCompared && !reduceMotion ? .snappy : nil, value: state.isCompared)
    }

    // MARK: Strip

    /// The longest texts take up space unseen, so the table keeps its size through a touch and a comparison.
    private var strip: some View {
        ZStack {
            Group {
                row(Self.adjustHint, showsArrows: true)
                row(comparison(TablePoint(x: 0, y: 0).separation(from: TablePoint(x: 3.75, y: 0))),
                    replay: state.study.replayURL(for: state.current))
            }
            .hidden()
            .accessibilityHidden(true)
            row(message, replay: state.replayURL, showsArrows: isAdjustable)
        }
    }

    private func row(_ text: String, replay: URL? = nil, showsArrows: Bool = false) -> some View {
        let layout = typeSize.isAccessibilitySize
            ? AnyLayout(VStackLayout(alignment: .leading, spacing: 12)) : AnyLayout(HStackLayout(spacing: 12))
        return layout {
            Text(text)
                .font(.footnote)
                .foregroundStyle(issue == nil ? Theme.mutedInk : Theme.alert)
                .fixedSize(horizontal: false, vertical: true)
                .frame(maxWidth: .infinity, alignment: .leading)
                .accessibilityIdentifier("message")
            if let replay { replayLink(replay) }
            if showsArrows { NudgePad(nudge: nudge) }
        }
    }

    private static let adjustHint = "Drag it, or use the arrows for small moves."

    private var isAdjustable: Bool { state.placement != nil && !state.isCompared }

    private var message: String {
        if let issue { return issue.message }
        if let placement = state.placement, let reference = state.reference {
            return comparison(placement.separation(from: reference))
        }
        return state.placement == nil ? "Tap the table to place the cue ball." : Self.adjustHint
    }

    private func comparison(_ separation: String) -> String { "\(separation) \(state.study.referenceCaveat)" }

    private func replayLink(_ url: URL) -> some View {
        Link(destination: url) {
            VStack(alignment: .leading, spacing: 0) {
                Label("Watch the shot", systemImage: "play.fill").font(.subheadline.weight(.semibold))
                Text("YouTube, needs internet").font(.caption)
            }
            .multilineTextAlignment(.leading)
        }
        .buttonStyle(.bordered)
        .accessibilityIdentifier("replay")
    }

    // MARK: Actions

    private var secondaryButton: some View {
        Button { change { $0.reset() } } label: {
            Text(state.isCompared ? "Retry" : "Reset").fontWeight(.semibold)
                .frame(maxWidth: typeSize.isAccessibilitySize ? .infinity : nil)
                .transaction { $0.animation = nil }
        }
        .buttonStyle(.bordered)
        .disabled(state.placement == nil)
    }

    private var primaryButton: some View {
        PrimaryButton(title: primaryTitle) { change { $0.isCompared ? $0.advance() : $0.compare() } }
            .disabled(state.placement == nil)
            .accessibilityIdentifier("primary")
    }

    private var primaryTitle: String {
        guard state.isCompared else { return state.study.compareTitle }
        return state.isComplete ? "See all positions" : "Next position"
    }

    // MARK: Changes

    /// VoiceOver says why a move was refused, since the mark did not move.
    private func nudge(x: Double, y: Double) {
        issue = state.nudge(x: x, y: y)
        if let issue { AccessibilityNotification.Announcement(issue.message).post() }
    }

    /// Changes the step, clears the last message and sends VoiceOver to the new question.
    private func change(_ update: (inout ChallengeState) -> Void) {
        issue = nil
        update(&state)
        isHeadingFocused = true
    }
}
