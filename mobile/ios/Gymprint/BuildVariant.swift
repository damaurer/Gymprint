import Foundation
import GymprintCore

/// Umgebung und Server aus der Info.plist (Werte aus Config/*.xcconfig), geprüft vom Kern.
enum BuildVariant {
    static func server(in bundle: Bundle = .main) -> ServerConfig {
        ServerConfig.companion.of(
            environmentKey: value("GymprintEnvironment", in: bundle),
            host: value("GymprintServerHost", in: bundle)
        )
    }

    private static func value(_ key: String, in bundle: Bundle) -> String {
        guard let value = bundle.object(forInfoDictionaryKey: key) as? String else {
            preconditionFailure("\(key) fehlt in der Info.plist")
        }
        return value
    }
}
