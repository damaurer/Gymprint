# ADR 0032: Administration der Übungsbibliothek: Prüfliste, Pflege und Import neuer Fassungen

- Status: angenommen
- Datum: 26.11.2026
- Aufgabe: #57 (Schritt 34 von 115), Epic #7 Übungsbibliothek
- Anforderungen: FA-EXER-09 · FA-ADM-01 · Klärung #23 Punkt 7
- Bezug: docs/01 §4.7, §4.13 · docs/02 §3.4 (Admin), §3.10 · Benutzerhandbuch 12.1, 12.6 · ADR 0019 (Administrationsbereich), ADR 0029 (Grundbestand und Import), ADR 0031 (eigene Übungen)

## Kontext

Mitglieder schlagen eigene Übungen für alle vor (#56); bis zur Prüfung sind sie nutzbar, aber „ungeprüft“. Die Administration soll sie freigeben, korrigieren, mit einer vorhandenen Übung zusammenführen oder ablehnen, die Übungen für alle selbst pflegen und neue Fassungen der Übungsdatei mit Vorschau einspielen. Pläne (#59), Trainings und weitere Module verweisen später auf Übungen; Zusammenführen und Deaktivieren dürfen diese Verweise nie zerstören.

## Entscheidung

### Zwei Bereiche im Administrationsrahmen

- `review` (Prüfliste) und `exercises` (Übungsbibliothek) sind `AdminArea`-Beans im Modul `exercise` (`ExerciseAdminAreas`); `review` zählt offene Vorschläge für den Zähler in der Navigation. Das Modul `exercise` nutzt dafür `admin.service` (AdminArea, Protokoll); `admin` kennt `exercise` nicht (ADR 0019).
- Endpunkte unter `/api/admin/exercises/**` (`ExerciseAdminResource`), also nur `ROLE_ADMIN` und ohne Einwilligungsprüfung. Private Übungen sind auch für die Administration nicht erreichbar (404). Jede Änderung nennt den Stand (`version`); ein veralteter ergibt 409 `error.conflict`.
- Felder einer Änderung sind dieselben wie im Sync-Protokoll eigener Übungen (`ExerciseSyncHandler.FIELDS`) und laufen durch dieselbe Prüfung (`ExerciseSyncHandler.set`, `missingRequiredFields`). Ein zweiter Satz Prüfregeln wäre früher oder später auseinandergelaufen.

### Prüfliste

- Einträge: Übungen für alle mit Prüfstatus `unreviewed`, deren Herkunft nicht der Grundbestand ist (Mitglieder, später Agent). Die 1.387 ungeprüften Übungen des Grundbestands gehören nicht dazu; sie prüft die Administration über den Bereich Übungsbibliothek oder eine neue Fassung der Datei.
- Reihenfolge: häufig verwendete zuerst, sonst neueste zuerst. Die Zahl liefert die neue Methode `ExerciseUsage.countUses(exerciseId)` (über alle Personen, nur als Zahl, Standard 0); #104 nutzt dieselbe Logik. Je Eintrag bis zu drei ähnliche Übungen für alle (`strict_word_similarity` wie in ADR 0031) als Hinweis „ähnelt …“ und als Vorbelegung der Suche beim Zusammenführen.
- Neue Spalte `proposed_at` (Zeitpunkt des Vorschlags) für das Alter; bestehende Vorschläge bekommen `updated_at`. Der Filter nach Art (zunächst nur Übungen; später Geräte, Gym-Meldungen, Herstellerzuordnungen) und nach Alter („älter als ein Tag, eine Woche, ein Monat“, um Liegengebliebenes zu finden) läuft im Client, weil die Liste klein bleibt (höchstens 500 Einträge).
- Wer vorgeschlagen hat, steht nie in der Antwort; `memberOwned` sagt nur, ob es die Person noch gibt (davon hängt ab, was Ablehnen bewirkt).

### Aktionen

- **Freigeben:** Prüfstatus `reviewed`.
- **Korrigieren:** Felder ändern und in derselben Anfrage freigeben (`approve`). Gehört die Übung noch einer Person, bekommen ihre Geräte die Änderung über `SyncChangeRecorder`; die Zeitstempel je Feld werden auf die Korrektur gesetzt, damit sie nach einer späteren Ablehnung als die neueren Werte gelten.
- **Ablehnen:** Mit Ersteller wird die Übung wieder `private` mit Prüfstatus `rejected`: für alle anderen unsichtbar (Suche, Detail, Gesamtabzug), für den Ersteller eine eigene Übung, die er wieder ändern und löschen, aber nicht erneut vorschlagen kann (409 `error.exercise.rejected`). Ohne Ersteller (Konto gelöscht) bleibt sie öffentlich, aber deaktiviert, weil Pläne anderer sie noch nutzen können.
- **Zusammenführen** mit einer auswählbaren Übung für alle: In einer Transaktion hängen alle `ExerciseMergeParticipant` ihre Verweise um, ältere Zusammenführungen in die Quelle zeigen danach direkt auf das Ziel (`repointMerged`), die Quelle bekommt `merged` und `mergedIntoId`. Scheitert ein Teilnehmer, bleibt alles beim Alten. Die Quelle bleibt im Gesamtabzug und im Detail lesbar (FA-EXER-09); der Client folgt `mergedIntoId` über `resolveMergedId` (Detail verlinkt das Ziel, Pläne ab #59 ersetzen die alte ID damit beim nächsten Abgleich). Ein Ziel, das selbst zusammengeführt, deaktiviert oder abgelehnt ist, lehnt der Server ab (409 `error.exercise.mergeTarget`).
- **Pflege:** Übungen für alle anlegen (Herkunft Grundbestand, geprüft, Quelle und Lizenz `gymprint`, zufällige UUID und Slug `ex-<uuid>`, damit nie eine künftige Übung der Datei kollidiert), ändern, deaktivieren und wieder aktivieren. Gelöscht wird nie; deaktivierte sind nicht mehr auswählbar, bleiben aber in Plänen und Historie lesbar.
- Alle Änderungen erhöhen über die Trigger aus ADR 0029 die Bibliotheksversion; ein eigener Zähler im Dienst ist nicht nötig.

### Korrekturen überstehen den Dateiimport

- Neue Spalte `curated_at`: gesetzt, wenn die Administration eine Übung des Grundbestands anlegt, ändert, deaktiviert oder wieder aktiviert. Der Abgleich (`ExerciseLibraryImporter`) lässt solche Übungen vollständig unverändert und deaktiviert sie auch nicht, wenn sie in der Datei fehlen; weicht die Datei ab, zählt er sie als „behalten“ (`kept`). Eine feinere Lösung je Feld wäre möglich, hätte aber eine zweite Uhr neben dem Dateiinhalt verlangt; die ganze Übung zu behalten ist leichter zu erklären.
- Weil der Liquibase-Import (`exercise-0003`) beim ersten Start vor `exercise-0005` läuft, liest der Importer die Spalte über `to_jsonb(e) ->> 'curated_at'`; so funktioniert er mit und ohne sie.

### Import neuer Fassungen über die Oberfläche

- Upload als JSON-Text (`POST /api/admin/exercises/imports`, höchstens 10 MB). Prüfung gegen den Aufbau mit `ExerciseLibraryFile`; beschrieben ist er im neuen Schema `docs/formate/uebungen-grundbestand.schema.json`. Eine Bibliothek zur Prüfung gegen JSON-Schema (mit eigener Lieferkette) haben wir nicht aufgenommen; `ExerciseLibraryFileTest` hält die Werte im Schema mit den Enums gleich. Eine ungültige Datei ergibt 400 `error.exercise.importInvalid`, das Protokoll nennt nur die Art des Fehlers.
- **Vorschau = Probelauf.** Der Dienst führt denselben Abgleich in einer eigenen Transaktion aus und rollt sie zurück. Die Zahlen (neu, geändert, deaktiviert, behalten, unverändert) und bis zu 50 Beispiele je Art sind damit genau die des Imports; eine getrennte Vergleichslogik hätte abweichen können.
- Die Datei liegt mit Prüfsumme und Zahlen in `exercise_import` (Status `previewed`, `executed`, `discarded`), bis sie ausgeführt oder verworfen ist; danach bleibt nur das Protokoll (Fassung, wer, wann, Vorschau und Ergebnis).
- **Ausführen** sperrt `exercise_library` (Imports laufen nacheinander), gleicht erneut ab und vergleicht mit der Vorschau. Weichen die Zahlen ab, weil sich die Bibliothek seither geändert hat, rollt der Dienst zurück (409 `error.exercise.importOutdated`); die Person lädt die Datei neu hoch. So stimmen die Zahlen der Vorschau immer mit dem Ergebnis überein.
- Eine ältere Fassung als die aktuelle zeigt die Vorschau als Warnung (`olderThanCurrent`), verbietet sie aber nicht. Die Datei in `docs/daten/` bleibt die Quelle: Wer über die Oberfläche importiert, legt dieselbe Fassung ins Repository, sonst gleicht der nächste Start mit einer geänderten Datei im Klassenpfad wieder ab.

### Protokoll der Administration

- Neue Tabelle `admin_audit_event` im Modul `admin` (`AdminAuditService.record`, Transaktion `MANDATORY`): Profil-ID der handelnden Person, Aktion (`exercise.approve`, `exercise.merge`, `exercise.import` …), Objekt und eine kurze Angabe mit Verweisen und Zählungen. Nie Inhalte oder personenbezogene Trainingsdaten (TNFA-05). Scheitert die Aktion, gibt es auch keinen Eintrag.
- `actor_id` ohne Fremdschlüssel, damit das Protokoll eine Kontolöschung übersteht; die Profil-ID ist pseudonym. Lesen über `GET /api/admin/audit` (neueste zuerst, optional je Objekt). Weitere Admin-Aufgaben (#58 ff.) protokollieren über denselben Dienst.

### Client

- `/admin/review` (`AdminReview`): Karten je Eintrag mit Name, Kennzeichen, Art und Zeitpunkt, Vorschlag (Muskelgruppen, Equipment, Kategorie), Begründung (Verwendung, „ähnelt …“) und den Aktionen Freigeben, Korrigieren (`ExerciseEditSheet`), Zusammenführen (`MergeSheet` mit Suche im Spiegel, danach Rückfrage) und Verwerfen (Rückfrage, Text je nach `memberOwned`).
- `/admin/exercises` (`AdminExercises`): Suche über den Spiegel (er enthält auch deaktivierte und zusammengeführte Übungen für alle), Filter nach Status, Tabelle mit Detail, Neue Übung, Ändern, Deaktivieren mit Rückfrage; darunter Upload, Vorschau mit Zahlen und Beispielen, Ausführen mit Rückfrage, Verwerfen, Protokoll der Imports.
- Nach jeder Änderung gleicht die Seite den Spiegel ab (`ExerciseLibraryService.refresh({ force: true })`), damit Liste und Detail den neuen Stand zeigen; alle übrigen Geräte bekommen ihn über die neue Bibliotheksversion.

## Folgen

- #59 (Pläne), #62 (Training) und weitere Module implementieren `ExerciseMergeParticipant` (Verweise umhängen und über `SyncChangeRecorder` melden), `ExerciseUsage.countUses` und nutzen `resolveMergedId` im Client.
- #102 bringt Übungen des Agenten in dieselbe Prüfliste (Herkunft `agent`, „Neue Übung vom Trainer“); die Quellenlinks ergänzt der Eintrag dann.
- Geräte, Gym-Meldungen und Herstellerzuordnungen (#80 ff., #131) erscheinen als weitere Arten in der Prüfliste; dafür wird die Antwort um Einträge anderer Module erweitert.
- Admin-Aufgaben protokollieren ab jetzt über `AdminAuditService`.
