import Foundation

struct LoadedStudy {
    let study: RackStudy
    /// Why a local study was not used. The bundled example is shown instead.
    var diagnostic: String?
}

enum StudyLibrary {
    static func load() throws -> LoadedStudy {
        #if DEBUG
        if let url = localStudyURL() {
            do {
                return LoadedStudy(study: try RackStudy(validating: Data(contentsOf: url)))
            } catch {
                return LoadedStudy(study: try bundledExample(), diagnostic: error.localizedDescription)
            }
        }
        #endif
        return LoadedStudy(study: try bundledExample())
    }

    static func bundledExample() throws -> RackStudy {
        guard let url = Bundle.main.url(forResource: "example.practice", withExtension: "json") else {
            throw StudyError.unreadable("the bundled example is missing")
        }
        let study = try RackStudy(validating: Data(contentsOf: url))
        guard study.distribution == .example else {
            throw StudyError.unsupported("the bundled study is not an example")
        }
        return study
    }

    #if DEBUG
    /// A study copied into the app container by hand, see ios/README.md. Tests set the environment variable
    /// to a file of their own, or to nothing to ignore a copied study.
    static func localStudyURL(
        environment: [String: String] = ProcessInfo.processInfo.environment, support: URL = .applicationSupportDirectory
    ) -> URL? {
        if let path = environment["STROKELAB_LOCAL_STUDY"] {
            return path.isEmpty ? nil : URL(filePath: path)
        }
        let url = support.appending(path: "LocalStudy/study.json")
        return FileManager.default.fileExists(atPath: url.path) ? url : nil
    }
    #endif
}
