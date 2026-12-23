import SwiftUI

/// Where the positions come from and what they do not claim.
struct StudyInfoView: View {
    let study: RackStudy

    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            List {
                Section {
                    fact("Set", study.setDescription)
                    if let rack = study.rack {
                        fact("Event", study.event)
                        fact("Round", "\(study.round), rack \(rack)")
                    }
                }
                .listRowBackground(Color.clear)
                Section {
                    ForEach(study.notes, id: \.self) { Text($0) }
                } header: {
                    Text("What you are looking at").font(.headline).foregroundStyle(Theme.ink).textCase(nil)
                }
                .listRowBackground(Color.clear)
            }
            .listStyle(.plain)
            .scrollContentBackground(.hidden)
            .background(Theme.paper)
            .foregroundStyle(Theme.ink)
            .navigationTitle("About these positions")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) { Button("Done") { dismiss() } }
            }
        }
        .presentationDetents([.medium, .large])
    }

    private func fact(_ name: String, _ value: String) -> some View {
        LabeledContent(name) { Text(value).foregroundStyle(Theme.mutedInk) }
    }
}
