import GymprintCore
import SwiftUI

@main
struct GymprintApp: App {
    private let server = BuildVariant.server()

    var body: some Scene {
        WindowGroup {
            StartScreen(server: server)
        }
    }
}
