# ADR 0048: Trainingshistorie, Korrektur je Satz und Löschen

- Status: angenommen
- Datum: 27.11.2026
- Aufgabe: #75 (Schritt 52 von 115), Epic #10 Historie, Dashboard und Statistik
- Anforderungen: FA-HIST-01, FA-HIST-02, FA-HIST-03 · FR-25 · Abnahmekriterien 1 und 20 (Teil Historie)
- Bezug: docs/02 §3.4 (Historie), §3.6 (Abgeschlossene Einheiten) · docs/04 §5.8, §9 · ADR 0024 (lokale Datenhaltung) · ADR 0025 (Abgleich) · ADR 0038 (Training auf dem Server) · ADR 0040 (Kennzahlen)

## Kontext

Abgeschlossene Einheiten liegen lokal in der Tabelle `workout-session`, mit allen Übungen und Sätzen im Feld `exercises` (#65). Auf dem Server sind Übungen und Start unveränderlich; korrigiert wird je Satz über die Entität `logged-set` („neuester gewinnt“ je Feld) und an der Einheit über Ende, Bewertung, Notiz und Gym (#64). Der Server rechnet nach jeder Korrektur Kennzahlen und Bestleistungen neu und meldet `SessionCorrected` bzw. beim Löschen `SessionDeleted`. Die Historie muss offline lesen und korrigieren können; `LocalStore.write` kannte bisher nur Entitäten mit eigener lokaler Tabelle.

## Entscheidung

### Eingebettete Objekte in der lokalen Datenhaltung

- `NESTED_ENTITIES` (`core/offline/local-db.ts`) beschreibt Entitäten, die lokal in einem anderen Datensatz stecken. Einziger Eintrag: `logged-set` in `workout-session.exercises[].sets[]`, Gruppe beim Anlegen über `sessionExerciseId`.
- `LocalStore.write` mit `parentId` ändert für solche Entitäten den umgebenden Datensatz (Anlegen hängt an die Übung an, Ändern übernimmt die Felder, Löschen entfernt) und legt die Operation als eigene Entität in die Warteschlange, beides in einer Transaktion. Die Feld-Uhren des Datensatzes bleiben unverändert; `parentId` bleibt lokal und geht nicht an den Server. Kein `baseVersion` (keine Versionsprüfung).
- Vom Server berechnete Felder (`durationSeconds` … `personalRecords`) fallen bei einer solchen Änderung weg. Bis der Server neu gerechnet hat, rechnet das Gerät mit denselben Regeln (`metrics.ts`); so verschwindet eine durch die Korrektur entfallene Bestleistung sofort. Ein korrigiertes Ende erkennt `serverMetrics` an der noch offenen Feld-Uhr `endedAt`.
- Ein neues eingebettetes Objekt ohne eigene Reihenfolge (`order`, bei Sätzen `position`) kommt lokal hinter das letzte der Gruppe, sobald die Gruppe Positionen trägt; die Stelle vergibt weiter der Server und sie geht nicht mit hinaus.
- Kommt der Datensatz vom Server (Antwort, Änderungsfolge, Erstbefüllung), wendet `SyncService` noch nicht bestätigte eingebettete Operationen erneut an (`withNestedPending`), abgelehnte nicht. Ein korrigierter Satz springt dadurch nicht kurz auf den alten Wert zurück.
- Alternative verworfen: eine eigene lokale Tabelle `logged-set`. Sie hätte die Sätze doppelt gehalten (in der Einheit und einzeln) und jede Leseseite (Ergebnis, Vorbelegung, Statistik) hätte beide zusammenführen müssen.

### Historie

- `SessionHistory` (`core/history/session-history.ts`) liest alle Einheiten live (`records()`); Liste und Detail rechnen daraus mit `historyEntries`, `historyMonths` und `historyDetail` (Ergebnis wie nach dem Training plus alle Sätze, Status übersprungen/ersetzt/hinzugefügt).
- Liste: Monatsüberschriften (Ortszeit), je Einheit Tag, Wochentag, Planname, Dauer, je nach Inhalt Volumen, Arbeitszeit und Distanz (FR-25: Kraft und Ausdauer getrennt), Satzanzahl. Aufklappbare Vorschau der ersten zwei Übungen mit Sätzen (Artboard `Historie`). Seitenweises Nachladen zu je 30 Einträgen, automatisch wenn das Ende in Sicht kommt (IntersectionObserver), sonst über die Schaltfläche; keine virtualisierte Liste, weil Monatsüberschriften und aufgeklappte Einträge unterschiedlich hoch sind. Ab Stufe L Liste und Detail nebeneinander (`gp-list-detail`).
- Detail: Kennzahlen, neue Bestleistungen, je Übung die Sätze als Schaltflächen in der Darstellung der Erfassungsart („80 × 6“ bei Gewicht, sonst wie im Training, z. B. „1:30“, „32:10 · 5,2 km“), Zusammenfassung mit bestem Set, Bewertung und Notiz (nur lesend; bearbeitet werden sie im Ergebnis). Korrigieren über das Satz-Sheet des Trainings (`SetEditSheet`, jetzt auch mit `adding`), es geht nur, was sich geändert hat (`setPatch`). Neuer Satz vorbelegt mit dem letzten der Übung, Position vergibt der Server (nach dem letzten). Eine neue Intensität ohne bisherige Einheit geht mit `intensityUnit` (sonst lehnt der Server den Satz ab). „Ende korrigieren“ mit Vorschlag „Nach dem letzten Satz“ setzt `endCorrected`; das Feld ist minutengenau, steht dort die Minute des bisherigen Endes bzw. des letzten Satzes, gilt dieser Zeitpunkt sekundengenau. Löschen der Einheit mit Bestätigung.
- Ab Desktop (XL) Spalte „Fortschritt“ für die gewählte Übung als Platzhalter; Diagramme kommen mit #78, die Ansicht je Übung mit #79.
- Gym-Namen zeigt das Detail erst mit #80 ff.; bis dahin gibt es keine Gyms.
- Bis zum Dashboard (#76) führt ein Link auf der Startseite zur Historie.

## Folgen

- Weitere eingebettete Entitäten (z. B. Mahlzeiten in einem Tagesprotokoll) brauchen nur einen Eintrag in `NESTED_ENTITIES`.
- Server unverändert bis auf den nachgezogenen Prüf-Fix aus #64 (a429f93: neuer Satz nach der größten Position, `sessionExerciseId` zuerst), der im Stapel ab #65 gefehlt hatte.
- Statistik (#77) hängt sich an `SessionCorrected`/`SessionDeleted`, damit Wochenaggregate nach Korrekturen stimmen.
