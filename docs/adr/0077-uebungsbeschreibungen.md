# ADR 0077: Fehlende Übungsbeschreibungen ergänzen

- Status: angenommen
- Datum: 28.11.2026
- Aufgabe: #104, Epic KI-Plattform und KI-Trainer
- Anforderungen: E-55 · E-56 · FA-EXER-01 · TNFA-03 · TNFA-05 · Klärung #23 (Empfehlungen umgesetzt)
- Bezug: ADR 0029 (Übungsbibliothek, Grundbestand als Datei) · ADR 0030 (Spiegel im Client) · ADR 0032 (Administration, Import mit Vorschau) · ADR 0069/0070 (KI-Zugang, Anonymisierung) · ADR 0075 (Beschreibung generieren)

## Kontext

Von 1.520 Übungen des Grundbestands haben 1.387 keine deutsche Beschreibung (787 nur eine englische, 600 gar keine). Der Agent soll sie vor dem Start ergänzen (E-56), Administratoren prüfen nach Nutzungshäufigkeit. Texte aus wger dürfen nicht übernommen werden (E-55). Die Bibliothek ist eine Datei im Repository, die Liquibase beim Start abgleicht (ADR 0029); Korrekturen der Administration dürfen ein späterer Import nicht überschreiben (ADR 0032).

## Entscheidung

### Stapellauf als Entwicklerwerkzeug (Profil `batch`)

`LibraryDescriptionRunner` (Paket `app.gymprint.ai.batch`) läuft nur im Profil `batch`, liest `docs/daten/uebungen-grundbestand.json`, schreibt dieselbe Datei im selben Format zurück (Einrückung, Trennzeichen, kein Zeilenende; `LibraryJson`, Test gegen die echte Datei) und beendet die Anwendung. Das Ergebnis ist ein normaler Commit der Datei; Server und Geräte bekommen die Texte über den Liquibase-Abgleich und das Bibliotheksdelta.

- **Modell:** über `AiGateway.withoutPerson(AiTask.LIBRARY_DESCRIPTION)`. Der Zugang prüft globalen Schalter, aktive Konfiguration (Zweck `chat`) und freigegebenen Anbieter (`AiAccessGuard.checkWithoutPerson`), die Beraterkette (Resilienz, Anonymisierung) bleibt dieselbe. Es gibt keine Person, kein Kontingent je Person und keine Werkzeuge.
- **Prompt:** `ExerciseDescriptionPrompt`, gemeinsam mit „Beschreibung generieren“ (#102): Du-Form, 3 bis 6 kurze Sätze zur Ausführung, ein Satz zur häufigsten Fehlerquelle, höchstens 600 Zeichen, englische Fachbegriffe aus dem Namen bleiben, Glossar `ai/description-glossary.json` (Anzeigenamen der normierten Werte aus den Übersetzungsdateien plus feste Begriffe). Name und Vorlage stehen als Daten in Anführungszeichen.
- **Zwei Fälle:** Hat die Übung einen Text in einer Sprache, wird er in die andere übertragen (Herkunft `uebersetzt`). Hat sie keinen, entsteht der deutsche Text aus Name und normierten Angaben, der englische als Übertragung davon (beide `generiert`). wger-Einträge haben keine Texte; fremde Texte aus wger lehnt schon das Lesen der Datei ab.
- **Unsicher:** Antwortet das Modell `UNSICHER`/`UNSURE`, bleibt der Text leer, die Übung bekommt `descriptionGap: unsicher` und steht in der Prüfliste.
- **Prüfungen** (`DescriptionChecks`): Sprache (Häufigkeitswörter), Länge 80 bis 750 Zeichen, keine Links, kein HTML oder Markdown, keine Zahlenangaben zu Wiederholungen, Sätzen oder Gewicht, Dauer nur bei Halten, Intervall und Ausdauer. Schlägt eine fehl, gibt es einen zweiten Versuch; schlägt er wieder fehl, bleibt der Text leer mit `descriptionGap: pruefung`.
- **Fortsetzen und Idempotenz:** Je Übung eine Zeile in `.description-batch/state.jsonl` mit dem Hash der Eingabe (Name, normierte Angaben, Quelltext, Prompt-Version). Ein zweiter Lauf übernimmt passende Zeilen ohne Aufruf; eine abgebrochene letzte Zeile wird übersprungen. `limit` begrenzt einen Lauf.
- **Ratenbegrenzung und Kosten** (TNFA-03): Mindestabstand aus `rate-per-minute`, Tokens aus den Metadaten der Antwort, Kosten aus den Preisen je Million Tokens. `estimate=true` ruft nichts auf und schätzt Tokens und Kosten für alle offenen Übungen. Der Bericht `.description-batch/report.md` enthält Zählungen, Kosten und 20 Stichproben, nie Prompts. Ins Protokoll kommt nur die Fehlerart (TNFA-05).
- **Tests ohne Netz:** Der Lauf ist gegen ein Modell-Interface geschrieben (`LibraryDescriptionBatch.Model`); die Tests nutzen ein Fake, der Zugang ohne Person läuft in den bestehenden Replay-Tests mit.

### Herkunft je Text in der Datei

Neue Felder je Eintrag (Schema `docs/formate/uebungen-grundbestand.schema.json`): `descriptionDeSource`/`descriptionEnSource` (`quelle`, `uebersetzt`, `generiert`, `redaktion`; fehlt bei vorhandenem Text = `quelle`), `descriptionDeDate`/`descriptionEnDate` und `descriptionGap` (`unsicher`, `pruefung`). In der Datenbank stehen Herkunft, Prüfzeitpunkt und Lücke je Sprache an `exercise` (`exercise-0007`), über die API in Wire-Werten (`source`, `translated`, `generated`, `edited`).

### Import schützt geprüfte Texte

Ist ein Text einer Sprache geprüft (`description_*_reviewed_at`), lässt der Dateiimport ihn stehen, auch wenn die Datei einen anderen hat. Die Vorschau zählt geänderte Beschreibungen (`descriptions`) und solche Konflikte (`conflicts`) getrennt und zeigt Beispiele. Der Abgleich beim Start (Liquibase) nutzt denselben Importer und erkennt die neuen Spalten selbst, weil der erste Import vor `exercise-0007` läuft.

### Prüfliste „Beschreibungen“

In der Prüfliste der Administration (`gp-admin-description-review`, `GET /api/admin/exercises/descriptions`) stehen Übungen des Grundbestands mit ungeprüftem automatischem Text oder fehlender Sprache, sortiert nach Verwendungen (`ExerciseUsage.countAllUses`, Summe aller Module), höchstens 500. Je Sprache stehen Text und Herkunft nebeneinander mit:

- **Freigeben** (`POST …/{id}/descriptions/{de|en}/approve`): setzt den Prüfzeitpunkt.
- **Bearbeiten** (`PUT …/{id}/descriptions/{de|en}`): Herkunft `redaktion`, geprüft; schließt die Lücke, wenn beide Sprachen Text haben.
- **Verwerfen** (`POST …/discard`): Text leer, gilt als entschieden; im Client zeigt die Detailseite dann den Text der anderen Sprache bzw. keinen.

Alle Aktionen prüfen die Version, schreiben `AdminAuditService.record` und ändern die Bibliotheksversion, wirken also sofort auf allen Geräten. Sie setzen `curated_at` nicht: Die übrigen Felder folgen weiter der Datei. Ändert die Administration eine Beschreibung im Formular, gilt sie ebenfalls als `redaktion`.

### Hinweis in der Übungsdetailseite

Bis zur Prüfung zeigt die Detailseite unter dem Text „Automatisch übersetzt“ bzw. „Vom Trainer verfasst“ (`exercises.detail.descriptionNote`), abgeleitet aus Herkunft und Prüfkennzeichen im Spiegel.

## Folgen

- Die Texte entstehen einmal vor dem Start und liegen versioniert im Repository; ein neuer Lauf nach Änderung der Quelle oder des Prompts betrifft nur geänderte Übungen.
- Die Stichproben im PR brauchen einen echten Anbieter. Ohne Schlüssel in der Arbeitsumgebung enthält der PR die Schätzung; der Lauf selbst ist ein Schritt vor dem Start (Betriebshandbuch B5).
- Schätzung für den aktuellen Bestand: 1.437 offene Übungen, 2.037 Aufrufe, etwa 1,14 Mio. Eingabe- und 0,41 Mio. Ausgabetokens.

## Verworfene Alternativen

- **Lauf im Server zur Laufzeit:** Texte wären nicht im Repository, nicht durchsehbar und je Umgebung verschieden.
- **Texte aus wger unter CC-BY-SA übernehmen:** durch E-55 ausgeschlossen.
- **Prüfstatus der ganzen Übung (`reviewStatus`) nutzen:** Beschreibungen werden je Sprache geprüft und unabhängig von den übrigen Feldern.
