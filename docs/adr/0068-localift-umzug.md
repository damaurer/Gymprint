# ADR 0068: Umzug von LOCALlift über die Sicherung

- Status: angenommen
- Datum: 27.11.2026
- Aufgabe: #95 (Schritt 72 von 115), Epic Import, Export und LOCALlift-Umzug (#14)
- Anforderungen: MIG-01, MIG-02, MIG-03, MIG-04 · FA-SET-07 · Abnahmekriterium 6 · docs/01 §5, §8, §9 · docs/02 §3.9 · docs/03 A11.1 · docs/07 10.1
- Bezug: ADR 0067 (Import einer Sicherung) · ADR 0037 (Plandatei, Abgleich der Übungen) · ADR 0029 (Übungsbibliothek) · ADR 0040 (Kennzahlen)

## Kontext

Wer LOCALlift nutzt, soll mit einer Sicherung umziehen: Pläne, Einheiten und Übungen vollständig, Übungen der Bibliothek zugeordnet, und ein zweiter Import derselben Datei ohne Duplikate. Die Sicherung `localift-backup-JJJJ-MM-TT.json` hatte bis 11/2026 weder Kennung noch Version und enthielt nur `exportDate`, `plans`, `sessions` und `exercises`. LOCALlift-IDs sind Texte (`Date.now()-zufall`), protokollierte Sätze tragen keine Einheit, unvollständige Einheiten haben kein `completedAt`, und LOCALlift hat beim eigenen Import fehlende Übungen als Platzhalter „Importierte Übung“ angelegt.

## Entscheidung

### Vorarbeit in LOCALlift (damaurer/localift#9)

`src/data/backup.ts` (`buildBackup`) schreibt Fassung 2: `format: "localift-backup"`, `version: 2` und zusätzlich `settings`, `nutritionDays`, `nutritionGoals`. Die übrigen Schlüssel bleiben, der Import in LOCALlift liest beide Fassungen.

### Adapter im Importrahmen

- `LocalliftBackupFormat` ist ein weiteres `ImportFormat` (ADR 0067). Erkannt an `format: "localift-backup"` oder, ohne `format`, `schemaVersion` und `type`, an `plans`/`sessions`/`exercises` auf oberster Ebene (Fassung 1). Ein geteilter Plan (`type: "localift-plan"` mit `exercises` auf oberster Ebene) ist keine Sicherung und wird als unbekanntes Format abgelehnt. Fassungen über 2 werden mit `import-version-unsupported` abgelehnt. Die Datei wird ganz gelesen (LOCALlift hält alle Daten im Speicher des Browsers, die Dateien sind klein); es gelten dieselbe Größen- und Datensatzgrenze.
- `LocalliftBackupMapping` bildet die Datei auf die Abschnitte der Gymprint-Sicherung ab (`exercises`, `plans`, `workouts`, `nutrition`, `settings`), mit den Feldern des Exports. Die Beiträge aus #94 prüfen und schreiben unverändert; Vorschau = zurückgerollter Lauf, keine Ereignisse, `WorkoutRecalculation` danach.
- Eine Ausnahme im Rahmen: Beim Vergleich mit einer vorhandenen Einheit zählen nur die Felder, die die Datei trägt (`WorkoutDataContributor.carried`). Eine LOCALlift-Datei kennt keine Kennzahlen und keine ungenutzten Satzfelder; ohne das zählte ein zweiter Import jede Einheit als abweichend. Eine Gymprint-Sicherung trägt alle Felder, für sie ändert sich nichts.

### IDs (MIG-03)

UUID Version 5 (SHA-1, RFC 9562) mit festem Namensraum `6f1c2a64-58f4-4b8e-9d2a-3c7e1f0b9a41` über `localift:<typ>:<id>` (`plan`, `session`, `exercise`, `food-entry`); Kinder aus Eltern-ID und Position (`plan-exercise`, `session-exercise`, `set`). Importieren zwei Personen dieselbe Datei, ersetzt der Rahmen die schon vergebenen IDs wie jede fremde ID (`ImportIds.replacement`); auch dann legt ein zweiter Import nichts doppelt an.

### Übungen (MIG-02)

`ExerciseService.libraryMatcher()` (`LibraryMatcher`) ordnet wie der Plan-Import im Client (#63) zu: Slug-ID bzw. LOCALlift-ID (`source = 'locallift'`), sonst Name (Deutsch, Englisch), sonst Aliasname einer sichtbaren Übung für alle; zusammengeführte zeigen auf ihr Ziel. Die 133 Übungen der LOCALlift-Bibliothek haben dieselbe Slug-ID. Alle übrigen Übungen der Datei, auch unbenutzte, werden eigene Übungen (die Dublettenprüfung aus #94 verwendet eine eigene Übung gleichen Namens wieder). Platzhalter bekommen den Namen aus `exerciseName` der Einheiten, ohne Namen „Importierte Übung (<LOCALlift-ID>)“, damit verschiedene Platzhalter nicht zu einer Übung verschmelzen.

Muskelgruppen über eine gemeinsame Tabelle `docs/formate/localift-muskelgruppen.json` (englische Werte und alle deutschen Bezeichnungen aus LOCALlift `public/exercises.json`), gelesen von `LocalliftMuscles` (Server) und `LOCALIFT_MUSCLES` (Client, Plandatei). Kategorie aus der deutschen LOCALlift-Kategorie, sonst wie Bewegungsmuster aus der Hauptmuskelgruppe; Erfassungsart `reps_bodyweight` bei Körpergewicht, sonst `reps_weight`. Bleibt keine Muskelgruppe übrig (Platzhalter), gilt `full_body`, weil eine eigene Übung mindestens eine braucht.

### Gewichte

Gymprint speichert kg mit einer Nachkommastelle. Satzvorlagen nennen ihre Einheit (`weightUnit`). Ein protokollierter Satz nimmt die Einheit der Vorlage seiner Übung im Plan der Einheit, sonst die Antwort aus der Vorschau (`weightUnit=kg|lb`), sonst die Einheit der Einstellungen (Fassung 2), sonst Pfund, wenn irgendeine Vorlage Pfund nennt. Nennt die Datei Pfund, fragt die Vorschau danach (`source.weightUnitQuestion`). Bei Körpergewicht ohne Gewicht bleibt das Zusatzgewicht leer.

### Pläne, Einheiten, Ernährung, Einstellungen

- Pläne: Name, Beschreibung, Tags (deutsche Tags abgebildet, freie fallen weg), Planübungen nach `order`, Satzvorlagen mit Gewicht, Wiederholungen und Pause, Herkunft `imported`. Die geschätzte Dauer rechnet Gymprint selbst (`PlanDuration`), die aus LOCALlift wird nicht übernommen.
- Einheiten: Plan-Bezug nur, wenn der Plan in der Datei ist; Planname als Momentaufnahme; Sätze mit `completedAt`. Ohne `completedAt` ist das Ende der letzte Satz, sonst Start plus `durationSeconds`, sonst der Start, jeweils mit „Ende korrigiert“. Aktive Zeit und Pausen bleiben leer, Kennzahlen rechnet der Server.
- Ernährung (Fassung 2): Ziele, Tage (ohne Momentaufnahme der Ziele) und Einträge; Mahlzeiten `fruehstueck`/`mittagessen`/`abendessen`/`snack`. Das Datum ist in LOCALlift das UTC-Datum und wird unverändert übernommen; die Vorschau sagt das (`nutrition-utc-date`).
- Einstellungen (Fassung 2, nur auf Wunsch): Gewichtseinheit, Sprache, Design, Erinnerung mit Uhrzeit und Wochentagen (Bitmaske, Montag = Bit 0). Die KI-Einstellungen gelten für das lokale Modell in LOCALlift und werden nicht übernommen, ebenso Vibration.

### Vorschau

`ImportSummaryDto.source`: Fassung, fehlende Abschnitte (Fassung 1: `settings`, `nutrition`), Zahl der der Bibliothek zugeordneten Übungen, Gewichtseinheit und Hinweise. Der Client zeigt sie in `gp-import-settings` und fragt bei Pfund mit einer Auswahl kg/lb; eine andere Antwort rechnet die Vorschau mit `weightUnit` neu, weil „schon vorhanden“ und „abweichend“ bei einem zweiten Import von der Einheit abhängen.

### Testdaten

`src/test/resources/importexport/localift/generate.ts` erzeugt beide Fassungen mit dem Export-Code von LOCALlift (`node generate.ts <LOCALlift-Checkout>`): eigene Übungen (deutsche und englische Muskelgruppen), Zuordnung über Name und Alias, Platzhalter, Pfund, eine unvollständige Einheit, eine Einheit mit gelöschtem Plan, Ernährung und Einstellungen. `LocalliftImportIT` prüft damit Vorschau, doppelten Import, zwei Personen, Kennzahlen, Pfund und Einstellungen; `LocalliftMappingTest` jede Muskelgruppe einzeln.

## Folgen

- Neue Werte in LOCALlift (Muskelgruppen, Kategorien) kommen zuerst in `docs/formate/localift-muskelgruppen.json`, dann in beide Tabellen.
- Ändert LOCALlift die Sicherung noch einmal, erhöht es `version`; der Adapter lehnt unbekannte Fassungen ab, bis er sie kennt.
- Kontrahenten (#115 ff.) zählen importierte Einheiten nicht (Herkunft `imported`, wie ADR 0067).
