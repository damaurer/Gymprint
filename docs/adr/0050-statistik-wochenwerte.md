# ADR 0050: Statistik mit Wochenwerten und Datenreihen

- Status: angenommen
- Datum: 27.11.2026
- Aufgabe: #77 (Schritt 54 von 115), Epic #10 Historie, Dashboard und Statistik
- Anforderungen: FA-STAT-01 bis FA-STAT-09, FA-STAT-11, FA-STAT-12 · FR-03, FR-29 · E-39 · TNFA-02
- Bezug: docs/02 §3.3 (WeeklyStats), §3.4 (Statistik), §3.6, §3.7.15 · ADR 0040 (Kennzahlen) · ADR 0049 (Dashboard, Wochen-Streak) · Klärung #23 Punkt 10

## Kontext

Die Statistik soll alle Werte als Datenreihen liefern, auch über fünf Jahre schnell (unter 200 ms), offline und auf neuen Geräten ohne vollständige Historie stimmen und dieselben Reihen später dem Agenten geben (FA-STAT-15). docs/02 verlangt vorberechnete Wochenwerte, die transaktional mit jeder Einheit fortgeschrieben werden, einen Index für Verläufe je Übung und Wochen in der Zeitzone der Person. Gezeichnet wird erst in #78/#79.

## Entscheidung

### Wochenwerte im Modul `workout`, in derselben Transaktion

- Tabelle `weekly_stat` (Entität `WeeklyStat`) je Person und Woche mit Einheiten: Anzahl, geplante Anzahl (`planned_count`, bis #106 leer), Dauer, Trainingszeit nach Kraft, Intervall und Ausdauer, aktive Zeit, Sätze, Volumen, Distanz, neue Bestleistungen, Summe und Anzahl der Planerfüllungen (damit Durchschnitte über Wochen exakt bleiben) und je Hauptmuskelgruppe Sätze und Volumen (JSON). Wochen ohne Einheit haben keine Zeile. Die ID ist aus Person und Wochenbeginn abgeleitet.
- Die Wochenwerte liegen bei `workout` und nicht in einem eigenen Statistikmodul, das nur auf Ereignisse hört: Ereignisse kommen über die Outbox erst nach dem Commit (ADR 0038), das Issue verlangt aber, dass die Werte „sofort“ stimmen. `WeeklyStatsService.refresh` läuft daher wie die Bestwerte (ADR 0040) im `WorkoutSessionSyncHandler` bei Abschluss, Korrektur (auch einzelner Sätze) und Löschen. Neu gerechnet werden die Woche des Endes und, wenn das Ende korrigiert wurde, die Woche des alten Endes (`WorkoutSession.getEndedAtBefore`).
- Import und Zusammenführen von Übungen bauen über `WorkoutRecalculation` alle Wochen der Person neu auf (wie die Bestwerte, ohne Ereignisse).
- Jede Zeile hält ihre Grundlage fest: Zeitzone aus dem Profil (sonst UTC), Wochenbeginn aus den Einstellungen und `StatisticsRules.RULES_VERSION`. Weicht eine davon ab, baut der nächste Schreib- oder Lesezugriff alle Wochen der Person neu auf. Der Hintergrundjob `WeeklyStatsJobs` (alle 10 Minuten, `gymprint.statistics.rebuild-cron`, ShedLock) baut Personen neu auf, deren Wochen fehlen (Einheiten von vor #77) oder nach einer älteren Regelversion gerechnet sind; je Person eine Transaktion, höchstens 50 je Lauf.

### Rechenregeln

- `StatisticsRules.week` (nur Server): Eine Einheit zählt in der Woche, in der sie in der Zeitzone der Person endet (wie das Dashboard). Die Dauer einer Einheit wird im Verhältnis der aktiven Zeit ihrer Sätze (`WorkoutMetrics.activeSeconds`) auf Kraft (alle Wiederholungs-Arten, Halten, Gewicht und Strecke), Intervall und Ausdauer verteilt, abgerundet, der Rest zur Kraft; ohne Sätze ist alles Kraft. Sätze (ohne Aufwärmsätze, links und rechts als ein Satz) und Volumen je Muskelgruppe zählen bei der **Hauptmuskelgruppe** (der ersten) der Übung, damit nichts doppelt zählt. Ändert die Administration die Muskelgruppen einer Übung, folgen die Wochen beim nächsten Neuaufbau.
- Zeiträume und Kennzahlen (`StatisticsRules.range` bis `muscles`) gelten gleich im Client (`core/statistics/statistics.ts`), beide gegen `docs/formate/statistik-fixtures.json`:
  - Zeiträume aus ganzen Wochen bis einschließlich der laufenden: 4 W = 4, 3 M = 13, 6 M = 26, 1 J = 52 Wochen; „gesamt“ ab der ersten Woche mit Daten. Der Vorzeitraum ist gleich lang und liegt direkt davor; für „gesamt“ gibt es keinen.
  - Kennzahlen: Anzahl, Trainingszeit, durchschnittliche Dauer, aktive Zeit, Sätze, Volumen, Distanz, neue Bestleistungen, Planerfüllung (Durchschnitt der Einheiten mit geplanten Sätzen), Trainingstreue und längste Streak. Veränderung zum Vorzeitraum in Prozent (kaufmännisch gerundet, ohne Vorwert oder bei 0 leer), Planerfüllung und Trainingstreue in Prozentpunkten.
  - **Trainingstreue**: erreichte gegen geplante Einheiten, je Woche höchstens das Ziel (aus dem Programm, sonst eine Einheit nach Klärung #23 Punkt 10), erst ab der ersten Woche mit Daten; die laufende Woche zählt nur mit dem, was schon erreicht ist.
  - **Wochen-Streak** wie ADR 0049, mit dem Ziel je Woche; **längste Streak** ist die längste Folge erfüllter Wochen im Zeitraum, die laufende Woche unterbricht sie nicht.
  - **Muskelgruppen**: Sätze im Zeitraum absteigend; dazu Gruppen, die nur im Vorzeitraum trainiert wurden (mit 0 Sätzen). Vernachlässigt ist eine Gruppe mit weniger als einem Viertel des Durchschnitts dieser Gruppen.

### Verläufe je Übung

- `session_exercise` bekommt `owner_id` und `performed_at` (Start der Einheit) als Kopie und den Index `ix_session_exercise_owner_id_exercise_id_performed_at` (docs/02 §3.7.15: Person, Übung, Zeitpunkt). Die Spalten setzt JPA beim Speichern (`SessionExercise.copyFromSession`), bestehende Zeilen die Migration. Der Index beginnt mit `owner_id` und ersetzt `ix_session_exercise_owner_id`. Das Feld heißt `sessionOwnerId`, weil die Übung kein eigenes Eigentum ist (ADR 0018: nur `OwnedEntity` deklariert `ownerId`).
- Ein Punkt je Einheit: die besten Werte je Art der Bestleistung (`WorkoutMetrics.candidates`, `heaviest_weight` über alle Wiederholungszahlen, `estimated_max`, `most_reps`, `longest_hold`, `longest_distance`, `fastest_pace`, `most_rounds`), dazu die Arten, in denen die Einheit eine neue Bestleistung gebracht hat. Die Kennzahl passend zur Erfassungsart wählt der Client. Gesucht wird über den Start der Einheit mit sieben Tagen Vorlauf; längere Einheiten gibt es nicht.
- Programmwechsel (`markers`) folgen mit #106, Intensität im Intervall mit der Darstellung.

### Endpunkte (`/api/statistics`, Zeitraum `period` = `4w`, `3m`, `6m`, `1y`, `all`, ohne Angabe `4w`)

- `GET /api/statistics`: Zeitraum, Vorzeitraum, Kennzahlen mit Vorperiode und Veränderung, aktueller Streak, alle Wochen des Zeitraums (auch leere, mit Ziel und „erfüllt“) und Muskelgruppen. Liest nur `weekly_stat`.
- `GET /api/statistics/calendar`: Tage mit Training (Anzahl, Trainingszeit, IDs der Einheiten zum Öffnen).
- `GET /api/statistics/exercises/{id}`: Verlauf je Übung; unbekannte oder fremde eigene Übungen 404.
- `GET /api/statistics/records?muscleGroup=`: aktuelle Bestleistungen mit Hauptmuskelgruppe und Datum.
- `GET /api/statistics/nutrition`: leer bis #93 (FA-STAT-12, Kann). Körperdaten (FA-STAT-10) kommen mit #105.
- Ungültige Zeiträume oder Muskelgruppen: 400 `error.validation`. Kein Rate-Limit: Alle Abfragen sind indiziert und klein.

### Spiegel im Client

- Entität `weekly-stat` in der Synchronisation (`WeeklyStatSyncHandler`, neue `ConflictRule.SERVER_ONLY`): Erstbefüllung und Änderungsfolge liefern die Wochen, jede Geräte-Operation wird abgewiesen. Lokale Tabelle `weekly-stat` (Schema 10, Index `weekStart`). #79 rechnet daraus mit `core/statistics/statistics.ts` Kacheln und Wochenreihen auch offline.
- Datenauskunft: Abschnitt `workouts`, Typ `weeklyStat` (Server und lokaler Export), abgeleitet und nicht importiert.

## Folgen

- Lasttest `StatisticsLoadIT`: fünf Jahre mit vier Einheiten je Woche (1.040 Einheiten, 20.800 Sätze); Median über MockMvc rund 30 ms für die Übersicht, 35 ms für den Kalender, 60 ms für den Verlauf je Übung und 10 ms für die Bestleistungen (Sandbox, 27.11.2026).
- Nach dem Ausrollen baut der Job die Wochen aller Personen mit Einheiten nach und nach auf; bis dahin baut sie der erste Statistikaufruf der Person selbst auf.
- Neue Regel für die Wochenwerte: `RULES_VERSION` erhöhen, dann baut der Job alle Wochen neu auf.
- `WeeklyStatsService` bekommt `UserSettingsService` über `@Lazy`, weil die Einstellungen über die `UserDataRegistry` auch die Einheiten zählen.
