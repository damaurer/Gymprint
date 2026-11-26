# ADR 0033: Trainingspläne: Datenmodell, Synchronisation und Konfliktregeln

- Status: angenommen
- Datum: 26.11.2026
- Aufgabe: #58 (Schritt 35 von 115), Epic #8 Trainingspläne und Konfigurator
- Anforderungen: FA-PLAN-01 · FA-PLAN-03 · FA-PLAN-06 · FA-PLAN-07 · FA-PLAN-11 · FR-04 · FA-PWA-05 · E-45
- Bezug: docs/01 §4.3, §6 · docs/02 §3.3, §3.6 · ADR 0023 (Synchronisation auf dem Server), ADR 0025 (Synchronisation im Client), ADR 0031 (eigene Übungen), ADR 0032 (Administration)

## Kontext

Pläne werden offline auf mehreren Geräten bearbeitet. Ändern zwei Geräte verschiedene Teile eines Plans, soll der Server automatisch zusammenführen; überschneiden sich die Änderungen, wählt die Person zwischen beiden Fassungen (E-45). Für einen Drei-Wege-Vergleich braucht der Server den Stand, auf dem die Änderung des Geräts beruht. Das Sync-Protokoll (ADR 0023) liefert nur `baseVersion` und die geänderten Felder.

## Entscheidung

### Modul und Datenmodell

- Neues Fachmodul `plan` (`app.gymprint.plan`). Es hängt von `exercise` und `sync` ab, nicht umgekehrt.
- `WorkoutPlan` (Eigentümer, Name bis 100 Zeichen, Beschreibung bis 2000, Tags aus der festen Liste nach FA-PLAN-03, geschätzte Dauer, Herkunft `own`/`ai_plan`/`ai_program`/`shared`/`imported`, archiviert) mit Tabelle `workout_plan_tag`.
- `PlanExercise` (Tabelle `plan_exercise`, UUID vom Gerät, Position, Übung, Erfassungsart optional, Parameter als JSON-Objekt, Gruppe `groupId`/`groupType`/`groupParams`, Regeln in ADR 0035) und die Satzvorlagen als Elementsammlung `plan_set_template` (Gewicht, Wiederholungen, Dauer, Distanz, Runden, Intensität mit Einheit `level`/`watt`/`kmh`, Seite `left`/`right`, Pause). Ungenutzte Felder bleiben leer. Grenzen: 50 Übungen je Plan, 30 Sätze je Übung, Parameter flach mit höchstens 20 Schlüsseln.
- Die Version am Plan gilt für das ganze Aggregat. Hibernate erhöht sie nicht, wenn sich nur eine Planübung ändert; deshalb hält `content_hash` die SHA-256-Prüfsumme des Inhalts. Jede inhaltliche Änderung ändert sie und damit die Version.
- Parameter (`params`, `groupParams`) stehen als JSON-Text in kanonischer Form (sortierte Schlüssel, ganze Zahlen ohne Nachkommastellen). Kein `jsonb`-Mapping in Hibernate: gleiche Inhalte sollen gleich vergleichen, und Hibernate bräuchte dafür Jackson 2.

### Synchronisation

- `PlanSyncHandler` (Entität `plan`, `ConflictRule.VERSION_CHECK`). Felder im Patch: `name`, `description`, `tags`, `origin`, `archived`, `exercises`. `exercises` kommt immer als vollständige Liste in Planreihenfolge. `estimatedDurationSeconds` berechnet der Server und liefert es im Stand; im Patch ist es unzulässig.
- Jede gespeicherte Version wird als Fassung in `workout_plan_revision` abgelegt (JSON-Text wie im Protokoll, je Plan die jüngsten 50). Die Fassungen sind technisch, werden nicht exportiert und mit dem Plan über den Fremdschlüssel gelöscht.
- `baseVersion` gleich der Serverversion: Die Felder des Patches werden übernommen.
- `baseVersion` älter: Drei-Wege-Vergleich (`PlanMerge`) zwischen der Fassung der Basisversion, dem Serverstand und dem Patch.
  - Planfelder: Hat nur eine Seite ein Feld geändert, gilt ihre Fassung. Haben beide es verschieden geändert, ist es ein Konflikt.
  - Planübungen über ihre UUID, jeweils als Ganzes (Übung, Erfassungsart, Parameter, Gruppe, Sätze). Beide verschieden geändert ergibt einen Konflikt. Löschen gewinnt gegen Ändern. Neue Übungen beider Seiten bleiben.
  - Reihenfolge: Die gemeinsamen Übungen folgen der Seite, die umsortiert hat. Haben beide verschieden umsortiert, ist es ein Konflikt. Neue Übungen stehen hinter ihrem Vorgänger auf ihrer Seite.
  - Ohne Konflikt speichert der Server den zusammengeführten Stand als neue Version und antwortet `APPLIED`. Bei Konflikt antwortet er `CONFLICT` mit dem Serverstand; das Konflikt-Sheet zeigt beide Fassungen. Wählt die Person ihre Fassung, schreibt der Client sie auf Basis der Serverversion erneut. Danach ist der Plan auf allen Geräten gleich.
  - Fehlt die Fassung der Basisversion (älter als 50 Versionen) oder fehlt `baseVersion`, ist es ebenfalls ein Konflikt.
- Neue oder geänderte Übungs-IDs müssen für die Person verwendbar sein (`ExerciseService.referenceable`): Übungen für alle, auch deaktivierte, und eigene Übungen. Sonst `error.plan.exerciseUnavailable`. Eine zusammengeführte Übung wird durch ihr Ziel ersetzt. Eine UUID einer Planübung, die schon ein anderer Plan nutzt, ist ungültig.
- Herkunft: Das Gerät legt Pläne nur als `own` oder `imported` an, danach ändert sie sich nicht. KI-Pläne und Programme (#96 ff.) und geteilte Pläne (#62, ADR 0036) setzt der Server.

### Client

- Lokale Tabelle `plan` (Schema 6), `PlanService` (anlegen, ändern nur geänderter Felder, duplizieren mit neuen UUIDs, löschen) und `estimatePlanDuration`.
- Versionsgeprüfte Entitäten (`VERSION_CHECKED_ENTITIES`) dürfen nicht mit sich selbst in Konflikt geraten. Zwei Änderungen desselben Geräts auf derselben Basis sähen für den Server sonst wie zwei Geräte aus. Deshalb:
  - `LocalStore.write` fasst eine Änderung mit einer noch nie gesendeten Operation desselben Objekts zusammen.
  - `SyncService` sendet je Objekt nur eine Operation pro Stapel.
  - Nach der Quittung setzt `SyncService` die Basis der nächsten Operation auf die neue Version, wenn der Server ohne fremde Änderungen angewendet hat (neue Version = Basis + 1, beim Anlegen 0). Sonst bleibt die alte Basis und der Server vergleicht drei Wege.
  - Bei einem Konflikt gehören spätere, nie gesendete Änderungen am selben Objekt zur eigenen Fassung im Konflikt-Sheet.
- `CONFLICT_PRESENTERS` bereitet die Felder für das Konflikt-Sheet auf. Für Pläne zeigt er die Übungen als „Name · Sätze: n“ und übersetzt Tags und Herkunft.

### Geschätzte Dauer (FR-04)

- Gleiche Rechnung in `PlanDuration` (Java) und `estimatePlanDuration` (TypeScript). Beide prüfen dieselben Fälle aus `src/test/resources/plan/duration-cases.json`.
- Je Satz zählt die Ausführungszeit, Startwert 45 Sekunden, plus die Pause. **Ergänzung zu FR-04:** Hat ein Satz eine Dauer (Halten, Ausdauer, Intervall), zählt sie statt der festen Zeit, und Runden vervielfachen die Ausführungszeit. Mit der festen Zeit allein wären 30 Minuten Laufband 45 Sekunden. Korrigiert in ADR 0034: Runden wiederholen Ausführung und Pause.
- „Konfigurierbar“ heißt hier ein Parameter der Funktion (Startwert `SECONDS_PER_SET`). Eine eigene Einstellung je Person käme mit dem Modul `settings` und müsste dann auf beiden Seiten verwendet werden.

### Verweise auf Übungen und Löschen

- `PlanExerciseUsage` ist zugleich `ExerciseUsage` (Löschschutz mit Plannamen, `countUses` für die Prüfliste) und `ExerciseMergeParticipant`. Beim Zusammenführen hängt es die Planübungen aller Personen um; jeder Plan bekommt eine neue Version und eine Meldung in der Änderungsfolge. Im Client meldet `planExerciseUsage` dasselbe aus der lokalen Tabelle (`EXERCISE_USAGE`).
- Löschen eines Plans löscht Planübungen, Sätze und Fassungen. Abgeschlossene Trainings (#64 ff.; hier stand zunächst irrtümlich #61, korrigiert mit ADR 0035) verweisen über einen nullbaren Fremdschlüssel mit `on delete set null` auf den Plan und speichern den Plannamen als Momentaufnahme (FA-PLAN-07). Bis dahin gibt es keine Trainings, die betroffen sein könnten.
- `PlanDataContributor` (`UserDataOrder.PLANS` = 50, nach den Übungen): Export im Format des Protokolls (Abschnitt `plans` in `docs/formate/gymprint-export.schema.json`). Der Import legt fehlende Pläne an und überschreibt nie; bei vergebener ID bekommen Plan, Planübungen und Gruppen neue UUIDs. Bei der Kontolöschung werden alle Pläne gelöscht.

## Konsequenzen

- Programme (#100 ff.) können `PlanMerge` und das Fassungsprinzip übernehmen. Sie tragen sich dafür in `VERSION_CHECKED_ENTITIES` ein.
- Eigene REST-Endpunkte für Pläne gibt es nicht. Erstbefüllung und Abgleich laufen über Snapshot und Änderungsfolge.
- Die Oberfläche (#59) arbeitet nur über `PlanService` und `estimatePlanDuration`.
- Verworfen: den Basisstand im Patch mitzuschicken. Das hätte das allgemeine Protokoll erweitert und die Datenmenge verdoppelt.
- Verworfen: Feld für Feld „neuester gewinnt“. Das widerspricht E-45, weil überschneidende Änderungen still verloren gingen.
