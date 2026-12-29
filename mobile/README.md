# Gymprint: native Apps

Apps für Android (Jetpack Compose) und iOS (SwiftUI) mit gemeinsamem Kern in Kotlin Multiplatform. Entscheidungen:
[ADR 0126](../docs/adr/0126-native-apps.md) und [ADR 0129](../docs/adr/0129-geruest-der-nativen-apps.md), Aufgaben: Epic #3440.

| Ordner | Inhalt |
|---|---|
| `shared/` | Kern: Serveradresse, HTTP (Ktor), lokale Datenbank (SQLDelight), später Anmeldung, Abgleich und Regeln |
| `android/app/` | Android-App, Gradle-Modul `:android` |
| `ios/` | iOS-App, Projektvorlage `project.yml` (XcodeGen) |
| `config/` | Serveradressen je Umgebung für beide Apps |

## Android

Voraussetzungen: Java 21 und das Android-SDK (über Android Studio; `ANDROID_HOME` oder `local.properties`).

```bash
cd mobile
./gradlew :shared:allTests                  # Tests des Kerns
./gradlew :android:assembleLocalDebug       # App bauen
./gradlew :android:test :android:lint       # Tests und Lint der App
./gradlew :android:installLocalDebug        # auf Emulator oder Gerät installieren
adb reverse tcp:8080 tcp:8080               # lokaler Server (Keycloak zusätzlich: tcp:9080)
./gradlew :android:connectLocalDebugAndroidTest   # Test auf dem Emulator oder Gerät
```

## iOS

Voraussetzungen: Mac mit Apple Silicon, Xcode 27, Java 21, XcodeGen (`brew install xcodegen`).

```bash
cd mobile
./gradlew :shared:iosSimulatorArm64Test     # Tests des Kerns im Simulator
cd ios
xcodegen generate                           # nach jeder Änderung an project.yml oder neuen Dateien
open Gymprint.xcodeproj                     # Schema „Gymprint Local“, „Gymprint Staging“ oder „Gymprint“
```

Für ein echtes iPhone die Team-ID in `ios/Config/Local.xcconfig` eintragen (`DEVELOPMENT_TEAM = …`, nicht im Repository).

## Automatische Prüfungen

[`mobile.yml`](../.github/workflows/mobile.yml) baut und testet beide Apps in jedem Pull Request nach `Native`, `develop`, `qs`
und `main`, der etwas unter `mobile/` ändert ([ADR 0130](../docs/adr/0130-ci-der-nativen-apps.md)). Dazu gehört die
Schwachstellenprüfung dessen, was in den Apps steckt; die Liste schreibt `./gradlew writeShippedDependencies`.

## Umgebungen

`local`, `staging` und `production` lassen sich nebeneinander installieren. Für staging und Produktion stehen im Repository nur
Platzhalter; echte Adressen in `config/servers.local.xcconfig` eintragen (nicht im Repository):

```
GYMPRINT_STAGING_HOST = staging.example.org
GYMPRINT_PRODUCTION_HOST = example.org
```

## Abhängigkeiten ändern

1. Version in `gradle/libs.versions.toml` ändern. Kotlin, Gradle und das Android-Gradle-Plugin nur gemeinsam nach der
   [Kompatibilitätstabelle](https://kotlinlang.org/docs/multiplatform/multiplatform-compatibility-guide.html).
2. `tools/update-verification.sh` ausführen und die neuen Prüfsummen ansehen. Antwortet Maven Central mit 429, etwas
   warten und wiederholen; bei einem Fehler bleibt die alte Datei stehen.
3. Lizenz und Begründung in den Pull Request schreiben.
