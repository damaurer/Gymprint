# ADR 0130: CI der nativen Apps

- Status: angenommen
- Datum: 29.12.2026
- Bezug: #3444, Epic #3440, ADR 0004 (CI/CD), ADR 0111 (CI nur zwischen den Hauptzweigen), ADR 0129 (Gerüst)

## Kontext

Die Apps unter `mobile/` haben eigene Werkzeuge und haben mit den Prüfungen von Server und PWA nichts gemeinsam. Sie entstehen
auf dem Sammelbranch `Native`; dort lief bisher keine Prüfung. iOS lässt sich nur auf macOS bauen.

## Entscheidung

1. **Eigener Workflow** `.github/workflows/mobile.yml` für Pull Requests nach `Native`, `develop`, `qs` und `main`, aber nur bei
   Änderungen unter `mobile/`, oder von Hand. Das weicht von ADR 0111 ab: Dort ging es um lange Läufe bei jedem Issue-PR; dieser
   Workflow startet nur für die Apps.
2. **Kern und Android** (Linux): Prüfsumme des Gradle-Wrappers, Tests des Kerns, Übersetzen des Kerns für iOS, Tests, Lint,
   Debug- und verkleinerte Release-Fassungen der Android-App, Schwachstellenprüfung und der Test auf einem Emulator mit Android 16
   (`mobile/tools/android-emulator-test.sh`, ohne zusätzliche Action).
3. **iOS** (macOS mit Xcode 27): App bauen, Tests des Kerns und der App im Simulator. Issue #3444 wollte iOS nur zwischen den
   Hauptzweigen, weil Minuten auf macOS zehnfach zählen. Das gilt nur für private Repositories; seit Gymprint öffentlich ist,
   kosten sie nichts. Deshalb läuft iOS in jedem dieser Pull Requests mit, und eine Bedingung im Workflow beschränkt es von selbst
   auf die Hauptzweige, sobald das Repository wieder privat ist.
4. **Schwachstellen:** `./gradlew writeShippedDependencies` schreibt, was wirklich in den Apps steckt, im Format
   `gradle.lockfile`. Trivy prüft es mit demselben Image, denselben Grenzwerten und Ausnahmen wie der Server (`trivy.yaml`,
   `.trivyignore.yaml`).
5. **Keine Geheimnisse:** Gebaut wird mit den Platzhaltern der Serveradressen und ohne Signatur.

## Verworfen

- **Alle Einträge aus `verification-metadata.xml` prüfen:** Darin stehen auch die Bauwerkzeuge. Am 29.12.2026 meldete Trivy
  dafür 6 Funde ab HIGH (Guava, jose4j, Bouncy Castle, jdom2), alle fest vom Android-Gradle-Plugin vorgegeben und nicht in der App.
  Für Maven gilt dieselbe Grenze: Plug-ins prüfen wir auch dort nicht.
- **Gradle Dependency Locking:** eine zweite Datei neben den Prüfsummen, die jede Änderung mitziehen müsste, ohne mehr Schutz.
- **Tests des Kerns im gestarteten Simulator:** Der Simulator braucht nach dem Start fast den ganzen Speicher der Maschine (7 GB);
  Läufe hingen dabei. Das Testprogramm läuft deshalb vorher mit `simctl spawn --standalone`, ohne gestarteten Simulator und in
  Sekunden. Vor dem Start des Simulators enden Gradle und alle Java-Prozesse. So waren 6 von 6 Probeläufen grün.

## Folgen

- „Von Hand starten“ zeigt GitHub erst an, wenn der Workflow auf dem Standardbranch `develop` liegt.
- Änderungen nur am Workflow lösen ihn nicht aus; dafür von Hand starten oder etwas unter `mobile/` mitändern.
- Bauwerkzeuge mit Schwachstellen fallen nur über Dependabot und neue Fassungen des Android-Gradle-Plugins auf.
