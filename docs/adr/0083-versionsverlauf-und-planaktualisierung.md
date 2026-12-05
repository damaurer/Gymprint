# ADR 0083: Versionsverlauf, Rückkehr und Administration der Planaktualisierung

- Status: angenommen
- Datum: 28.11.2026
- Aufgabe: #110, Epic KI-Plattform und KI-Trainer
- Anforderungen: FA-PROG-18, FA-PROG-19 · FA-ADM-05, FA-ADM-09 · FR-12, FR-15 · TNFA-05
- Bezug: ADR 0019 (Administration) · ADR 0076 (Kennzahlen) · ADR 0079 (Programm) · ADR 0080 (Programmvorschläge) · ADR 0081 (Entscheidung) · ADR 0082 (Automatische Vorschläge)

## Kontext

Bis #109 gibt es Programmversionen, aber keinen Weg zurück: Eine angenommene Fassung ändert die Pläne der Tage an Ort und Stelle (`CoachPlanService.updateProgramPlan`), der frühere Inhalt ist danach weg. #110 verlangt einen Versionsverlauf (auch offline), die Rückkehr zu einer früheren Version mit den eigenen Änderungen, soweit sie noch passen, und eine Admin-Seite für die Regeln der Planaktualisierung, die ohne neue Auslieferung wirken. Bisher standen Zeitfenster und Schwellen in `gymprint.program.automation` (Eigenschaften), Tageslimit, Gültigkeit und Austauschanteil als Konstanten im Code.

## Entscheidung

### Inhalt je Version sichern

- `program_version` bekommt `content` (JSON: je Tag Name, Wochentag, Position, Plan-ID und die Planübungen im Format der Synchronisation), `proposal_id` (angenommener Vorschlag), `reverted_from_id` und `revert_report` (Changeset `program-0005-program-history-rules`).
- `ProgramService.activate` schreibt den Inhalt nach dem Anlegen der Tage (`CoachPlanService.programPlanWire`). Versionen vor #110 haben keinen Inhalt: Der Verlauf zeigt sie, die Rückkehr meldet „lässt sich nicht zurückholen“ (409 `error.program.versionNotRestorable`).
- Der Spiegel `program-version` trägt Herkunft, Vorschlag, Bericht, `restorable` und je Tag nur Name, Wochentag und Übungen mit Satzzahl. Der Verlauf liest nur den Spiegel und funktioniert offline; Erklärung und Änderungskarten kommen aus `plan-proposal`/`proposal-change`.
- Datenauskunft: `programVersion` im Export führt die neuen Felder (Schema angepasst).

### Rückkehr (`ProgramReverts`, FA-PROG-18, FA-PROG-19)

- `GET /api/program/versions/{id}/revert` ist die Vorschau (Tage, geänderte Übungen, übernommene und nicht übernommene eigene Änderungen), `POST` führt sie aus. Nur online (`gpOnlineOnly`), fremde oder unbekannte Versionen 404, die aktive Version 409 `error.program.versionActive`.
- Grundlage ist der gesicherte Inhalt der Zielversion. Eigene Änderungen (`program_manual_change`) seit Beginn der Zielversion werden in ihrer Reihenfolge wieder angewendet: Tag zuerst über die Plan-ID, sonst über die Position; Wochentag, Satzzahl, entfernte und hinzugefügte Übungen (Kopie des aktuellen Eintrags mit neuer ID, ohne Gruppe). Eine eigene hinzugefügte Übung, die im Plan nicht mehr steht, ohne dass die Person sie selbst entfernt hat (z. B. durch einen angenommenen Vorschlag ersetzt), steht ebenfalls im Bericht. Was nicht passt, steht mit Grund im Bericht (`day_missing`, `exercise_missing`, `exercise_unavailable` für gelöschte Übungen; zusammengeführte folgen dem Ziel).
- Geschrieben wird über `CoachPlanService.restoreProgramPlan` (Plan der Zielversion an Ort und Stelle, fehlt er, neu mit Herkunft `ai_program`) und `ProgramService.activate` mit Herkunft `reverted`, Erklärung, Aufteilung, Dauer und Grundlage der Zielversion. Ein laufendes Training behält seine Kopie des Plans und bleibt unberührt.
- Die Rückkehr ist ein Fakt für künftige Vorschläge: `ProposalContext.revertedToNumber`/`revertedOn`; `ProgramProposalJob` schlägt danach vorsichtig vor (wie bei niedriger Akzeptanz) und nennt die Rückkehr als Fakt „decision“ mit relativem Datum.
- Zähler `gymprint.program.reverts` ohne Personenbezug.

### Regeln der Planaktualisierung (`ProgramRules`, FA-ADM-09)

- Eine Zeile `program_rules` (feste ID, `@Version`, JSON `rules`), gelesen bei jedem Gebrauch über `ProgramRulesService.current()`: fehlende Werte kommen aus `ProgramRules.DEFAULTS`, unlesbares JSON fällt auf die Standardwerte zurück (Warnung nur mit Klassenname). Damit wirken Änderungen ab dem nächsten Nachtlauf bzw. der nächsten Anforderung ohne Neustart.
- Inhalt: Zeitfenster der Nacht (`nightStart`, `nightEnd`, Ende spätestens 07:00, mindestens 30 Minuten), Tageslimit „Jetzt aktualisieren“ (1–50, Standard 10), Gültigkeit offener Vorschläge (1–60 Tage, Standard 14), höchster Austauschanteil (10–100 %, Standard 34 % = ein Drittel), Akzeptanzschwelle (0–100 %, Standard 50 %), Schalter je Signal (`ProgramRules.SIGNALS`) und Schwellen. Verstöße ergeben 400 `error.program.rulesInvalid` mit `field`.
- `GET`/`PUT /api/admin/program-rules` (nur `ROLE_ADMIN`, Versionsprüfung, 409 bei veraltetem Stand); jede Änderung schreibt `AdminAuditService.record` (`program.rules.change`, Detail nur die geänderten Feldnamen). Admin-Bereich `program` (`ProgramAdminArea`), Seite `/admin/plan-update`.
- Nutzer der Regeln: `ProgramAutomation` (Zeitfenster, einmal je Takt gelesen; die Plätze der Personen enden 15 Minuten vor dem Ende des Fensters, höchstens bei der Hälfte, damit ein Takt von 10 Minuten jeden Platz trifft; Schwellen über `ProgramSignals.Thresholds.of`, abgeschaltete Signale fallen aus dem Ergebnis), `ProgramProposalService` (Tageslimit, Gültigkeit; das Limit geht als `manualLimit` an `program-settings`, damit das Gerät `manualTriggersLeft` richtig zählt), `ProgramProposalJob` (Akzeptanzschwelle, Austauschanteil über `ProgramDesign.updateFrame`). `ProgramAutomationProperties` behält nur Takt und technische Werte; `night-start`, `night-end` und `signals` entfallen.

### Kennzahlen „Programme“ (`ProgramKpiSource`, FA-ADM-05)

- Abschnitt `program` (Reihenfolge 25) aus `ProgramKpiStore` (nur Summen per SQL): Vorschläge der letzten 30 Tage je Auslöser, Annahme-, Teilannahme- und Ablehnungsquote (Anteil an den entschiedenen), fehlgeschlagene, abgelaufene, Rückkehren, die drei häufigsten Austauschgründe und Vorschläge je Tag. Keine IDs, keine Personen.

### Client

- Bildschirm `/program/history` (`ProgramHistory`): Liste mit Nummer, Zeitraum, Herkunft (Trainer, eigene, Rückkehr) und Anlass; Detail mit Erklärung, Änderungskarten, Bericht einer Rückkehr und Tagen. Rückkehr über `ConfirmService` mit den Folgen aus der Vorschau, dann `ProgramService.revertTo` (synchronisiert danach).
- Abweichung: Auf dem Desktop ist der Verlauf eine eigene zweispaltige Seite (Liste und Detail) statt einer dritten Spalte auf `/program`; die Programmseite bleibt damit lesbar, und der Verlauf lässt sich direkt verlinken.
- Admin-Seite `gp-admin-plan-update` (`AdminPlanUpdate`): Felder mit Grenzen und Standardwert, Schalter je Signal mit seinen Schwellen, Protokoll der letzten 50 Änderungen; Fehler des Servers am Feld.

## Folgen

- Neue Fassungen eines Programms gehen weiter nur über `ProgramService.activate`; wer dort Inhalte ändert, muss den gesicherten Inhalt mitpflegen.
- Neue Regeln der Planaktualisierung kommen in `ProgramRules` (Standard, Grenze in `ProgramRulesService.validate`, Feld auf der Admin-Seite, Texte `admin.planUpdate.*`), nicht in Eigenschaften.
- Tests: `ProgramHistoryIT` (Rückkehr mit eigenen Änderungen, laufendes Training, Spiegel, Fakt, 404/409; Regeln mit Grenzen, Protokoll und Wirkung; Kennzahlen ohne Person), Komponententests `history.spec.ts` und `plan-update.spec.ts`.
