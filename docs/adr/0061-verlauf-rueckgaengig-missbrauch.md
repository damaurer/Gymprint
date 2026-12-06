# ADR 0061: Änderungsverlauf, Rückgängig und Missbrauchsschutz

- Status: angenommen
- Datum: 27.11.2026
- Teilweise abgelöst durch: ADR 0115 (eine geänderte Adresse geokodiert nicht mehr; Koordinaten bleiben, wie sie sind)
- Aufgabe: #88 (Schritt 65 von 115), Epic #11 Gyms und Geräte
- Anforderungen: FA-GYM-14, FA-GYM-15 · E-19, E-59 (keine Person nach außen) · docs/02 §3.7.11 · docs/03 (Metriken)
- Bezug: ADR 0053/0055 (Gyms) · ADR 0056/0057 (Geräte, `GymChangeService.record`) · ADR 0058 (Ausführbarkeit) · ADR 0060 (Meldungen) · ADR 0027 (Kontolöschung) · ADR 0023/0025 (Synchronisation)

## Kontext

Seit #84 schreibt jede Änderung an Gym, Gerät, Datensatz oder Anpassung einen Eintrag in `gym_change_log` mit altem und neuem Wert. Mit #88 kommen Lesen, Rückgängig, Melden und eine Auffälligkeitserkennung dazu. Gyms sind gemeinsame Daten, deshalb gilt: Wer etwas geändert hat, sieht niemand außer der Administration. ADR 0053/0055 haben außerdem das Ändern der Stammdaten auf #88 verschoben.

## Entscheidung

- **Lesen:** `GET /api/gyms/{id}/changes` liefert Einträge neueste zuerst, seitenweise über `before` (Marke `<Mikrosekunden>_<id>`) und `size` (Vorgabe 50, höchstens 100), optional nach Gerät `equipmentId`. Ein Eintrag (`GymChangeDto`) trägt Art, alten und neuen Wert, Zeitpunkt, den aktuellen Gerätenamen, `undone`, `revertsId` und `revertible`. Er trägt nie eine Person. Lesbar ist der Verlauf für alle, die das Gym lesen dürfen (`GymAccessPolicy`, sonst 404).
- **Keine Person nach außen:** Die Architekturregel `GYM_DTOS_HAVE_NO_PERSON` verbietet in allen Records unter `app.gymprint.gym` Felder wie `changedBy`, `reportedBy`, `createdBy` oder `ownerId`. `changed_by` und `reported_by` bleiben intern für Tageslimit, Ausschluss und Auffälligkeiten. Bei der Kontolöschung leert `GymChangeStore.anonymize` die Person in Verlauf, Meldungen und Prüfpunkten.
- **Spiegel:** Einträge sind eine eigene Entität `gym-change` (Version, `recordScoped` im Bereich des Gyms). Gespiegelte Gyms bekommen sie über die Bereichsänderungen, die Erstbefüllung holt die 200 neuesten je Gym. Für andere Gyms lädt der Bildschirm die Seiten in die lokale Tabelle (Schema 14). Damit ist der Verlauf offline lesbar.
- **Rückgängig:** `POST /api/gym-changes/{id}/revert` bzw. die Warteschlange (`gym-change`, `op: COMMUNITY`, `action: revert`). Rückgängig sind Stammdaten, Gerät hinzugefügt, geändert, entfernt, wieder da und Anpassungen. Nicht rückgängig sind das Anlegen des Gyms, Statusmeldungen (sie folgen ADR 0060) und Änderungen am Gerätedatensatz ohne Gym (Moderation #90). Rückgängig schreibt einen neuen Eintrag mit `reverts_id` und markiert den alten als `undone`; der neue ist selbst wieder rückgängig zu machen. Jedes Mitglied darf rückgängig machen, auch die Person, die geändert hat. Rückgängig zählt wie jede Änderung gegen das Tageslimit und prüft den Ausschluss (`GymWriteGuard`).
- **Konflikt:** Hat sich derselbe Gegenstand seither erneut geändert (dasselbe Gerät, die Stammdaten oder die Anpassung derselben Übung) und weicht der aktuelle Wert vom neuen Wert des Eintrags ab, antwortet der Server mit 409 `gym-change-conflict` (REST) bzw. `CONFLICT` mit dem aktuellen Stand und `later` (Warteschlange). „Trotzdem rückgängig“ sendet `force: true`. Der Client fragt schon vor dem Senden, wenn er spätere Einträge kennt. Ein schon zurückgenommener Eintrag in der Warteschlange gilt als angewendet.
- **Stammdaten ändern:** `PATCH /api/gyms/{id}` bzw. `gym` mit `action: update` in der Warteschlange für Name, Adresse, Postleitzahl, Ort und Anbieter (`GymService.MASTER_FIELDS`). Eine geänderte Adresse geokodiert neu, außer die Koordinaten stammen vom Gerät. Das Land ändert nur die Moderation.
- **Melden (FA-GYM-15):** `POST /api/gyms/{id}/abuse-reports` mit `reason` (`wrong_data`, `vandalism`, `not_existing`, `duplicate`, `other`), optional `text` (bis 1000 Zeichen) und `changeId`. Gespeichert als `gym_abuse_report` (offen bzw. erledigt durch #90). Je Person und Ziel gibt es höchstens eine offene Meldung. Melden geht nur online, zählt nicht gegen das Tageslimit und hat eine eigene Grenze `gym-abuse-reports` (20 je Stunde). Die Meldung gehört zur Datenauskunft der Person (`gymAbuseReport`).
- **Auffälligkeiten beim Schreiben (`GymAnomalies`):** Ein Treffer legt einen Prüfpunkt `gym_review_item` an, je Art und Ziel höchstens einen offenen. Arten: `many_removals` (eine Person entfernt mindestens 10 Geräte in 1 h), `many_defects` (10 Defekt- oder Entfernt-Meldungen in 1 h), `bulk_change` (Änderungen an mindestens der Hälfte der Geräte eines Gyms mit mindestens 10 Geräten innerhalb von 24 h, Anlegen und Kopie zählen nicht) und `flip_flop` (derselbe Wert springt innerhalb von 7 Tagen mindestens dreimal auf einen früheren Stand). Die Schwellen stehen unter `gymprint.gym.anomalies`.
- **Metriken ohne Personenbezug:** `gymprint.gym.changes` (`type`: `change`, `revert`), `gymprint.gym.anomalies` (`kind`) mit Messwert `gymprint.gym.anomalies.open`, `gymprint.gym.abuse-reports` (`reason`) mit `gymprint.gym.abuse-reports.open` und `.overdue` (offen seit mehr als 7 Tagen).
- **Oberfläche:** Bildschirm `GymVerlauf` (`/gyms/:id/history`) gruppiert nach Tag, mit Filter nach Gerät, „von einem Mitglied“, „Rückgängig“ und „Melden“ je Zeile. Auf dem Desktop (ab 1200 px) steht er als dritte Spalte der Gym-Seite, sonst führt „Verlauf“ im Menü der Kopfzeile dorthin. Das Menü enthält außerdem „Angaben ändern“ (`GymMasterSheet`) und „Melden“ (`AbuseReportSheet`). Im Client gehen Verlauf, Rückgängig, Stammdaten und Melden nur über `GymHistoryStore` (`core/gyms/gym-history.service.ts`), Regeln über `core/gyms/gym-history.ts`.

## Folgen

- Prüfpunkte und Missbrauchsmeldungen bearbeitet erst die Moderation (#90). Bis dahin sind sie nur über die Messwerte sichtbar.
- Rückgängig an einem Gerät rechnet die Ausführbarkeit wie jede Geräteänderung neu (`markDue`).
- Ein Rückgängig in der Warteschlange wird in Eingangsreihenfolge angewendet. Wer offline zurücknimmt, sieht einen Konflikt erst nach dem Abgleich.
