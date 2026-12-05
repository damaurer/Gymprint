# ADR 0079: Programm, Programmversionen und Wochenplan

- Status: angenommen
- Datum: 28.11.2026
- Aufgabe: #106, Epic KI-Plattform und KI-Trainer
- Anforderungen: FR-12 · FR-27 · FA-DAY-01 bis -06 · FA-DASH-04 · FA-NOTI-04 · docs/04 §5.15 · docs/07 7.1 · TNFA-05 · Klärung #23 (Empfehlungen umgesetzt)
- Bezug: ADR 0018 (Eigentümerprinzip) · ADR 0023/0025 (Synchronisation) · ADR 0027 (Datenauskunft, Kontolöschung) · ADR 0049 (Dashboard) · ADR 0050 (Statistik) · ADR 0065 (Erinnerungen) · ADR 0072/0073 (Werkzeuge, Planerzeugung) · ADR 0078 (Fitnessprofil)

## Kontext

Ein Programm verteilt Pläne auf die Woche: Tag A Montag, Tag B Mittwoch, Tag C Freitag. Die Person soll sehen, was heute dran ist, Tage für eine Woche oder dauerhaft verschieben und auslassen können, und auch offline weitertrainieren. Der Trainer schlägt Programme später vor (#107/#108) und schreibt sie fort; jede Fortschreibung ist eine neue Version mit Begründung. Dashboard, Statistik (Trainingstreue), Erinnerungen und Schnellstart kennen bisher nur Pläne und ein festes Wochenziel von einer Einheit.

## Entscheidung

### Modul `program`

Alle Entitäten sind `OwnedEntity` mit `OwnedRepository`:

| Entität (Sync-Name) | Inhalt | Schreibt |
|---|---|---|
| `TrainingProgram` (`training-program`) | Name, Status `active`/`ended`, aktive Version | Server (`SERVER_ONLY`) |
| `ProgramVersion` (`program-version`) | Nummer, gültig ab, Erklärung, Aufteilung, Dauer in Wochen, Herkunft, Grundlage (JSON für #107/#108), Ende | Server (`SERVER_ONLY`) |
| `ProgramDay` (`program-day`) | Version, Plan, Bezeichnung, Wochentag (1 = Montag, `null` ohne festen Tag), Position | Server legt an, Gerät ändert nur `weekday` (`FIELD_LATEST_WINS`) |
| `ScheduleOverride` (`schedule-override`) | Tag, Wochenbeginn, Art `moved`/`swapped`/`skipped`, neues Datum | Gerät (`FIELD_LATEST_WINS`), ID aus Person, Tag und Woche (`ProgramIds.scheduleOverride`, im Client `scheduleOverrideId`) |
| `ProgramSettings` (`program-settings`) | „Automatisch nach Leistung“, letzte Entscheidung, Zähler für #107 | Gerät nur `autoUpdate`, ID = Profil-ID |
| `ProgramManualChange` | Protokoll eigener Änderungen (Übung hinzu/weg, Sätze, Wochentag) mit vorher/nachher | Server |
| `TodayWorkout` (`today-workout`) | Variante nur für heute: Plan, Tag, Budget, geschätzte Dauer, Übungen mit Sätzen und Pause | Server (`SERVER_ONLY`) |

- **FR-12, ein aktives Programm:** Teilindex `ux_training_program_owner_id_active` (`WHERE status = 'active'`). `ProgramService.activate` schreibt ein bestehendes aktives Programm fort (neue Version, die vorige endet) statt ein zweites anzulegen. Das nutzen Annahme (#108) und Rückkehr zu einer Version (#110); bis dahin legen nur Testdaten und das Entwicklerprofil Programme an (`POST /api/dev/program`, nur `@Profile("dev")`).
- **Wochentage (FA-DAY-01):** aus dem Entwurf; fehlen sie, aus den bevorzugten Tagen im Fitnessprofil, aufgefüllt gleichmäßig (Mo, Mo/Do, Mo/Mi/Fr …).
- Programmtage verweisen auf normale Pläne (Herkunft `ai_program`, `CoachPlanService.createProgramPlan`). Pläne bleiben über die Planbearbeitung änderbar; `PlanSyncHandler` meldet geänderte Übungen und Satzzahlen als `PlanEdited`, `ManualChanges` schreibt daraus das Protokoll für jeden Tag, der den Plan nutzt. Das Protokoll ist die Grundlage, mit der #107 eigene Änderungen respektiert.

### Wochenplan und fälliger Tag (FR-27)

Regeln nur in `ScheduleRules` (Server) und `core/program/schedule.ts` (Client), beide gegen `docs/formate/faelliger-tag-fixtures.json` (Akzeptanzkriterium 21, Mitternacht, Zeitumstellung, Sonntag als Wochenbeginn, Verschieben, Tauschen, Auslassen, Training außerhalb des Plans):

- Tage und Wochen gelten in der Zeitzone der Person; eine Einheit zählt am Tag ihres Endes (wie ADR 0049).
- **Fällig** ist der erste Tag in Programmreihenfolge, der diese Woche noch nicht erledigt ist bzw. seit dem letzten Abschluss seines Vorgängers nicht mehr. Ausgelassene Tage zählen nicht mit.
- **Klärung #23, keine Nachholpflicht:** Jede Woche beginnt von vorn. Was letzte Woche liegen blieb, wird nicht nachgeholt, außer die Person startet den Tag selbst.
- **FA-DAY-04:** Ein Training an einem anderen Tag zählt als erledigt; der geplante Tag erscheint als verschoben. Die Woche ist erfüllt, sobald mindestens so viele Einheiten enden, wie das Programm Tage hat (auch Einheiten außerhalb des Plans).
- Eine Einheit gehört zu einem Tag über `programDayId` an aktivem Training und Einheit. Der Server übernimmt die Angabe nur, wenn der Tag der Person gehört (`WeeklyPlanSource.ownsDay`), sonst bleibt sie leer. Der Client setzt sie beim Start aus `?day=` oder dem Tag, der den Plan nutzt.

### Anbindung anderer Module ohne Zyklus

`workout` darf nicht von `program` abhängen (ArchUnit `NO_CYCLES_BETWEEN_MODULES`). Deshalb definiert `workout` die Schnittstelle `WeeklyPlanSource` (`plannedCount`, `ownsDay`, `dueDay`), `ProgramService` setzt sie um, Verbraucher bekommen sie mit `@Lazy`. `program` liest Einheiten nur über `ProgramSessions.endedBetween`.

- **Dashboard:** `nextDue` ist der fällige Tag, das Wochenziel des Streaks die Zahl der Tage (ohne Programm weiter eins).
- **Statistik (Trainingstreue):** `WeeklyStatsService` schreibt die geplanten Einheiten je Woche aus der Version, die in dieser Woche galt; `StatisticsService` nimmt sie als Ziel. Nach `activate` werden die Wochenwerte neu aufgebaut.
- **Schnellstart:** `PlanSuggestion.suggested(owner, zone)` und im Client `DashboardService.suggested` nehmen den Plan des fälligen Tags.
- **Erinnerungen (FA-NOTI-04):** Mit Programm gelten die geplanten Tage der nächsten 15 Tage (nach Verschiebungen und Auslassen, `ProgramService.plannedDates`) statt der Wochentagsmaske; Uhrzeit und Schalter bleiben aus den Einstellungen. `ProgramScheduleChanged` (Aktivierung, Wochentag, Verschiebung) und `SessionCompleted` planen neu. Der Text nennt den fälligen Tag.

### Verschieben nur für eine Woche (FA-DAY-02/03)

Eine Verschiebung ist eine eigene Entität je Tag und Woche, nicht eine Änderung am Tag. Zwei Geräte, die dieselbe Woche verschieben, treffen dieselbe ID; das neuere Feld gewinnt. Liegt am Ziel schon ein Tag, tauschen beide (`swapped`, zwei Einträge). Zurück auf den geplanten Tag löscht den Eintrag. Der Server prüft, dass das neue Datum in der Woche liegt. „Dauerhaft“ ändert `weekday` am Tag und landet im Protokoll.

### Kurze Variante für heute (docs/07 7.1)

`adapt_today_workout` nimmt nur das Zeitbudget (10 bis 180 Minuten) entgegen. `TodayWorkoutService.shorten` kürzt deterministisch: Grundübungen (Bewegungsmuster) zuerst, dann Sätze von hinten bis zur Hälfte bzw. zwei (Satzpaare links/rechts zählen als einer), dann Pausen über 90 s auf 75 % (mindestens 60 s), zuletzt Übungen von hinten (mindestens eine bleibt). Gemessen wird mit `PlanDuration`. Plan und Programm bleiben unverändert. Je Tag gibt es höchstens eine Variante; ältere löscht der nächste Aufruf. Im Client wendet `applyTodayVariant` sie beim Start an, und das Dashboard zeigt sie unter „Heute fällig“.

### KI-Werkzeuge

- `get_active_program`: Name, Version, „gültig seit“ relativ, gekürzte Erklärung, Tage mit Wochentag und Übungen kompakt, Stand der Woche und fälliger Tag. Programme und Tage gehen nur als Platzhalter hinaus (`R…`, `T…`).
- `adapt_today_workout`: Ausgang `created` (Chip „Kurzes Training für heute erstellt“, öffnet die Startseite) bzw. `nothing`.

Beide stehen in `COACH_TOOLS` (`AnonymizationIT`); der Kanarienvogel hat dafür ein Programm mit markierten Texten.

### Datenvertrag

`ProgramDataContributor` (Abschnitt `program`, `UserDataOrder.PROGRAM` = 57, nach Plänen, vor Einheiten) exportiert alles und löscht es von den Blättern zur Wurzel. **Kein Import:** Ein Programm hängt an Vorschlag und Begründung des Trainers. Die Pläne der Tage kommen mit dem Abschnitt `plans`. Importierte Einheiten behalten einen Programmtag nur, wenn er im Konto existiert. Im Client baut `programExportSection` Programme, Tage und Verschiebungen aus der lokalen Kopie. Versionen, Einstellungen, Protokoll und Varianten kommen aus dem letzten Abruf.

### Client

Lokale Tabellen (Version 20): `training-program`, `program-version`, `program-day` (Index `versionId`), `schedule-override` (Index `weekStart`), `program-settings`, `today-workout` (Index `date`). Lesen und Schreiben nur über `ProgramService` (`core/program/program.service.ts`, Regeln in `core/program/program.ts`). Bildschirm `/program`:

- Wochenleiste mit Form und Text je Zustand: Häkchen, Pfeil, Strich und Rahmen.
- Gedrückthalten oder „Verschieben“ an der Karte öffnet ein Sheet mit „Nur diese Woche“ oder „Dauerhaft“, Auslassen und Zurück.
- Tageskarten mit „Heute fällig“ und Start.
- Aktualisierung mit dem Schalter „Automatisch nach Leistung“. „Jetzt aktualisieren“ bleibt bis #107 deaktiviert.

## Folgen

- #107/#108 legen Versionen über `ProgramService.activate` an und füllen `basis` und `ProgramSettings`. #110 zeigt Versionen und Protokoll unter `/program/history`.
- Neue Verbraucher des Wochenplans gehen über `WeeklyPlanSource` bzw. `ProgramService.active` im Client, nie direkt über die Tabellen.
- Wer eine Regel des Wochenplans ändert, ergänzt zuerst einen Fall in den Fixtures.
