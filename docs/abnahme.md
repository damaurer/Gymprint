# Abnahme des MVP

Nachweis der Abnahmekriterien 1 bis 11 und 14 bis 30 aus docs/01 §9 (#128, ADR 0101). Die Kriterien 12 und 13 gehören zur Ausbaustufe 2 und werden in #135 und #133 abgenommen; sie stehen unten mit Nachweis über `ak-12.spec.ts` bzw. `ManufacturerSyncIT`. Dieses Dokument ist die Grundlage für den Start in #130: Maurer prüft es und bestätigt die Abnahme im Issue #128. Ohne diese Bestätigung gibt es keinen Start.

## Stand

| | |
|---|---|
| Release-Kandidat (Image-Digest) | offen, wird beim Lauf auf staging eingetragen |
| Umgebung | staging (#53) |
| Formaler Lauf `abnahme` auf staging | offen |
| Lauf `abnahme-ki` gegen den echten Anbieter | offen |
| Manuelle Prüfungen Android und iPhone | offen |
| Bestätigung durch Maurer | offen |

Vorlauf am 03.12.2026 lokal (Profil `dev`, Dienste aus `compose.yaml`, Chromium mit Pixel-7-Profil, ohne Video, drei Worker): Gesamtlauf `--project=abnahme` mit 18 bestandenen und 10 übersprungenen Abläufen (KI und manuell). Bestanden sind die Browser-Abläufe der Kriterien 1, 2, 6, 7, 9, 10, 14, 15, 18, 19, 20, 21, 22, 23, 26 (ohne KI-Teil), 27, 29 und 30. Das ist kein Nachweis im Sinne dieses Dokuments, weil weder das Image des Release-Kandidaten noch staging geprüft wurden.

## Statuswerte

- **bestanden**: Der Nachweis ist vollständig, mit dem Image des Release-Kandidaten auf staging.
- **bestanden mit Anmerkung**: nur zusammen mit einem eigenen Issue, das die Anmerkung beschreibt.
- **nicht bestanden**: Der Fehler wird als Bug-Issue erfasst, behoben und danach erneut geprüft.
- **offen**: Es liegt noch kein Nachweis vor.

Art: A bedeutet automatisiert, M bedeutet manuell auf einem realen Gerät mit Protokoll und Video.

## Kriterien

| AK | Prüfung | Art | Browser-Ablauf | KI-Aufzeichnung (nächtlich) | Status | Nachweis | Datum | Image-Digest | Geprüft von |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Einladung, Registrierung, Einwilligung, Plan mit drei Übungen, Training, Historie | A | `ak-01.spec.ts` | | offen | | | | |
| 2 | Training im Flugmodus, danach auf dem zweiten Gerät | A, M | `ak-02.spec.ts` | | offen | | | | |
| 3 | Push-Tag mit Kurzhanteln: fünf Übungen aus der Bibliothek, Muskelgruppen | A | `ak-03.spec.ts` (`@ki`) | `CoachToolsIT`, `AgentLoopIT`, `coach.e2e.ts` | offen | | | | |
| 4 | App während der KI-Antwort schließen, danach vollständige Antwort | A | `ak-04.spec.ts` (`@ki`) | `AgentRunIT`, `coach.e2e.ts` | offen | | | | |
| 5 | Erinnerung um 18:00 Uhr bei geschlossener App | M | `ak-05.spec.ts` (nur Verweis) | `ReminderIT`, `devices.e2e.ts` | offen | | | | |
| 6 | LOCALlift-Sicherung zweimal importieren, keine Doppelten | A | `ak-06.spec.ts` | | offen | | | | |
| 7 | Nach Kontolöschung keine Daten in Datenbank und Keycloak | A | `ak-07.spec.ts` | `AccountDeletionIT` | offen | | | | |
| 8 | Programm für ein Gym ohne Langhantel, gerundete Zielgewichte, Erklärung | A | `ak-08.spec.ts` (`@ki`) | `ProgramProposalIT` | offen | | | | |
| 9 | Beinpresse zweimal defekt gemeldet, Vorschlag mit Begründung, altes Programm bleibt aktiv | A | `ak-09.spec.ts` | `ProgramAutomationIT` | offen | | | | |
| 10 | Einen Austausch ablehnen, Rest annehmen, nicht erneut vorgeschlagen | A | `ak-10.spec.ts` | `ProgramProposalDecisionIT` | offen | | | | |
| 11 | Ohne Gesundheitseinwilligung kein Bezug auf Körperdaten oder Einschränkungen | A | `ak-11.spec.ts` (`@ki`) | `ProgramProposalIT`, `AnonymizationIT` | offen | | | | |
| 12 | Neues Gym aus der Vorlage „typisches Fitnessstudio“ in unter fünf Minuten auf dem Smartphone, ohne Gewichtsbereiche von Hand (Ausbaustufe 2, #135) | A + M | `ak-12.spec.ts` (Zeit und Eingaben im Nachweis) | `GymStockIT` (Vorlagen, Typmodelle) | offen | | | | |
| 13 | Hersteller ändert den Gewichtsbereich, nach der nächsten regelmäßigen Abfrage zeigen alle Geräte des Modells den neuen Bereich, außer bewusst abweichenden (Ausbaustufe 2, #133) | A | `ak-13.spec.ts` (nur Verweis) | `ManufacturerSyncIT` (Beispieldatei aus #131, feste Uhr) | offen | | | | |
| 14 | Standort des Anbieters ohne Rückfrage, ohne Zustimmung festes Gym vorausgewählt | A, M | `ak-14.spec.ts` | | offen | | | | |
| 15 | Training ohne Gym mit Hinweis | A | `ak-15.spec.ts` | | offen | | | | |
| 16 | Erstgespräch per Sprache mit Schulterangabe und Einwilligung | A, M | `ak-16.spec.ts` (`@ki`) | `OnboardingIT`, `onboarding.e2e.ts`, `voice-dictation.e2e.ts` | offen | | | | |
| 17 | Training mit 5 Übungen und 15 Sätzen nur per Sprache, auch im Flugmodus | M | `ak-17.spec.ts` (nur Verweis) | `VoiceInterpretIT`, `voice-commands.e2e.ts`, `voice-model.e2e.ts` | offen | | | | |
| 18 | Planmäßiger Satz mit genau einem Tippen | A | `ak-18.spec.ts` | | offen | | | | |
| 19 | Intervalle am Rudergerät und „Sitz 5“ beim nächsten Mal vorbelegt | A | `ak-19.spec.ts` | | offen | | | | |
| 20 | Plank als Halten auf Zeit, Laufband als Ausdauer, passende Kennzahlen | A | `ak-20.spec.ts` | | offen | | | | |
| 21 | Montag ausgelassen, Dienstag „Tag A“, Woche erfüllt | A | `ak-21.spec.ts` | | offen | | | | |
| 22 | Zusammenfassung nach dem Training und Wochendiagramm | A | `ak-22.spec.ts` | | offen | | | | |
| 23 | Im Flugmodus Plan, Training, Gerät defekt melden, Profil ändern, danach auf dem zweiten Gerät | A, M | `ak-23.spec.ts` | | offen | | | | |
| 24 | Anfrage an den Anbieter ohne Name, E-Mail, Gym-Name, Adresse und Datum | A | `ak-24.spec.ts` (nur Verweis) | `AnonymizationIT` | offen | | | | |
| 25 | Nach zehn manuellen Aktualisierungen bis Mitternacht gesperrt, mit Grund | A | `ak-25.spec.ts` (`@ki`) | `ProgramAutomationIT` | offen | | | | |
| 26 | Homegym unsichtbar in der Suche, Mitnutzung per Link mit passendem Programm, Widerruf | A | `ak-26.spec.ts` (KI-Teil `@ki`) | `ProgramProposalIT` | offen | | | | |
| 27 | Leere Installation: Beinpresse von Hand, zweites Mitglied übernimmt sie, Übungen ausführbar | A | `ak-27.spec.ts` | | offen | | | | |
| 28 | Übung aus dem Web mit Quellen, erfundene Bezeichnung legt nichts an | A | `ak-28.spec.ts` (`@ki`) | `ExerciseWebSearchIT` | offen | | | | |
| 29 | Verbinden per QR, Mitteilung beim Trainingsstart, Reaktion, Bestleistung | A, M | `ak-29.spec.ts` | | offen | | | | |
| 30 | Ohne Einwilligung kein QR, neutrale Texte, Screenshot wertlos, Dritte sehen nichts, nach Beenden keine Mitteilungen | A | `ak-30.spec.ts` | | offen | | | | |

Die Dateien liegen unter `frontend/e2e/abnahme/`, die Integrationstests unter `src/test/java/app/gymprint/`.

## So läuft die Abnahme

### Nächtlich in der CI

Der Workflow `.github/workflows/abnahme.yml` läuft jede Nacht und lässt sich auch von Hand starten.

- **Abnahme (Browser)**: Projekt `abnahme` gegen die gebaute App mit den Diensten aus `compose.yaml`. Video, Trace und Screenshot jedes Kriteriums liegen im Artefakt `abnahme-nachweise`, die Übersicht steht in der Zusammenfassung des Laufs. Die Abläufe mit `@ki` werden hier übersprungen. Ihre Anmerkungen nennen die Tests, die das Kriterium mit aufgezeichneten Antworten prüfen.
- **Abnahme KI (Aufzeichnungen)**: die Integrationstests aus der Spalte „KI-Aufzeichnung“ mit `ReplayChatModel` und den Aufzeichnungen unter `src/test/resources/ai/replay/`. Sie laufen ohne Netz, ohne Kosten und deterministisch.

### Formaler Lauf auf staging

1. Den Release-Kandidaten auf staging ausrollen und den Digest oben eintragen (`docker inspect` oder Ausgabe von `gymprint-deploy`).
2. Voraussetzungen auf staging herstellen (siehe unten).
3. `cd frontend && E2E_BASE_URL=… E2E_KEYCLOAK_URL=… E2E_KEYCLOAK_ADMIN=… E2E_KEYCLOAK_ADMIN_PASSWORD=… E2E_MAILPIT_URL=… pnpm abnahme --project=abnahme`
4. KI-Kriterien gegen den aktiven Anbieter: derselbe Aufruf mit `--project=abnahme-ki`, oder den Workflow „Abnahme“ von Hand mit `ki` starten (Umgebung `staging`, Variablen `STAGING_*`, Geheimnis `STAGING_KEYCLOAK_ADMIN_PASSWORD`). Geprüft wird mit denselben deterministischen Prüfungen wie sonst, also ob die Übung existiert und ausführbar ist, ob sie die Muskelgruppen abdeckt, ob gerundet wurde und ob die Erklärung keinen Gesundheitsbezug hat. Texte werden nicht verglichen.
5. Den Bericht (`target/abnahme/report`), `target/abnahme/ergebnis.json` und die Videos ablegen. Danach je Kriterium Status, Nachweis, Datum, Digest und prüfende Person eintragen.

`abnahme-ki` bleibt nach dem Start die Probe vor und nach jedem Modell- oder Anbieterwechsel (docs/03 B5).

### Voraussetzungen

- **Entwicklerendpunkte**: Kriterium 9, 10 und 21 legen Programm und Vorschlag über `/api/dev/program` bzw. `/api/dev/program/proposal` an. Diese Endpunkte gibt es nur im Profil `dev`. Auf staging werden diese drei Kriterien deshalb mit dem Profil `dev` als Zusatz geprüft oder über den echten Ablauf (Erstgespräch und Vorschlag) im Lauf `abnahme-ki`.
- **Einladungen**: Für Kriterium 1 müssen Mitglieder einladen dürfen, mit einem Kontingent von mindestens 1. Lokal und in der CI geht das über `GYMPRINT_INVITATION_MEMBER_QUOTA`, auf staging in der Administration.
- **E-Mails**: Einladung (1) und Kontolöschung (7) lesen die E-Mails über die Mailpit-API (`E2E_MAILPIT_URL`). Auf staging ist das ein Test-Postfach mit derselben API.
- **Konten**: Die Abläufe legen Wegwerfkonten über die Admin-API des Realms an. Auf staging braucht es dafür ein Verwaltungskonto (`E2E_KEYCLOAK_ADMIN`).
- **Frische Datenbank** für Kriterium 27 („leere Installation“). Der Ablauf legt eigene Gyms mit eindeutigem Namen an und läuft auch auf einer benutzten Datenbank. Für den formalen Nachweis wird staging vorher zurückgesetzt.
- **Websuche** (`gymprint.ai.web-search.url`) für Kriterium 28 im Lauf `abnahme-ki`.
- **Video** braucht ffmpeg (`pnpm exec playwright install --with-deps chromium`). Ohne ffmpeg geht es lokal mit `E2E_VIDEO=off`, das zählt aber nicht als Nachweis.

## Manuelle Prüfungen

Geprüft wird auf zwei realen Telefonen: einem Android-Gerät mit Chrome und einem iPhone mit der installierten PWA. Jede Prüfung wird als Video aufgenommen, als Bildschirmaufnahme des Telefons oder mit einer zweiten Kamera. Kriterium 17 und 29 können im Studio-Test aus #127 mitlaufen, bekommen aber ein eigenes Protokoll.

| AK | Was manuell geprüft wird |
|---|---|
| 2 | Echter Flugmodus während des Trainings, App schließen und wieder öffnen, danach auf dem zweiten Telefon sichtbar |
| 5 | Erinnerung 18:00 Uhr bei geschlossener App; iPhone nur mit installierter PWA |
| 12 | Eine reale Person ohne Vorkenntnis richtet auf dem eigenen Smartphone ein Gym aus der Vorlage „typisches Fitnessstudio“ ein; Stoppuhr ab „Gym anlegen“ bis zur Gym-Seite, Ziel unter fünf Minuten |
| 14 | Standortfreigabe im Betriebssystem, im Anbieter-Studio ohne Rückfrage, ohne Freigabe festes Gym |
| 16 | Erstgespräch per Sprache mit echtem Mikrofon, Schulterangabe, Einwilligung |
| 17 | 5 Übungen, 15 Sätze nur per Sprache, im Flugmodus mit geladenem Sprachpaket |
| 23 | Echter Flugmodus für Plan, Training, Defektmeldung und Profil, danach zweites Telefon |
| 29 | QR mit der Kamera des anderen Telefons scannen, Push zum Trainingsstart, Reaktion aus der Benachrichtigung |

### Vorlage für ein Protokoll

```
AK:            
Gerät:          (Modell, Betriebssystem, Browser bzw. installierte PWA)
Image-Digest:   
Datum, Uhrzeit: 
Geprüft von:    
Schritte:       1. …
Erwartet:       
Beobachtet:     
Video:          (Ablageort)
Ergebnis:       bestanden / bestanden mit Anmerkung (Issue #…) / nicht bestanden (Issue #…)
```

### Protokolle

Noch keine.

## Freigabe

| | |
|---|---|
| Alle Kriterien bestanden | offen |
| Abnahme bestätigt von Maurer | offen (Kommentar im Issue #128) |
