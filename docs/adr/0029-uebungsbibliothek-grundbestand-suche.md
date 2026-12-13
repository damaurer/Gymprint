# ADR 0029: Übungsbibliothek: Datenmodell, Grundbestand und Suche

- Status: angenommen
- Datum: 26.11.2026
- Aufgabe: #54 (Schritt 31 von 115), Epic #7 Übungsbibliothek
- Anforderungen: FA-EXER-01 bis FA-EXER-04 · FA-TYPE-01 · E-51, E-55, E-56, E-57
- Bezug: docs/01 §4.7, §5, §5a · docs/02 §3.3, §3.10 · docs/06 · ADR 0005 (Domänenbasis), ADR 0023 (Synchronisation)

## Kontext

Die gemeinsame Bibliothek startet mit dem Grundbestand aus `docs/daten/uebungen-grundbestand.json` (Stand 13.11.2026, 1.520 Übungen aus eigenem Bestand, free-exercise-db, wger und eigenen Ergänzungen). Der Client spiegelt sie offline (#55) und braucht dafür eine Version, die sich nur ändert, wenn sich etwas für alle geändert hat. Die Suche muss während der Eingabe schnell bleiben und mit Umlauten, Schreibweisen ohne Umlaut und englischen Namen umgehen.

## Entscheidung

### Modul und Datenmodell

- Neues Fachmodul `app.gymprint.exercise` (docs/02 §3.1 ergänzt), Tabelle `exercise` mit den Listen `exercise_alias`, `exercise_muscle_group` (Position 0 ist die Hauptmuskelgruppe) und `exercise_tracking_type`, dazu `exercise_source` (Quellen für „Über Gymprint“) und `exercise_library` (genau eine Zeile mit der Version).
- **Schlüssel:** wie alle Entitäten eine UUID als Primärschlüssel (`AbstractEntity`), die Slug-ID (`ex-…`) als eindeutiger fachlicher Schlüssel `slug`. Für den Grundbestand ist die UUID aus der Slug-ID abgeleitet (`Exercise.libraryId`, Namensraum-UUID Version 3 über `gymprint:exercise:<slug>`). So ist sie auf jedem Server und nach jedem Neuaufbau gleich, und Pläne, Trainings und Sicherungen dürfen sie speichern. Slug als Primärschlüssel hätte eine zweite Art Schlüssel neben allen übrigen Entitäten eingeführt.
- Normierte Werte als Enums (`Category`, `MovementPattern`, `Equipment`, `MuscleGroup`, `Difficulty`, `TrackingType`, `ExerciseOrigin`, `ExerciseVisibility`, `ReviewStatus`). In Datenbank, API und Datendatei steht der technische Wert klein mit Unterstrich (`reps_weight`), die Anzeige übersetzt der Client. Prüfstatus: `reviewed`, `unreviewed`, `rejected`, `merged` (mit `merged_into_id`, Prüfregel in der Tabelle).
- Schwierigkeit, Beschreibungen, Quell-ID und Lizenzautor sind optional (E-56, E-57: 645 Übungen ohne Schwierigkeit, 1.387 ungeprüft).
- Bild-URL ist vorgesehen, aber leer (Bilder sind eine spätere Ausbaustufe); Quellenlinks bei Herkunft „Agent“ kommen mit #102.

### Eigene Übungen erst mit #56

Die Tabelle kennt Herkunft (`library`, `member`, `agent`) und Sichtbarkeit (`public`, `private`), aber noch keinen Eigentümer. Mit #56 kommt `owner_id` (nullbar, Fremdschlüssel auf `user_profile`) mit `UserDataContributor`, Sync-Handler und den Abfragen „für alle oder eigene“. Bis dahin liefern alle Endpunkte nur Übungen für alle; ein Eigentümerfeld ohne Contributor hätte die Regel aus ADR 0018 unterlaufen.

### Import des Grundbestands

- Die Datei bleibt die eine Quelle unter `docs/daten/`; der Build kopiert sie nach `db/data/exercise/` in den Klassenpfad (`maven-resources-plugin`, nicht unter `db/changelog/`, sonst läse `includeAll` sie als Changelog). `ExerciseLibraryFileTest` prüft, dass die Kopie gleich ist.
- Liquibase-Changeset `exercise-0003-import-grundbestand` mit `customChange` `ExerciseLibraryChange`. Dessen Prüfsumme ist der SHA-256 der Datei, das Changeset hat `runOnChange: true`: Eine neue Fassung der Datei wird beim nächsten Start abgeglichen, ohne neues Changeset und ohne dass ein veralteter Bestand unbemerkt bleibt.
- Der Abgleich (`ExerciseLibraryImporter`, JDBC auf der Verbindung des Aufrufers, damit auch die Administration in #57 ihn nutzen kann) geht über die Slug-ID: neu anlegen, geänderte Felder oder Listen aktualisieren (Version +1), Übungen des Grundbestands, die in der Datei fehlen, deaktivieren statt löschen. Unveränderte Übungen werden nicht geschrieben; ein zweiter Import derselben Datei schreibt nichts.
- Der Prüfstatus wird nie herabgesetzt: Was die Administration geprüft, abgelehnt oder zusammengeführt hat, bleibt so; „geprüft“ aus der Datei wird übernommen. Wie Korrekturen der Administration an Feldern einen späteren Dateiimport überstehen, legt #57 fest (bis dahin gibt es keine).
- Eine ungültige Datei (unbekannter Wert, doppelte oder ungültige ID, fehlendes Pflichtfeld, Standard-Erfassungsart nicht unter den erlaubten) bricht den Start ab, bevor etwas geschrieben ist. Das Protokoll nennt nur Zählungen.

### Bibliotheksversion

- Version = `<Fassung der Datei>.<Zähler>`, z. B. `2026-11-13.7815` nach dem ersten Import (1.520 Übungen und 6.295 Listeneinträge). Die Fassung setzt der Import, wenn er etwas geändert hat.
- Den Zähler erhöhen **Trigger** (`exercise-0002`): jede echte Änderung an einer Übung mit `visibility = 'public'` (auch der Wechsel von oder nach `public`) und jede Änderung an den Listen einer solchen Übung. Eigene Übungen ändern die Version nicht. So hält jede künftige Änderung (#56 Vorschlag für alle, #57 Pflege, #102 Agent) die Regel „die Version ändert sich genau dann, wenn sich globale Übungen ändern“ ein, ohne dass ein Dienst daran denken muss. Der Zähler sagt nur „anders“, nicht „wie viele Änderungen“; ein Import erhöht ihn je geschriebener Zeile.

### Suche

- `GET /api/exercises?q=&muscle=&equipment=&difficulty=&category=&trackingType=&lang=&page=&size=`. Mehrere Werte eines Filters sind oder-verknüpft (der Client fasst so grobe Muskelgruppen aus feinen zusammen), Filter untereinander und-verknüpft. Unbekannte Werte ergeben 400. Seiten mit höchstens 100 Treffern; Treffer ohne Beschreibung, die liefert `GET /api/exercises/{id}`.
- Sichtbar in Suche und Filtern: `visibility = 'public'`, aktiv, nicht abgelehnt und nicht zusammengeführt. Detail und Gesamtabzug enthalten auch deaktivierte und zusammengeführte Übungen, weil Pläne und Historien weiter auf sie zeigen (FA-EXER-09).
- **Suchtext in Java normalisiert** (`ExerciseSearchText`): klein, ohne Akzente, Satzzeichen als Leerzeichen, `ß` → `ss`, Umlaute doppelt (`ä` → `ae` und `ä` → `a`), Namen beider Sprachen und Aliasnamen. Die Anfrage läuft durch dieselbe Normalisierung. `unaccent()` in der Datenbank wäre die Alternative gewesen, ist aber nicht `IMMUTABLE` und taugt damit nicht für einen Ausdrucksindex; eine Hülle, die es als `IMMUTABLE` ausgibt, verliert die Garantie bei einem Wechsel des Wörterbuchs. Die Erweiterung bleibt für die Suche nach Lebensmitteln und Gyms.
- GIN-Trigramm-Index auf `search_text`; Bedingung `q <% search_text` (Wortähnlichkeit über der Schwelle 0,6) oder `search_text like '%q%'`, beide nutzen den Index. Sortierung nach `word_similarity`, dann `similarity` (die Grundform vor längeren Varianten), dann Name. Ohne Freitext nach Name in `lang`.
- Ergebnis Testcontainers mit dem vollen Grundbestand: Median deutlich unter 50 ms (`ExerciseLibraryIT`).

### Spiegelung und Quellen

- `GET /api/exercises/library-version` liefert Version, Fassung, Zähler und Zeitpunkt (`no-store`).
- `GET /api/exercises/library` liefert den Gesamtabzug aller Übungen für alle mit `ETag` = Version; `If-None-Match` mit der aktuellen Version ergibt 304. Das fertige JSON und seine gzip-Fassung liegen in einem Caffeine-Cache je Version (höchstens zwei Einträge); gebaut wird in einer lesenden Transaktion mit `REPEATABLE READ`, damit Version und Inhalt zusammenpassen. Ratenbegrenzung `exercise-library` (30 je Stunde und Person).
- **gzip trotz BREACH-Regel:** Übrige API-Antworten bleiben unkomprimiert (ADR 0006). Der Gesamtabzug enthält nur Daten für alle, keine Geheimnisse und nichts aus der Anfrage; ein BREACH-Angriff braucht beides in derselben Antwort. Komprimiert wird nur, wenn der Client `gzip` annimmt (etwa 1,6 MB werden etwa 0,3 MB).
- `GET /api/exercises/sources`: Quellen in der Reihenfolge der Datei mit Name, Adresse, Lizenz und der Zahl sichtbarer Übungen je Lizenz, für „Über Gymprint“ (E-55: wger nur Namen und Zuordnungen, Lizenz und Autor je Eintrag im Abzug).
- Alle Endpunkte liegen unter `/api/**` und verlangen Anmeldung und Einwilligung (ADR 0020).

## Folgen

- #55 spiegelt den Abzug in IndexedDB und sucht offline mit derselben Normalisierung; die Regeln in `ExerciseSearchText` sind dort nachzubilden (Testfälle aus `ExerciseSearchTextTest`).
- #56 ergänzt `owner_id` samt Contributor und Sync-Handler, nimmt eigene Übungen in Suche und Detail auf (`expectNotFoundForOtherUser`) und entscheidet über Slugs eigener Übungen (eindeutig über alle).
- #57 nutzt `ExerciseLibraryImporter` für den Import neuer Fassungen über die Oberfläche und regelt, wie Korrekturen der Administration einen späteren Dateiimport überstehen.
- Eine neue Fassung der Datendatei wird beim nächsten Start automatisch abgeglichen; die Zahlen in docs/06 sind dann nachzuziehen.
- Umgesetzt mit #56 in ADR 0031: `owner_id` nullbar mit Prüfregel, Slugs eigener Übungen `ex-<uuid>`.
- Umgesetzt mit #57 in ADR 0032: Korrekturen der Administration markiert `curated_at`; der Import lässt solche Übungen unverändert und zählt sie als „behalten“. Import über die Oberfläche mit Vorschau nutzt denselben `ExerciseLibraryImporter`.
