import GymprintCore
import SwiftUI

/// Platzhalter bis zum App-Rahmen (#3452): zeigt die Marke und außerhalb der Produktion Umgebung und Server.
struct StartScreen: View {
    let server: ServerConfig

    var body: some View {
        ZStack {
            Color("Ground").ignoresSafeArea()
            VStack(spacing: 12) {
                Image("LaunchMark")
                    .resizable()
                    .scaledToFit()
                    .frame(width: 96, height: 96)
                    .accessibilityHidden(true)
                Text(verbatim: "Gymprint")
                    .font(.largeTitle.bold())
                    .accessibilityAddTraits(.isHeader)
                if server.environment != .production {
                    Text("start.environment \(server.environment.key)")
                    Text("start.server \(server.baseUrl)")
                }
            }
            .multilineTextAlignment(.center)
            .foregroundStyle(.white)
            .padding(24)
        }
    }
}
