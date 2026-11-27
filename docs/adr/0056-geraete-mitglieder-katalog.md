# ADR 0056: Geräte und Mitglieder-Gerätekatalog

- Status: angenommen
- Datum: 27.11.2026
- Aufgabe: #83 (Schritt 60 von 115), Epic #11 Gyms und Geräte
- Anforderungen: FA-GYM-03, FA-GYM-04, FA-GYM-07, FA-GYM-08, FA-GYM-31, FA-GYM-32, FA-GYM-33 · FA-HERST-06, FA-HERST-07 · FA-EXER-10 · FR-19, FR-20 · E-16
- Bezug: docs/02 §3.3 (EquipmentType bis GymChangeLog), §3.4 (Gym-Pflege), §3.7.10, §3.7.11 · ADR 0053 (Gyms als gemeinsame Daten) · ADR 0031 (eigene Übungen)

## Kontext

Im MVP gibt es keinen vorbefüllten Gerätekatalog (E-16): Wer ein Gerät als Erster erfasst, legt einen gemeinsamen Gerätedatensatz mit seinen Übungen an, alle anderen wählen ihn aus der Gerätesuche. Herstellerdaten kommen in Ausbaustufe 2 dazu, ohne Umbau. Gyms sind gemeinsame Daten mit Lese- und Schreibregeln aus ADR 0053.

## Entscheidung

- **Modell (Modul `gym`, Liquibase `gym-0006-equipment`):**
  - `equipment_type`: feste Auswahlliste mit fünf Einträgen (`eq-free-weight`, `eq-machine`, `eq-cable`, `eq-cardio`, `eq-other`). Die Zuordnung Art → Equipment-Werte der Übungsbibliothek ist die Konstante `EquipmentType.libraryEquipment()`; der Client bekommt sie über `GET /api/equipment-types` und sortiert damit die Übungsauswahl vor (FA-GYM-33, #84).
  - `equipment_model` (Gerätedatensatz): Bezeichnung, Art, Hersteller- und Modelltext frei, Gewichtsart (`plates`, `stack`, `set`, `bodyweight`), Gewicht minimal, maximal, Schrittweite, Status, Herkunft (`member`), Prüfstatus (`unreviewed` bis #90), `created_by` nur intern. Dazu `equipment_model_adjustment` (verstellbare Punkte, Stufen als Text) und `equipment_model_exercise` (Übung, Herkunft `member`). Ausbaustufe 2 ergänzt `manufacturer_id`, `external_id`, Artikelnummer und die Herstellertabellen als neue Spalten und Tabellen.
  - `gym_equipment`: Gym, Datensatz, Anzahl, Bereich, wirksame Gewichtswerte mit Kennzeichen `*_custom` je Wert, wirksamer Status (`available`, `defective`, `removed`), Statusänderung, zuletzt bestätigt. Ein Gerät verweist im MVP immer auf einen Datensatz.
  - `equipment_confirmation`, `equipment_status_report`, `gym_change_log`, `catalog_review_item`: Personenbezug nur intern (`confirmed_by`, `reported_by`, `changed_by`), bei der Kontolöschung geleert.
- **Werte am Gerät (FR-19):** Die Gewichtswerte stehen wirksam am Gym-Gerät. Ein Wert ohne Kennzeichen „abweichend“ übernimmt jede Änderung am Datensatz (Sammel-Update in `EquipmentStore.propagate`), ein abweichender bleibt. Setzt jemand einen Wert am Gym-Gerät, wird er abweichend; `null` heißt „wieder wie der Datensatz“. So wirkt die Herstellerabfrage in Ausbaustufe 2 auf demselben Weg.
- **Erfassen und Ergänzen:** `POST /api/equipment-models` verlangt Bezeichnung und Art; ohne Übung trägt der Datensatz `exercisesMissing` und zählt nicht für die Ausführbarkeit (#85 rechnet sie). `PATCH /api/equipment-models/{id}` ändert die angegebenen Felder für alle und fügt Übungen hinzu (`POST …/exercises` ebenso); entfernen dürfen Übungen nur Administratoren (#90). Bodies sind JSON-Objekte, weil „Feld fehlt“ und „Feld leer“ verschieden sind; `EquipmentInput` liest sie für REST und Warteschlange gleich.
- **Eigene Übungen (FA-EXER-10):** Wird eine eigene Übung einem Gerät zugeordnet, schlägt `ExerciseService.shareForEquipment` sie ohne Rückfrage nach ähnlichen Übungen für alle vor (öffentlich, ungeprüft, Prüfliste aus #57); die Antwort nennt sie in `proposedExerciseIds`. Abgelehnte eigene Übungen ergeben 409 `error.equipment.exerciseRejected`, fremde oder unbekannte 400 `error.equipment.exerciseUnavailable`. Zusammengeführte Übungen liefern ihr Ziel.
- **Gerätesuche:** Trigramme über Bezeichnung, Hersteller- und Modelltext (`GymSearchText`, jedes Wort ungefähr oder als Teilwort). Rangfolge: Datensätze aus Gyms desselben Anbieters wie `gymId`, dann Verbreitung (Zahl der Gyms ohne entfernte Geräte), dann Ähnlichkeit. Treffer und Detail haben dieselbe Form, damit die Auswahl alles übernehmen kann.
- **Dubletten unter Datensätzen:** Ähnliche Bezeichnung (ab 0,6), gleiche Art und gleicher Herstellertext ergeben einen Prüfpunkt `member-duplicate` in `catalog_review_item`; das Anlegen wird nicht verhindert, weil die Gerätesuche im Client vorher läuft.
- **Bestand und Pflege:** `GET /api/gyms/{id}/equipment` gruppiert nach Bereich (ohne Bereich zuletzt). Übernehmen (`POST`), Ändern (`PATCH /api/gym-equipment/{id}`) und Bestätigen gelten als Bestätigung (FR-20). „Entfernen“ nimmt ein ungeprüftes Gerät (noch nie bestätigt, etwa aus einer Kopie) sofort für alle heraus; ein bestätigtes wird als „nicht mehr da“ gemeldet. So kann niemand allein einen geprüften Bestand leeren, das Einrichten nach einer Kopie bleibt aber schnell. „Defekt“ und „nicht mehr da“ gelten für die meldende Person sofort (ihr Stand zeigt `ownReport`, die Änderung geht nur in ihre Änderungsfolge); für alle wirken sie mit #87. „Wieder verfügbar“ wirkt sofort für alle und schließt offene Meldungen.
- **Sammelpflege:** `POST /api/gyms/{id}/equipment/batch` mit höchstens 100 Einträgen (`action`: `adopt`, `update`, `confirm`, `remove`, `report`). Jeder Eintrag läuft in einer eigenen Transaktion und zählt einzeln für das Tageslimit; die Antwort nennt je Eintrag `applied` mit Stand oder `failed` mit `errorKey`.
- **Kopie (FA-GYM-07):** `POST /api/gyms/{id}/copy-from/{sourceId}` nur in ein Gym ohne Geräte (sonst 409 `error.equipment.gymNotEmpty`), übernimmt Anzahl, Bereich und Werte samt Kennzeichen; alles „ungeprüft“. Die Kopie zählt als eine Änderung für das Tageslimit, schreibt aber je Gerät einen Verlaufseintrag (für Rückgängig in #88).
- **Schreibschutz und Verlauf:** Jede Schreiboperation läuft über `GymWriteGuard` (auch Erfassen und Ergänzen von Datensätzen) und `GymChangeService.record` (Art, alte und neue Werte der geänderten Felder als `jsonb`, Person intern). Seit #83 schreibt auch das Anlegen eines Gyms einen Eintrag. Gesperrte und zusammengeführte Gyms bekommen keine Geräteänderungen (409 `error.gym.notActive`).
- **Synchronisation:** `gym-equipment` ist gemeinsame Daten im Bereich `gym:<id>` (`ConflictRule.COMMUNITY`, nur `op: community`, `patch` wie ein Eintrag der Sammelpflege, ID = Gerät). Der Stand enthält die Angaben des Datensatzes (Bezeichnung, Art, Übungen, verstellbare Punkte), damit das Gerät offline alles hat; jede Änderung am Datensatz erhöht deshalb die Version aller seiner Gym-Geräte und meldet sie in ihren Bereichen. `equipment-model` nimmt Erfassen (vom Gerät vergebene ID) und Ergänzen als `op: community` an, hat aber keinen eigenen Spiegel (Erstbefüllung leer). Der Client spiegelt beides ab #84; bis dahin überspringt er die unbekannten Tabellen.
- **Erweiterungspunkte:** `EquipmentExerciseUsage` meldet Übungen an Datensätzen als verwendet (Bereich `gyms`, Löschschutz und Reihenfolge der Prüfliste) und hängt sie beim Zusammenführen um (Doppelte fallen weg).
- **Datenvertrag:** Abschnitt `gyms` bekommt `createdEquipmentModel` (Auskunft, kein Import). Kontolöschung leert alle internen Personenbezüge der Geräte (`EquipmentStore.anonymize`).

## Folgen

- #84 (Client): Spiegel `gym-equipment`, Reihenfolge `gym` vor `equipment-model` vor `gym-equipment` in `ENTITY_DEPENDENCIES`, Vorsortierung über `GET /api/equipment-types`, Hinweis auf `proposedExerciseIds`, „Als Kopie starten“ ruft `copy-from` auf.
- #85 rechnet die Ausführbarkeit nur aus Datensätzen mit Übungen und Geräten mit wirksamem Status `available`.
- #87 macht Meldungen nach zweiter Bestätigung oder 48 Stunden wirksam (`equipment_status_report.effective_at`, `confirmations`, `disputed`).
- #88 zeigt `gym_change_log` an und macht Änderungen rückgängig (`undone_by`).
- #90 bearbeitet `catalog_review_item` und die Prüfung der Datensätze; Übungen aus Datensätzen entfernen nur Administratoren.
