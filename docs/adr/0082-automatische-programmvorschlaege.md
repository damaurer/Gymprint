# ADR 0082: Automatische Programmvorschläge, „Jetzt aktualisieren“ und Ablauf

- Status: angenommen
- Datum: 28.11.2026
- Aufgabe: #109, Epic KI-Plattform und KI-Trainer
- Anforderungen: FA-PROG-07, -07a, -08, -14, -15, -20 · FA-DAY-07 · FA-GYM-16, FA-GYM-29 · FA-RES-03 · FR-18, FR-31, FR-32 · TNFA-11 · Abnahmekriterien 9 und 25
- Bezug: ADR 0021 (geplante Aufgaben) · ADR 0058 (Ausführbarkeit) · ADR 0060 (Meldungen) · ADR 0062 (Homegyms) · ADR 0064 (Web Push) · ADR 0078 (Fitnessprofil) · ADR 0079 (Programm) · ADR 0080 (Programmvorschläge) · ADR 0081 (Entscheidung)

## Kontext

Bis #108 entstehen Vorschläge nur auf Anforderung. Das Programm soll sich mit der Leistung weiterentwickeln, ohne festen Rhythmus und ohne unnötige Modellaufrufe: nachts werden Signale berechnet, und nur mit Signal entscheidet das Modell im Einzelfall. Ereignisse (Profil, Gym, Geräte) sollen genau einen Vorschlag auslösen, auch wenn mehrere Änderungen kurz nacheinander kommen. „Jetzt aktualisieren“ ist auf zehn Anforderungen je Tag begrenzt, offene Vorschläge laufen ab.

## Entscheidung

### Schalter und Zustand (`ProgramSettings`, Modul `program`)

- „Automatisch nach Leistung“ (`autoUpdate`) ist jetzt **standardmäßig aus** (Changeset `program-0004-program-automation` setzt den Spaltenstandard). Aus heißt: keine automatischen Vorschläge jeder Art, Ereignisse werden nicht vorgemerkt; „Jetzt aktualisieren“ bleibt. Schreiben darf das Gerät nur `autoUpdate`.
- Neue Spalten: `last_decision_outcome` (`proposal`, `none`, `no_signal`), `last_decision_signals` (Schlüssel, kommagetrennt), `night_run_on` (Sperre je Nacht), `last_event_proposal_at` (Entprellung), `pending_profile_at`, `pending_gym_at`, `pending_equipment_at` (vorgemerkte Auslöser, jeweils der früheste Zeitpunkt). An `plan_proposal` kommen `requested_kind` (Art aus der Nachtentscheidung) und `reminded_at` (Erinnerung verschickt).
- `ProgramAutomationService` hält die Daten: `NightState` (Programm, Gym und ob es noch lesbar ist, nicht mehr ausführbare Übungen, Verschiebungen der letzten 28 Tage, Akzeptanz der letzten drei entschiedenen Vorschläge, Ablehnungsgründe ohne Freitext, vorgemerkte Auslöser), `decide` (Entscheidung mit Begründung), `claimNight` (eine Aktualisierung mit Bedingung, damit auch mehrere Instanzen je Person und Nacht nur einmal laufen) und die Ereignisempfänger.

### Ereignisse

- `ProfileChanged` (Modul `profile`) aus den Profil-Handlern, nur bei wesentlichen Feldern: Ziel, Erfahrung, Tage, Dauer, ausgeschlossene Übungen und Einschränkungen (die nur mit Einwilligung bestehen). Das Ereignis trägt nur die Person.
- `GymPreferenceChanged` (Modul `gym`) bei Wechsel des festen Gyms oder Anbieters.
- `EquipmentReported` (Modul `gym`) bei einer noch nicht wirksamen Meldung: vorgemerkt nur für die meldende Person und nur, wenn es das Gym ihres Programms ist.
- `GymExecutabilityChanged` (aus #85) mit entfernten Übungen: vorgemerkt für alle mit diesem Gym im Programm.
- Das Ende eines mitgenutzten Homegyms braucht kein eigenes Ereignis: Nachts ist das Gym des Programms für die Person nicht mehr lesbar.

### Lauf (`ProgramAutomation`, Modul `ai`)

- `ProgramAutomationJob` mit ShedLock: Takt `gymprint.program.automation.cron` (Standard alle 10 Minuten) und Ablauf `…expiry-cron` (stündlich). Je Takt erst die vorgemerkten Profil- und Gymänderungen, dann die Nächte.
- Je Takt gehen alle Kandidaten seitenweise (`batch-size` je Seite, nach ID) durch: Personen, deren Platz im Fenster noch nicht erreicht ist, dürfen andere nicht aus ihrer Nacht verdrängen.
- **Nacht**: je Person einmal in ihrem Zeitfenster (`night-start` 01:00 bis `night-end` 05:00 Ortszeit, also vor 7 Uhr, TNFA-11), der Platz im Fenster aus der ID, damit die Läufe verteilt sind. Reihenfolge:
  1. Schalter aus oder kein Programm: nichts. Vorschlag in Erstellung: nichts.
  2. **Pflicht ohne Modell**: Gym nicht mehr lesbar oder Übungen dort nicht mehr ausführbar ergibt einen Vorschlag „Gymänderung“ (Art `rebuild`, Regel `homegym_ended` bzw. `equipment_unavailable`). Geräte nur mit einer neuen Meldung (`pending_equipment_at`): Wurde der Ersatz abgelehnt oder ist er abgelaufen, kommt er nicht jede Nacht wieder (FA-PROG-14). Ein offener Vorschlag deckt die Pflicht ab, außer es ist seitdem etwas Neues gemeldet oder das Gym ist weg. Der Ersatz für Geräte gilt für das Gym des Programms, nicht für das feste Gym; nur ein nicht mehr lesbares Gym wird durch das feste Gym ersetzt (FR-23).
  3. Offener Vorschlag: keine Entscheidung (Schutzregel).
  4. **Signale** (`ProgramSignals`, deterministisch): Stagnation (FR-14) bei mehreren Übungen, deutlich übertroffene Zielwiederholungen, Planerfüllung, häufig übersprungen oder ersetzt, Trainingstreue, Verschiebungen (FA-DAY-07), Zeit seit der letzten Version, Bewertung (FA-RES-03), Akzeptanz (FR-18). Ohne auslösendes Signal **kein Modellaufruf**, Ausgang `no_signal`.
  5. Sonst `ProgramDecider`: ein kurzer Aufruf über `AiGateway` (Aufgabe `PLAN_GENERATION`, strukturiert: `propose`, `kind`, `reason`; höchstens 300 Tokens, zählt zum Kontingent der Person). Nein: Ausgang `none` mit Begründung. Ja: Vorschlag „Leistungsdaten“ mit den Signalen als Regel und der gewählten Art.
- **Vorgemerkte Ereignisse**: nach einer Ruhezeit (`settle`, 1 Stunde) und höchstens einmal je `event-spacing` (24 Stunden); Gym hat Vorrang vor Profil. Jeder neue Vorschlag beruht auf dem aktuellen Stand und verwirft damit alle vorgemerkten Auslöser. Ereignisse warten, solange einer entsteht, und ersetzen einen offenen (FR-12). Geräte werden nur nachts verarbeitet, damit mehrere Pflegeschritte an einem Tag einen Vorschlag ergeben.
- Angestoßen wird über `ProgramAutomation.Starter` (Standard `ProgramProposals.request`, Warteschlange wie bei #107).
- Kennzahlen ohne Person: `gymprint.program.proposal.requests` (Auslöser), `gymprint.program.nightly.decisions` (Ausgang), `gymprint.program.nightly.model.calls`, `gymprint.program.nightly.margin` (Minuten bis 7 Uhr Ortszeit).

### Vorschlag

- `ProgramProposalJob` übernimmt Regel und Art aus der Anforderung; müssen Übungen ersetzt werden, bleibt es beim Umbau, und der Ersatz einer nicht mehr ausführbaren Übung trägt immer den Grund `equipment_unavailable`. Regel `exercise_unavailable`, wenn etwas ersetzt werden muss. Das Programm bleibt bis zur Annahme aktiv.
- **Akzeptanz unter 50 %** (angenommene durch vorgeschlagene Änderungen der letzten drei Vorschläge): `ProgramDesign.updateFrame(…, cautious)` halbiert die freiwilligen Austausche; Pflichtersatz zählt extra. Die Quote steht als Fakt in Vorschlag und Entscheidung.
- Bei `GYM_CHANGE` gilt das neue feste Gym bzw. der Anbieter, nicht die bisherige Wahl (FR-23).

### „Jetzt aktualisieren“ (FR-32)

- Zähler je Kalendertag in der Zeitzone der Person auf dem Server (`manual_triggers`, `manual_triggers_on`), höchstens zehn. Automatische Vorschläge zählen nicht; ein fehlgeschlagener zählt nicht (`fail` gibt am selben Tag zurück).
- Während ein Vorschlag entsteht, antwortet eine manuelle Anforderung 409 `error.program.proposalRunning` (vorher kam derselbe Vorschlag zurück).
- Client: Karte „Aktualisierung“ auf `Programm` mit Schalter, letztem Anlass bzw. „Keine Veränderung nötig“ mit Begründung und Datum, „noch X von 10 heute“; nach zehn oder während der Erstellung gesperrt mit Grund (`aria-disabled`, offline über `gpOnlineOnly`). Der Schalter steht auch unter Einstellungen → KI-Trainer.

### Ablauf (FA-PROG-15)

- `ProgramProposalService.expireDue` setzt offene Vorschläge nach `valid_until` (14 Tage) auf `expired`; die bisherige Version bleibt. `claimReminders` markiert Vorschläge, die in zwei Tagen ablaufen, **vor** dem Versand (`reminded_at`), damit die Push-Nachricht `PLAN_PROPOSAL_EXPIRING` („Dein Planvorschlag läuft bald ab“) genau einmal kommt.

### Anderes Gym (FA-GYM-29)

- Trainingsstart nennt das Gym des Programms, wenn das aktuelle Gym abweicht (`gym.check.otherProgramGym`).
- Karte `gp-other-gym-card` auf Start: drei der letzten vier Einheiten im selben anderen Gym (`regularOtherGym`) bieten an, das feste Gym zu wechseln und einen Vorschlag für das neue Gym zu erstellen (zuerst synchronisieren, dann anfordern, damit nur ein Vorschlag entsteht); „Nicht jetzt“ blendet sie für 30 Tage aus.

## Abweichungen

- **Niedrige Akzeptanz allein löst keinen Modellaufruf aus**: Sie ist nur Begleitumstand der Entscheidung, sonst brächte häufiges Ablehnen mehr Vorschläge.
- **Ruhezeit für Profil und Gym** statt Verarbeitung erst nachts: Eine Profiländerung soll zeitnah wirken, mehrere Änderungen in kurzer Folge ergeben trotzdem einen Vorschlag. Geräte bleiben bei der Nacht, wie in #109 beschrieben.
- **Ablauf stündlich** statt täglich: Der Job ist billig, und die Erinnerung trifft so den Zeitpunkt zwei Tage vor Ablauf genauer.
- **Tests ohne WireMock**: Die Einzelfallentscheidung zählt ein Testbaustein (`ProgramDecider`), weil der Modellaufruf über `AiGateway` läuft und dort schon mit `ReplayChatModel` geprüft ist.
- Die Schwellen der Signale stehen unter `gymprint.program.automation.signals`; ihre Pflege in der Administration folgt mit #110.

## Prüfung (28.11.2026)

Gefundene Fehler und Korrekturen auf dem PR-Branch:

- **Ersatz im falschen Gym**: Der nächtliche Vorschlag bei ausgefallenen Geräten lief als `GYM_CHANGE` und nahm deshalb das feste Gym statt des Gyms des Programms. Wer das Programm für ein anderes Gym gewählt hatte, bekam einen Umbau für ein Gym, in dem der Ausfall gar nicht war, und das Gym des Programms wechselte. `ProgramAutomation.Starter` nimmt jetzt eine `GymRequest`; bei Geräten ist es das Gym des Programms.
- **Geräte-Vorschlag jede Nacht**: Nach Ablehnung oder Ablauf des Ersatzvorschlags blieb die Übung nicht ausführbar, und jede Nacht entstand derselbe Vorschlag neu. Jetzt nur mit neuer Meldung.
- **Verdrängung im Nachtlauf**: Die Kandidaten kamen in einer Seite mit `batch-size` (200), sortiert nach letzter Nacht und ID. Personen, deren Platz noch nicht erreicht war, füllten die Seite, und ab etwa 200 Personen mit eingeschaltetem Schalter fielen andere aus ihrem Fenster. Jetzt seitenweise über alle Kandidaten.
- **Volle Testsuite rot**: `ProgramAutomationIT` bringt einen eigenen Anwendungskontext mit; zusammen mit den übrigen zwischengespeicherten Kontexten reichten die Verbindungen der geteilten Test-Datenbank nicht mehr, und die Keycloak-ITs scheiterten mit „too many clients“. Der Kontext wird jetzt nach der Klasse geschlossen (`@DirtiesContext`).
- Tests: `ProgramAutomationIT` (Abnahmekriterium 9 mit anderem festen Gym und mit Ablehnung).

## Folgen

- Neue Eigenschaften `gymprint.program.automation.*` (Umgebungsvariablen `GYMPRINT_PROGRAM_AUTOMATION_CRON`, `GYMPRINT_PROGRAM_PROPOSAL_EXPIRY_CRON`, `-` schaltet ab); in Tests sind beide aus.
- Datenauskunft und Spiegel enthalten `lastDecisionOutcome`; Signale und Begründung zeigt nur die eigene Programmseite.
- Tests: `ProgramAutomationIT` (Abnahmekriterien 9 und 25, Nacht ohne Signal ohne Modellaufruf, Entscheidung gespeichert, Schutzregeln, zwei Instanzen, Schalter aus, Entprellung, Ablauf und einmalige Erinnerung), `ProgramSignalsTest`, `ProgramDesignTest` (Halbierung), `program.spec.ts` (Zähler, anderes Gym).
