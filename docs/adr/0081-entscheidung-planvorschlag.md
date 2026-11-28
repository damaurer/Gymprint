# ADR 0081: Planvorschläge ansehen, annehmen, teilweise annehmen, ablehnen und nachfragen

- Status: angenommen
- Datum: 28.11.2026
- Aufgabe: #108, Epic KI-Plattform und KI-Trainer
- Anforderungen: FR-12 · FR-13 · FR-15 · FA-PROG-06 bis -08 · FA-PROG-10 bis -13 · docs/04 §5.16 · Benutzerhandbuch 5.6 · Klärung #23 Punkte 5 und 8 · Abnahmekriterium 10
- Bezug: ADR 0010 (Overlays) · ADR 0033 (Pläne, Synchronisation) · ADR 0064 (Web Push) · ADR 0074 (Chat im Client) · ADR 0079 (Programm) · ADR 0080 (Programmvorschläge)

## Kontext

Mit #107 entstehen Vorschläge als `plan_proposal` mit `proposal_change` je Änderung, angenommen wurde bisher nichts. Die Person soll einen Vorschlag mit dem bisherigen Stand vergleichen und je Änderung entscheiden, ihn ganz oder teilweise annehmen, mit Gründen ablehnen oder per Rückfrage überarbeiten lassen. Die Entscheidung darf das laufende Training nicht berühren, muss gegen den aktuellen Stand geprüft werden und soll den nächsten Vorschlag lenken (abgelehnte Austausche kommen nicht wieder).

## Entscheidung

### Server (`ProposalDecisions`, Modul `program`)

- Endpunkte unter `/api/program/proposals/{id}`: `POST …/accept` mit `keptChangeIds` (Änderungen mit „Behalten“) und `acknowledgeManualChanges`, `POST …/reject` mit `reasons` (feste Liste `REJECTION_REASONS`) und `text` (bis 500 Zeichen). Fremde IDs 404, entschiedene oder ersetzte 409 `program-proposal-closed`, abgelaufene 409 `program-proposal-expired` (Prüfung beim Zugriff über `validUntil`).
- **Annehmen** baut die neue Fassung aus dem **aktuellen** Inhalt der Pläne: je übernommener Änderung wird die Planübung ersetzt, angepasst oder entfernt, alles andere (auch spätere eigene Änderungen) bleibt. Pläne ändert `CoachPlanService.updateProgramPlan` (Herkunft `ai_program`, über den Plan-Handler, damit Revision, Synchronisation und Ereignisse wie beim Bearbeiten laufen); neue Tage bekommen neue Pläne. Danach `ProgramService.activate` mit neuer Version. Das aktive Training hat einen eigenen Stand und bleibt unverändert; die neue Fassung gilt ab dem nächsten Start (FA-PROG-10).
- **Teilannahme** (FA-PROG-08): Status `partially_accepted`, sobald mindestens eine Änderung behalten wird; alle behalten ist kein Annehmen (400). Tage eines neuen Programms lassen sich nicht einzeln behalten (409 `program-proposal-mix`, `problem: day`). Ergibt die Auswahl eine Doppelung im Tag oder einen leeren Tag, antwortet der Server 409 `program-proposal-mix` mit `changeId` und `problem` (`duplicate`, `empty_day`); der Client springt zum Tag und nennt die Übung.
- **Veraltet**: Hat sich das Programm seit dem Vorschlag geändert (andere aktive Version oder andere Tage), 409 `program-proposal-outdated`. Eigene Änderungen an den Plänen seit `startedAt` (`ProgramManualChange`) brauchen eine Bestätigung: ohne `acknowledgeManualChanges` 409 `program-proposal-manual-changes` mit `manualChanges`; die Oberfläche fragt einmal über `ConfirmService` und wiederholt.
- **Ablehnen** (FA-PROG-11): Status `rejected`, alle Änderungen `rejected`, Gründe als JSON `{reasons, text}` in `rejection_reason`; das Programm bleibt. Neue Spalte `decided_at` (Changeset `program-0003-proposal-decision`), auch in Datenauskunft und Spiegel.
- **Rückfrage** (FA-PROG-13): `POST …/follow-up` mit `text` im Modul `ai` (es darf `program` nutzen, nicht umgekehrt), `@RateLimited`, 202. Sie fordert über `ProgramProposals.request` einen Vorschlag mit Auslöser `follow_up`, dem Text als Rückmeldung und `previous_proposal_id` an; der neue ersetzt den offenen (FR-12).
- **Wunsch als Bedingung** (`ProgramWish`): Rückfragen und Wünsche werden vor dem Rahmen in Bedingungen übersetzt (Übungen ausschließen, Geräte meiden, Geräte bevorzugen), über einen kurzen Modellaufruf mit Schema und zusätzlich ohne Modell über Verneinungen („keine …“, „ohne …“, „no …“). Abgeglichen wird deterministisch gegen Namen und Aliasse; das Modell wählt keine Übung. Ausgeschlossene Übungen müssen ersetzt werden, die Bedingungen stehen als Fakten im Bereich `request`.
- **Abgelehnte Austausche** (FR-13): Ein späterer Vorschlag bietet einen abgelehnten Austausch nicht wieder an, solange das Ziel gleich ist (das Ziel steht in der Grundlage jedes Vorschlags). Eine Position, die ersetzt werden **muss** (Gerät fehlt, ausgeschlossen, Wunsch), darf jeden Kandidaten nehmen.
- **Benachrichtigung**: Ist ein Vorschlag offen, sendet `ProgramProposals` nach dem Commit eine Push-Nachricht `PushOccasion.PLAN_PROPOSAL` mit Ziel `/program/proposal`.
- Kennzahl `gymprint.program.proposal.decisions` mit Ausgang (ohne Person).

### Client

- Bildschirm `/program/proposal` (`ProgramProposalReview`), Vergleich nur über `proposalReview` (`core/program/proposal-review.ts`): je Tag Änderungen mit BISHER (aus `PlanService`) und NEU (aus `proposedVersion`), Art mit Richtung bei angepasster Belastung, Grund (FR-15) und Erklärung, unveränderte Übungen zugeklappt, Zähler und Gültigkeit. Reiter je Tag (WAI-ARIA Tabs), Karten mit „Übernehmen“/„Behalten“; Tastatur: ←/→ zwischen Karten, Leertaste schaltet (Klärung #23 Punkt 8). Tablet BISHER/NEU nebeneinander, Desktop Tagesspalte mit Zählern und Erklärung dauerhaft.
- Entscheidungen nur über `ProgramService.acceptProposal`/`rejectProposal`/`askAboutProposal` (online, `gpOnlineOnly`; ansehen offline aus dem Spiegel, Klärung #23 Punkt 5); Fehler über `decisionError`. Sheets `ProposalRejectSheet` (Gründe als Chips, Freitext) und `ProposalAskSheet`.
- Hinweise auf einen offenen Vorschlag: Karte auf Start und Programm (`gp-program-proposal` mit „Ansehen“), „Aktion nötig“ an der KI-Schaltfläche (`requireAction` im Rahmen), Chip `request_program_proposal` im Chat.

## Abweichungen

- **Keine Tabelle `ProposalFeedback`**: Die Rückfrage ist selbst ein Vorschlag (`trigger = follow_up`, Text in `feedback`, Verweis `previous_proposal_id`), Ablehnungsgründe stehen am Vorschlag. Eine eigene Tabelle hätte nur dieselben Felder doppelt gehalten.
- **Kein Ablauf-Job**: Abgelaufene Vorschläge werden beim Zugriff geprüft (409, Client blendet sie über `validUntil` aus); der Statuswechsel auf `expired` im Hintergrund kommt mit den automatischen Auslösern in #109.
- **Abgelehnte Austausche** gelten nur bei gleichem Ziel und nicht für Positionen, die ersetzt werden müssen (sonst könnte ein abgelehnter Ersatz eine nötige Änderung blockieren).
- **Eigene Änderungen** seit dem Vorschlag verhindern das Annehmen nicht, sondern brauchen eine Bestätigung; sie bleiben überall erhalten, wo der Vorschlag die Übung nicht ausdrücklich ändert.
- Spracheingabe im Sheet „Rückfrage stellen“ folgt mit #114.

## Folgen

- Annahme und Ablehnung sind serverseitig geprüft und transaktional; das Gerät liest nur den Spiegel.
- Neue Fehler `program-proposal-closed`, `-expired`, `-outdated`, `-manual-changes`, `-mix` mit Texten in `public/i18n`.
- Tests: `ProgramProposalDecisionIT` (Abnahmekriterium 10, erste Annahme, Ablehnen, Ablauf, Rückfrage ohne Beinpresse, `expectNotFoundForOtherUser`), `ProgramWishTest`, `proposal-review.spec.ts` (Regeln und Bildschirm), E2E `program-proposal.e2e.ts`.
