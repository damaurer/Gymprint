# ADR 0126: Native Apps für iOS und Android

- Status: angenommen
- Datum: 25.12.2026
- Bezug: E-85, Epic #3440, ADR 0008 (Marke und App-Icons), ADR 0017 (Anmeldung und Sitzung), ADR 0024 und 0025 (Offline und Abgleich), ADR 0120 (Passkeys)

## Kontext

Gymprint ist bisher eine PWA. Apple Health, Health Connect, Anzeigen auf dem Sperrbildschirm und Widgets sind aus dem
Browser nicht erreichbar. Maurer hat sich am 24.12.2026 für echte native Apps entschieden und den Plan am 25.12.2026
mit allen Empfehlungen freigegeben.

## Entscheidung

1. **Technik (N-1):** Oberflächen getrennt in SwiftUI und Jetpack Compose, damit sich jede App wie auf ihrem System
   gewohnt bedient. Alles darunter (API, Anmeldung, lokale Daten, Abgleich, Regeln) liegt einmal in einem Kern in
   Kotlin Multiplatform unter `mobile/shared`.
2. **Umfang (N-2):** alle Funktionen für Sportler. Die Administration bleibt in der PWA; die Apps öffnen `/admin` nie.
3. **Gesundheitsdaten (N-3):** Abgeschlossene Trainings (Dauer, Art, Kalorien falls erfasst) nach Apple Health und
   Health Connect schreiben, lesen nur Körpergewicht, jeweils freiwillig und mit Einwilligung.
4. **Sprache (N-4):** Erkennung des Betriebssystems, nur auf dem Gerät. Android bietet das erst ab Version 12; auf
   älteren Geräten bleibt die Sprachfunktion aus, statt auf eine Erkennung im Netz auszuweichen.
5. **Mindestversionen (N-5):** iOS 17.4 und Android 9 (API 28). iOS 17.4 statt 17.0 wegen der Rückkehr der
   Anmeldung über https (ADR 0127).
6. **Verteilung (N-6):** zuerst TestFlight und geschlossener Test bei Google Play, öffentlich nach Stufe 5.
7. **PWA (N-7):** bleibt gleichwertig; Server, Daten und Regeln sind dieselben. Der Kern wird gegen dieselben Dateien
   `docs/formate/*-fixtures.json` getestet wie Server und PWA.
8. **Domain und Apps:** Der Server liefert `/.well-known/assetlinks.json` und
   `/.well-known/apple-app-site-association` aus `gymprint.mobile.*` (Modul `app.gymprint.mobile`), ohne Anmeldung und
   eine Stunde zwischenspeicherbar. Ohne Fingerabdrücke bzw. App-IDs antworten die Adressen mit 404, damit eine Umgebung
   ohne veröffentlichte App keine fremde App bestätigt. Anmeldung, Schnittstellen, Betrieb und Administration öffnen auf
   iOS nie die App.
9. **App-Icons:** `frontend/tools/app-icons.mjs` erzeugt aus der Marke zusätzlich das iOS-Icon (1024 px, ohne
   Alphakanal), das Startbild und die Android-Vektoren unter `mobile/`; der Test bricht, wenn sie abweichen.

## Verworfen

- **Hülle um die PWA oder Capacitor:** weniger Aufwand, aber native Funktionen nur über Umwege und keine native
  Bedienung.
- **Compose Multiplatform auch für iOS:** weniger Oberflächenarbeit, wirkt auf dem iPhone weniger nativ.
- **Zwei Apps ohne gemeinsamen Kern:** Abgleich und Regeln entstünden zwei weitere Male.

## Folgen

- Regeln mit gemeinsamen Fixtures haben künftig drei Umsetzungen (Java, TypeScript, Kotlin); neue Fälle kommen zuerst in
  die Fixtures.
- Neue Funktionen der PWA brauchen eine Entscheidung, wann sie in die Apps kommen; sie werden in den Aufgaben unter
  #3440 ergänzt.
- Vor der ersten Testversion braucht der Betrieb ein Apple-Entwicklerkonto, ein Google-Play-Konto und Signaturschlüssel.
