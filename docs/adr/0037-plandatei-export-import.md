# ADR 0037: Plandatei exportieren und importieren (mit Share Target)

- Status: angenommen
- Datum: 26.11.2026
- Aufgabe: #63 (Schritt 40 von 115), Epic #8 Trainingspläne und Konfigurator
- Anforderungen: FA-PLAN-09 · FA-PLAN-10 · FA-PLAN-11 · TNFA-05
- Bezug: docs/01 §4.3 · docs/02 §3.9, §4.4 · ADR 0013 (Service Worker) · ADR 0024 (lokale Datenbank) · ADR 0031 (eigene Übungen) · ADR 0033 (Trainingspläne) · ADR 0036 (Plan teilen per Link)

## Kontext

Ein Plan soll sich als Datei weitergeben lassen, auch ohne Verbindung und ohne Server. Plandateien aus LOCALlift (`localift-plan`, Version 1) sollen beim Import verstanden werden. Auf dem Smartphone soll „Teilen → Gymprint“ mit einer Plandatei direkt den Import öffnen; in LOCALlift war das Share Target nur im Manifest deklariert.

## Entscheidung

### Format `gymprint-plan`, Version 1

- Schema `docs/formate/gymprint-plan.schema.json`; `PlanFileSchemaTest` prüft, dass es genau die Werte der Server-Enums nennt. Aufbau wie LOCALlift: `type`, `version`, `exportedAt`, `plan` (Name, Beschreibung, Tags, Planübungen) und `exercises` (Definitionen eigener Übungen).
- Planübungen verweisen per Slug-ID auf ihre Übung. Globale Übungen stehen nur so in der Datei; eigene Übungen bringen ihre Definition mit (beide Namen, Beschreibungen, Zuordnungen, Erfassungsarten).
- Die Datei enthält keine UUIDs: Planübungen bekommen beim Import neue, Gruppen heißen in der Datei `g1`, `g2`, … Keine Angaben zur Person, keine Herkunft.
- Dateiname `<planname>.gymprint.json`. Die Endung `.json` am Ende sorgt dafür, dass Android und iOS die Datei als `application/json` erkennen; nur dann bietet das Teilen-Menü Gymprint zuverlässig an. Der Import nimmt außerdem `.gymprint`, `.localift` und `.json`.

### Lesen: ganz oder gar nicht

- `parsePlanFile` prüft die ganze Datei, bevor etwas geschrieben wird: Format und Version, Pflichtfelder, Grenzen (100/2000 Zeichen, 50 Übungen, 30 Sätze, Wertebereiche wie der Konfigurator), bekannte Erfassungsarten, Gruppen hintereinander mit gleicher Art und gleichen Parametern. Jede Abweichung ergibt einen `PlanFileError` mit einem Code, zu dem der Dialog eine verständliche Meldung zeigt. Unbekannte Tags (LOCALlift kannte freie Tags) fallen weg.
- Höchstens 1 MB; größer ist keine Plandatei.

### Abgleich der Übungen (trockener Lauf)

`resolveImport` arbeitet nur mit den lokalen Tabellen (Spiegel und eigene Übungen), also offline, nach denselben Regeln wie die Übernahme geteilter Pläne (`ExerciseService.adoptShared`, ADR 0036) und später der Backup-Import (#95):

1. Slug-ID einer globalen Übung: die Übung mit dieser Slug-ID, zusammengeführte zeigen auf ihr Ziel. Fehlt sie, scheitert der Import (`unknownExercise`); ist auf dem Gerät noch nie eine Bibliothek gespiegelt worden, heißt die Meldung `libraryMissing`.
2. Eigene Übung des Absenders: gleiche Slug-ID (eigene Datei oder inzwischen für alle vorgeschlagen), sonst gleicher deutscher oder englischer Name (normalisiert wie die Suche; eigene vor Übungen für alle), sonst eine neue eigene Übung.
3. LOCALlift: die LOCALlift-ID als Slug-ID (die Grundbestands-IDs aus LOCALlift sind gleich geblieben) oder als `sourceRef` der Quelle `locallift`, sonst gleicher Name oder Alias, sonst eine neue eigene Übung. Muskelgruppen werden abgebildet (chest → chest, back → lats, shoulders → side_delts, abs → core, legs → quads, auch deutsche Bezeichnungen), Kategorie und Bewegungsmuster aus der ersten Muskelgruppe abgeleitet. Sätze werden zu Wiederholungen (mit Gewicht bzw. Körpergewicht, je nach zugeordneter Übung), Pfund in kg mit einer Nachkommastelle.

Der Dialog zeigt Planname, Anzahl Übungen, die neu anzulegenden eigenen Übungen, die vorhandenen Übungen, denen etwas zugeordnet wurde (vermiedene Dubletten), und einen Hinweis, wenn es schon einen Plan mit diesem Namen gibt. Ein zweiter Import derselben Datei legt keine zweite eigene Übung an.

### Schreiben

- Neue eigene Übungen und der Plan (Herkunft `imported`, FA-PLAN-11) entstehen in einer IndexedDB-Transaktion über `LocalStore.writeAll`: alle Objekte und ihre Operationen oder nichts. In der Warteschlange stehen die Übungen vor dem Plan, damit der Server sie beim Abgleich schon kennt.
- Der Server braucht nichts Neues: Er nimmt Plan und Übungen über die bestehenden `SyncHandler` an und prüft sie dort.

### Export

- `PlanMenue` → „Als Datei exportieren“. Kann das Gerät Dateien teilen (`navigator.canShare({ files })`), öffnet sich das Teilen-Menü, sonst lädt der Browser die Datei herunter.

### Import-Dialog

- `Plaene` bekommt „Importieren“ (Dateiauswahl, auch im leeren Zustand). Der Dialog (`PlanImportSheet`) zeigt die Vorschau und schließt mit der ID des neuen Plans. Die Liste öffnet den Plan erst, wenn das Sheet seinen Historieneintrag zurückgenommen hat (`BackStackService.settled`, jetzt öffentlich) und der Router das popstate verarbeitet hat; sonst nähme das verspätete `history.back()` die Navigation wieder zurück.

### Share Target

- Manifest: `share_target` mit `POST /share-target`, `multipart/form-data`, Feld `file` (`application/json`, `.gymprint`, `.localift`, `.json`).
- Der Service Worker nimmt den POST an, legt die Datei im eigenen Cache `gp-share-target` ab (Name im Kopf `X-Gp-File-Name`) und antwortet mit 303 auf `/plans?import=shared`. Die Planliste entfernt den Parameter, liest und leert den Cache (`PlanFileService.takeSharedFile`) und öffnet den Import-Dialog. Die Datei verlässt das Gerät nicht.
- Ohne Service Worker (erster Start, gelöschte Website-Daten) landet der POST beim Server. `SpaWebFilter` liest den Rumpf nicht und leitet ebenfalls mit 303 auf `/plans?import=shared`; der Dialog meldet dann, dass keine Datei ankam. Dafür ist nur `POST /share-target` von der CSRF-Prüfung ausgenommen, weil das System das Formular ohne Token schickt; der Pfad ändert nichts.

## Konsequenzen

- Der Backup-Import (#95) übernimmt die Abgleichsregeln (LOCALlift-ID, Name, neue eigene Übung) und die Abbildung der Muskelgruppen.
- Eine LOCALlift-Übung mit gleichem Namen wie eine Übung für alle wird dieser zugeordnet, auch wenn sie in LOCALlift eine eigene war. Das vermeidet Dubletten; die Vorschau zeigt die Zuordnung vor dem Import.
- iOS kennt kein Share Target für PWAs; dort bleibt „Importieren“ über die Dateiauswahl.
- Verworfen: Import über den Server. Er ginge nicht offline und brächte Trainingsinhalte ohne Not auf den Server.
- Verworfen: UUIDs in der Datei, um einen erneuten Import zu erkennen. Ein importierter Plan ist eine unabhängige Kopie (wie Duplizieren); Dubletten bei Übungen verhindert der Namensabgleich.
