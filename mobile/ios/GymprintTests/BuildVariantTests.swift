@testable import Gymprint
import GymprintCore
import XCTest

/// Läuft je Schema: Kennung und Adresse aus den xcconfig-Dateien sind für den Kern gültig.
final class BuildVariantTests: XCTestCase {
    func testTheCoreAcceptsTheVariant() {
        let server = BuildVariant.server()
        let suffix = server.environment == .production ? "" : ".\(server.environment.key)"

        XCTAssertEqual(Bundle.main.bundleIdentifier, "app.gymprint\(suffix)")
        XCTAssertTrue(server.baseUrl.hasPrefix(server.environment == .local ? "http://" : "https://"))
    }

    func testTextsAreTranslated() {
        for language in ["de", "en"] {
            let path = Bundle.main.path(forResource: language, ofType: "lproj")
            XCTAssertNotNil(path, language)
            let text = path.flatMap(Bundle.init(path:))?.localizedString(forKey: "start.server %@", value: nil, table: nil)
            XCTAssertEqual(text, "Server: %@", language)
        }
    }
}
