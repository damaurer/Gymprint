# ADR 0067: Import einer Gymprint-Sicherung mit Vorschau

- Status: angenommen
- Datum: 27.11.2026
- Aufgabe: #94 (Schritt 71 von 115), Epic Import, Export und LOCALlift-Umzug (#14)
- Anforderungen: FA-SET-07 · FA-RIVAL-10 · TNFA-05 · docs/02 §3.4, §3.9 · docs/03 A11 · docs/07 10.1
- Bezug: ADR 0023 (Synchronisation) · ADR 0027 (Datenauskunft und Kontolöschung) · ADR 0031 (eigene Übungen) · ADR 0040 (Kennzahlen, `WorkoutRecalculation`) · ADR 0062 (Homegyms)

## Kontext

Die Datenauskunft aus #52 (`gymprint-export`, Schema `docs/formate/gymprint-export.schema.json`) soll sich wieder einspielen lassen, etwa nach einem Kontowechsel. Jeder `UserDataContributor` hat seit #43 eine Methode `importData`; es fehlten der Weg für die Datei, die Vorschau, der Abgleich von IDs über Abschnitte hinweg und die Oberfläche. Zwei Fälle bestimmen den Entwurf: Die Datei wird in ein Konto eingespielt, dessen alte Daten es noch gibt (IDs gehören dann einer anderen Person), und dieselbe Datei wird zweimal eingespielt (es darf nichts doppelt entstehen).

## Entscheidung

### Endpunkte und Ablauf (Modul `importexport`)

- `POST /api/account/import/preview` und `POST /api/account/import`, beide mit der Datei als Rumpf (`application/json`) und `includeSettings` als Parameter. Die Datei geht zweimal hoch (Vorschau, dann Import), der Server hält zwischen den Aufrufen nichts. Ratenbegrenzung `account-import`, Größengrenze `gymprint.import.max-size` (50 MB, angekündigte Länge wird vorab geprüft, sonst beim Lesen; 413), höchstens `gymprint.import.max-records` Datensätze.
- Obwohl der Pfad unter `/api/account/**` liegt, verlangt der Import die Einwilligung in die Datenschutzhinweise (`WebConfiguration` registriert den `ConsentRequiredInterceptor` dafür eigens): Er schreibt Trainingsdaten.
- `UserDataImportService` schreibt die Datei begrenzt in eine temporäre Datei, liest die Kopfdaten (einfache Werte auf oberster Ebene) und wählt das erste passende `ImportFormat`. Für Gymprint ist das `GymprintExportFormat` (erkannt an `format`); der LOCALlift-Umzug (#95) ergänzt einen weiteren Adapter, der seine Datei auf dieselben Abschnitte abbildet.
- `GymprintExportFormat` liest gestreamt (Jackson). Ein Prüflauf prüft den Aufbau (Abschnitt → Typ → Liste von Objekten), zählt die Datensätze und merkt sich die Byte-Position jeder Liste; jeder Beitrag liest danach nur seine Listen. `schemaVersion` über der eigenen wird abgelehnt (`import-version-unsupported`), ältere heben `GymprintExportMigration`-Schritte je Datensatz an (noch keiner, Version 1 ist die erste). Unbekannte Abschnitte werden übergangen.
- Fehler als Problem Details: `import-file-invalid` (kein JSON, falscher Aufbau, Datensatz passt nicht zum Typ), `import-format-unknown`, `import-version-unsupported` (mit `supportedVersion`), `import-file-too-large` (413, mit `maxBytes`). Protokolliert werden nur Format, Modus und Mengen.

### Abweichung: kein JSON-Schema-Validator zur Laufzeit

Die Umsetzungsempfehlung nennt eine Prüfung gegen das JSON-Schema. Dafür bräuchte es eine neue Bibliothek, und das Schema beschreibt nur die Form. Stattdessen prüft der Prüflauf den Aufbau, und jeder Beitrag prüft die Felder mit denselben Regeln wie die Synchronisation (ungültige Datensätze zählen als Konflikt). Dass das Schema jeden Abschnitt beschreibt, prüft weiter `AccountExportIT`.

### Probelauf = zurückgerollter Import

`UserDataRegistry.importData(ownerId, readers, includeSection, mode)` führt alle Beiträge in Export-Reihenfolge in einer Transaktion aus. Die Vorschau (`ImportMode.PREVIEW`) läuft in einer eigenen Transaktion (`REQUIRES_NEW`), die am Ende zurückgerollt wird. Beiträge schreiben in beiden Modi gleich; nur teure Folgearbeiten (Neuberechnung der Bestwerte, Erinnerungsplan) lassen sie im Probelauf weg. So sieht die Vorschau dasselbe wie der Import: Ein Plan in der Datei, der auf eine eigene Übung aus derselben Datei verweist, zählt als „neu“ und nicht als ungültig. Seiteneffekte nach dem Commit (Push) entstehen im Probelauf nicht.

### IDs: übernehmen, ableiten, auflösen

- Gleiche ID bei der Person: „schon vorhanden“ bei gleichem Inhalt, sonst Konflikt; der vorhandene Stand bleibt immer. Einheiten vergleichen dabei Plan und Gym so, wie sie gespeichert würden (ein gelöschter Plan oder ein nicht lesbares Gym wird leer), damit ein zweiter Import sie nicht als abweichend meldet.
- Gehört die ID einer anderen Person (oder dem Grundbestand), wird sie nie übernommen. Der Ersatz ist aus Person und alter ID abgeleitet (`ImportIds.replacement`, UUID Version 3 über `gymprint/import/{Profil}/{ID}`). Ein zweiter Import derselben Datei findet diesen Ersatz und legt nichts doppelt an. Kind-IDs (Planübungen, Gruppen, Übungen und Sätze einer Einheit) werden ebenso abgeleitet; verglichen wird ohne IDs.
- `ImportIds` gilt für einen Lauf und wird über `UserDataReader.ids()` an alle Beiträge gereicht. Wer eine ID ersetzt oder eine Dublette wiederverwendet, meldet das dort; spätere Beiträge lösen ihre Verweise darüber auf: Homegyms (Gyms vor Übungen) für Vorlieben, Geräteeinstellungen und Einheiten, eigene Übungen für Pläne, Geräteeinstellungen und Einheiten, Pläne für Einheiten.
- Der Eigentümer kommt immer aus der Anmeldung.

### Was übernommen wird

- Eigene Übungen als eigene Übung (ein Vorschlag für alle wird nicht wiederholt). Hat die Person schon eine eigene Übung mit gleichem Namen (normalisiert wie die Suche, Dublettenprüfung aus #56), wird diese verwendet. Globale Übungen bleiben Verweise über ihre aus der Slug-ID abgeleitete UUID; zusammengeführte folgen ihrem Ziel (`ExerciseService.referenceable`).
- Pläne, Einheiten, Ernährung (Ziele, Tage, Einträge), Übungs- und Geräteeinstellungen, Gym-Vorlieben.
- Eigene Homegyms werden neu angelegt, wenn die Person keines mit dieser ID oder diesem Namen hat, samt ihren Geräten. Dafür exportiert der Abschnitt `gyms` jetzt auch `homegymEquipment` (Gerätedatensatz, Anzahl, Bereich, nur abweichende Gewichte). Gerätedatensätze werden über ihre ID wiederverwendet (zusammengeführt: das Ziel); fehlt einer, fällt nur dieses Gerät weg. Ein Import zählt nicht zum Tageslimit der Gym-Pflege, weil die Person nur eigene Daten zurückholt. Geräte eines schon vorhandenen Homegyms bleiben, wie sie sind.
- Einstellungen nur mit `includeSettings` und nur, wenn die Person noch keine hat.
- Nie: Profil, Einwilligungen (werden neu eingeholt), Einladungen, Teilen-Links und Mitnutzungen von Homegyms, Ausschlüsse, Push-Abonnements, Kontrahenten-Verbindungen (entstehen nur persönlich; eine Sicherung enthält sie nicht), das aktive Training und die gespeicherten Bestwerte und Wochenwerte (werden neu berechnet).

### Keine Seiteneffekte, Statistik aktuell

- Importierte Einheiten tragen die Herkunft `imported` (neue Spalte `workout_session.origin`, Changeset `workout-0008-session-origin`, sonst `recorded`; im Export als `origin`). Sie werden über `WorkoutSessionSyncHandler.persistImported` ohne Domänenereignis gespeichert, also ohne Kontrahenten-Mitteilung, Push oder stille Gerätebestätigung (FA-RIVAL-10). Der Kontrahenten-Modus (#115 ff.) zählt nur erfasste Einheiten.
- Bestleistungen je Einheit rechnet nicht jede Einheit einzeln gegen den ganzen Verlauf, sondern danach einmal `WorkoutRecalculation.recalculate` für alle; dort hängen sich Wochenwerte, Statistik und später die Kontrahenten ein (Entscheidung vom 26.11.2026). Die Neuberechnung lädt die Einheiten jetzt einzeln und löst sie danach aus dem Persistenzkontext, und sie setzt keinen Korrekturzeitpunkt mehr (die Person hat nichts geändert). Fünf Jahre mit drei Einheiten je Woche dauern im Test gut eine Minute.
- Alle Änderungen gehen über den `SyncChangeRecorder`; andere Geräte holen sie über die Änderungsfolge, das importierende Gerät gleicht danach sofort ab.

### Oberfläche

Einstellungen → App und Daten → „Daten importieren“ (`gp-import-settings`, Dienst `UserDataImportService` im Client): Datei wählen, Hochladen mit Fortschritt, Vorschau-Karte (übernommen, schon vorhanden, abweichend mit „dein Stand bleibt“, nicht übernommen: Kontrahenten-Verbindungen und Einwilligungen), Schalter „Einstellungen übernehmen“ (nur wenn die Datei welche enthält und die Person noch keine hat, `settingsApplicable`; der Probelauf nimmt die Einstellungen dafür immer mit, zählt sie aber nur auf Wunsch; sonst ein Hinweis, dass die eigenen bleiben), „Importieren“, danach eine Zusammenfassung. Ohne Verbindung sind Dateiwahl und Import gesperrt und nennen den Grund. Ist nichts Neues dabei, bleibt „Importieren“ gesperrt.

## Folgen

- #95 ergänzt nur ein `ImportFormat` für LOCALlift; Abgleich, Vorschau und Oberfläche bleiben (umgesetzt in ADR 0068).
- Erhöht ein Modul die Schemaversion, braucht es eine `GymprintExportMigration` von der alten Version.
- Neue Beiträge mit Verweisen auf IDs anderer Abschnitte lösen sie über `reader.ids()` auf und melden eigene Ersetzungen dort.
- Die Rundreise (Export, Import in ein leeres Konto, erneuter Export) ergibt dieselben Daten bis auf Zeitpunkt des Exports, Konto-Abschnitte, Herkunft der Einheit, IDs neu berechneter Bestwerte und Wochenwerte und die ID eines Homegyms, dessen alte ID am gelöschten Homegym bleibt (`ImportIT`).
