# ADR 0049: Dashboard mit Wochenwerten, Wochen-Streak und Schnellstart

- Status: angenommen
- Datum: 27.11.2026
- Aufgabe: #76 (Schritt 53 von 115), Epic #10 Historie, Dashboard und Statistik
- Anforderungen: FA-DASH-01 bis FA-DASH-08 · FR-03, FR-25 · NFA-02
- Bezug: docs/02 §3.4 (Dashboard) · docs/04 §5.3 · ADR 0040 (Kennzahlen) · ADR 0048 (Historie) · Klärung #23 Punkte 3, 9 und 10 · Artboards `Main`, `MainTablet`, `Desktop`, `DashboardLeer`

## Kontext

Das Dashboard ist der Startpunkt der App. Es soll offline sofort stehen und dieselben Werte zeigen wie der Server. Die Einheiten liegen vollständig in der lokalen Kopie (Erstbefüllung, ADR 0025), ihre Kennzahlen hat der Server nach ADR 0040 gerechnet (bei offenen Korrekturen das Gerät, ADR 0048). Klärung #23 ist noch nicht entschieden; das Issue verlangt die Umsetzung nach den Empfehlungen der Punkte 3, 9 und 10.

## Entscheidung

### Rechenregeln an zwei Stellen, gemeinsame Fälle

- `DashboardRules` (Server) und `core/dashboard/dashboard.ts` (Client) rechnen gleich; beide prüfen `docs/formate/dashboard-fixtures.json` (`DashboardRulesTest`, `dashboard.spec.ts`). Neue Regel zuerst als Fall dort.
- Eine Einheit zählt am Kalendertag ihres **Endes** in der Zeitzone der Person (FR-03: „an ihm beendet“). Die Woche beginnt am Wochenbeginn aus den Einstellungen (E-39).
- Werte: heute und die laufende Woche (Einheiten, Dauer, Sätze, Volumen, Arbeitszeit, Strecke; Volumen und Strecke in ganzen Zehnteln), die sieben Tage der Woche (Einheiten, Dauer, Volumen) und der Streak.
- **Wochen-Streak** (Klärung #23 Punkt 10): Eine Woche zählt, wenn mindestens `weeklyTarget` Einheiten in ihr enden; ohne Programm ist das eine. Gezählt werden zusammenhängend erfüllte Wochen bis zur Vorwoche; die laufende Woche zählt mit, sobald sie erfüllt ist, und unterbricht nichts, solange sie es noch nicht ist. Die geplante Zahl je Woche liefert das Programm (#106); die Statistik (#77) übernimmt die Regel aus `DashboardRules`/`dashboard.ts`.
- **Volumen der Woche** statt des Tages als Hero-Kennzahl (Punkt 9); Ausdauer (Arbeitszeit, Strecke) steht getrennt darunter (FR-25). Das Volumen von heute steht weiter im Ergebnis und in der Historie; die Werte von heute liefert die Regel trotzdem mit.
- Die Balken zeigen die Tage der **laufenden Kalenderwoche** wie im Artboard (nicht die gleitenden letzten 7 Tage), damit sie zu Volumen und Streak derselben Woche passen. Höhe nach Trainingszeit des Tages, heute ohne Training gestrichelt.

### Server: `GET /api/dashboard`

- Modul `workout` (`DashboardService`, `DashboardResource`), weil es nur Einheiten liest; Wochenbeginn über `UserSettingsService.weekStart`, Zeitzone als Parameter `zone` (Gerät), sonst aus dem Profil, sonst UTC. Unbekannte Zone: 400 `invalid-time-zone`.
- Die Einheiten liest eine Projektion ohne Übungen und Sätze (`WorkoutSessionRepository.findSummaries`). Kein Cache: Die Abfrage ist eine Zeile je Einheit, ein Cache bräuchte Invalidierung bei jeder Korrektur.
- Antwort: `today`, `todayTotals`, `week`, `days`, `streak` (mit `weeklyTarget`), `recent` (drei letzte Einheiten nach Start) und `nextDue` (bis #106 `null`). Damit `workout` nicht von `program` abhängt (das Programm liest Einheiten), kommt der fällige Tag später über eine Schnittstelle in `workout`, die `program` umsetzt.

### Client

- `DashboardService` rechnet aus `SessionHistory.records()` mit `sessionTotals` (Serverkennzahlen, bei offener Korrektur im Gerät gerechnet). Solange die lokale Kopie noch nie vollständig befüllt war (kein Eintrag in `syncState`), zeigt es die Antwort von `GET /api/dashboard`, danach immer die lokalen Werte. Bis die Antwort da ist, steht online das Gerüst (sonst sähe ein bestehendes Konto auf einem neuen Gerät kurz den Leerzustand); Schnellstart und „Ersten Plan erstellen“ warten auf die Erstbefüllung, weil die Pläne erst mit ihr kommen. Schlägt die Abfrage fehl, gelten die lokalen Werte. Der E2E-Test vergleicht beide.
- Uhr mit Minutentakt, damit Datum, Begrüßung und Woche nach Mitternacht stimmen; Zeitzone des Geräts.
- **Schnellstart** ohne Programm: von den schon trainierten Plänen der, der am längsten nicht dran war (eine Reihe A, B, C läuft so von selbst weiter); ohne trainierten Plan der erste der Liste; archivierte und leere Pläne nie. Start über `/workout?plan=…`; die letzten Gewichte setzt der Trainingsstart wie bisher aus der lokalen Historie (#65). Mit Programm schlägt #106 den fälligen Tag vor.
- „Meine Pläne“: alle anderen nicht archivierten Pläne, auf dem Smartphone als wischbare Reihe, ab Stufe L als Liste. „Anderen Plan starten“ und „Alle anzeigen“ führen zur Planübersicht.
- Laufendes Training (`WorkoutService.active`) als Karte mit verstrichenen Minuten und „Fortsetzen“; der Schnellstart tritt dann zurück (zweitrangige Schaltfläche).
- Status in der Begrüßung: „Bereit“ online, „Offline“ ohne Verbindung. Keine Glocke (Punkt 3).
- Aufbau: eine Spalte; ab L zwei Spalten (Kennzahlen und letzte Einheiten links, Training, Schnellstart und Pläne rechts), ab XL drei Spalten wie `Desktop`.
- Leerzustand `DashboardLeer`, wenn es weder Einheiten noch einen startbaren Plan noch ein laufendes Training gibt: Willkommen mit Namen, „Ersten Plan erstellen“, Link zum KI-Trainer. Mit Plan, aber ohne Training: Schnellstart und der Hinweis, dass Kennzahlen nach dem ersten Training erscheinen.
- Plätze für Gym-Chip (#86), „Heute fällig“ (#106), Planvorschlag/Programm (#108), Kontrahenten (#120) und Ernährung (#93) sind im Aufbau markiert und bleiben bis dahin leer.

## Folgen

- FR-03, FA-DASH-01, FA-DASH-02 und FA-DASH-03 sind in docs/01 noch nicht angeglichen; das folgt der Entscheidung zu Klärung #23 (Sammelaufgabe #129).
- `planMinutes` liegt jetzt in `core/plans/plan-duration.ts` (Planübersicht und Dashboard).
- Bildschirmaufbau (NFA-02, unter 300 ms): Die Rechnung läuft über alle Einheiten in einem Durchgang; 500 Einheiten brauchten bei der Umsetzung rund 20 ms (Komponententest, jsdom).
- Das Dashboard legt die Gerätekennung (`DEVICE_ID_KEY`) schon beim ersten Besuch an. E2E-Tests, die eine Anmeldung als Zustand für weitere Kontexte übernehmen, entfernen sie vorher (`forgetDevice`, `auth.setup.ts`), sonst wären alle Kontexte dasselbe Gerät.
