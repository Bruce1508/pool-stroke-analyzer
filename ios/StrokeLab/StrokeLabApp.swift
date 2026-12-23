import SwiftUI

@main
struct StrokeLabApp: App {
    private let study = Result { try StudyLibrary.load() }

    var body: some Scene {
        WindowGroup {
            switch study {
            case .success(let loaded):
                ChallengeView(loaded: loaded)
            case .failure(let error):
                ContentUnavailableView("No positions to practice", systemImage: "exclamationmark.triangle",
                                       description: Text(error.localizedDescription))
            }
        }
    }
}
