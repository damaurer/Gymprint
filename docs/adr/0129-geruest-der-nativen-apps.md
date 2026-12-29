# ADR 0129: Gerüst der nativen Apps

- Status: angenommen
- Datum: 29.12.2026
- Bezug: #3443, Epic #3440, ADR 0126 (native Apps), ADR 0127 (Anmeldung der Apps), ADR 0002 und 0003 (Lieferkette)

## Kontext

ADR 0126 legt SwiftUI, Jetpack Compose und einen Kern in Kotlin Multiplatform fest. Dieses Gerüst bestimmt, wie die drei
Teile gebaut werden, woher sie ihre Serveradresse kennen und wie ihre Lieferkette abgesichert ist.

## Entscheidung

1. **Aufbau:** ein Gradle-Build in `mobile/` mit `:shared` (Kern) und `:android` (Ordner `android/app`). Die iOS-App baut Xcode;
   das Projekt erzeugt XcodeGen aus `ios/project.yml`, `Gymprint.xcodeproj` liegt nicht im Repository. Den Kern bindet Xcode über
   `:shared:embedAndSignAppleFrameworkForXcode` als statisches Framework `GymprintCore` ein.
2. **Versionen:** exakt in `gradle/libs.versions.toml`. Kotlin 2.5.0, Gradle 9.8.1 und Android-Gradle-Plugin 9.4.1 sind die
   neuesten, die Kotlin Multiplatform zusammen unterstützt; neuere Fassungen von Gradle und AGP warten auf Kotlin. Alle Versionen
   sind mindestens 7 Tage alt. Dynamische Versionen brechen den Bau ab.
3. **Prüfsummen:** Gradle-Wrapper mit SHA-256, jede Abhängigkeit mit SHA-256 in `gradle/verification-metadata.xml`, auch die
   Bauwerkzeuge für macOS und Windows. Neu geschrieben wird die Datei nur mit `tools/update-verification.sh`. Quellen nur Google
   (`androidx`, `com.android`, `com.google.android`, `com.google.testing`) und Maven Central.
4. **Umgebungen:** `local`, `staging` und `production` als Android-Varianten und Xcode-Schemas, mit eigener App-Kennung
   (`app.gymprint.local`, `app.gymprint.staging`, `app.gymprint`), damit alle nebeneinander installiert sein können. `local` gibt
   es nur als Debug-Fassung.
5. **Serveradresse:** gemeinsam für beide Apps in `config/servers.xcconfig`, nur Host und Port. `ServerConfig` im Kern prüft den
   Wert und ergänzt das Schema: `http` nur für `local`, sonst immer `https`. Das Repository ist öffentlich, deshalb stehen für
   `staging` und `production` Platzhalter unter `.invalid`. Echte Werte kommen aus `config/servers.local.xcconfig` oder aus der CI.
6. **Mindestversionen:** iOS 17.4 und Android 9 (API 28), nur Apple Silicon für den Simulator.
7. **Datensicherung des Geräts:** auf Android aus, für Cloud und Umzug auf ein neues Gerät. Die Daten kommen vom Server, und
   Anmeldedaten verlassen das Gerät nicht.

## Abhängigkeiten

| Paket | Lizenz | Wofür |
|---|---|---|
| Ktor (Client, OkHttp, Darwin, Mock) | Apache-2.0 | HTTP im Kern über die Technik des jeweiligen Systems |
| kotlinx.serialization, kotlinx.coroutines | Apache-2.0 | JSON und Nebenläufigkeit im Kern |
| SQLDelight | Apache-2.0 | Lokale Datenbank mit geprüftem SQL auf beiden Systemen |
| Jetpack Compose, Activity, SplashScreen, AndroidX Test | Apache-2.0 | Oberfläche und Tests der Android-App |
| JUnit 4 | EPL-1.0 | Nur Tests |
| XcodeGen | MIT | Nur Werkzeug, erzeugt das Xcode-Projekt |

## Verworfen

- **Xcode-Projekt im Repository:** Änderungen sind kaum lesbar und führen ständig zu Konflikten.
- **CocoaPods oder Swift Package für den Kern:** zusätzlicher Schritt ohne Nutzen, solange App und Kern im selben Repository liegen.
- **Serveradresse zur Laufzeit wählen:** praktisch zum Testen, aber eine ausgelieferte App ließe sich auf fremde Server umlenken.
- **Signaturprüfung der Abhängigkeiten (PGP):** viele Pakete sind nicht oder mit wechselnden Schlüsseln signiert; die Prüfsummen
  decken ausgetauschte Dateien ab.

## Folgen

- Nicht von den Prüfsummen erfasst: LLVM und libffi, die der Kotlin/Native-Compiler auf dem Mac selbst von
  `download.jetbrains.com` lädt.
- Auf den GitHub-Maschinen für macOS (3 Kerne, 7 GB) erst bauen, dann den Gradle-Daemon beenden und danach den Simulator starten;
  gleichzeitig blieb der Bau hängen (für #3444).
- Vor der ersten Testversion (#3459) müssen die echten Adressen gesetzt sein; mit den Platzhaltern erreicht die App keinen Server.
- Kennungen je Umgebung gehören in `GYMPRINT_MOBILE_ANDROID_PACKAGE` und `GYMPRINT_MOBILE_IOS_APP_IDS` des jeweiligen Servers.
- Texte und Farben des Startbildschirms sind vorläufig von Hand gepflegt, bis #3445 sie aus der PWA erzeugt.
