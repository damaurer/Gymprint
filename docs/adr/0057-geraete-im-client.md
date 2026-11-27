# ADR 0057: Gym einrichten und Geräte pflegen im Client

- Status: angenommen
- Datum: 27.11.2026
- Aufgabe: #84 (Schritt 61 von 115), Epic #11 Gyms und Geräte
- Anforderungen: FA-GYM-03, FA-GYM-04, FA-GYM-07, FA-GYM-08, FA-GYM-31, FA-GYM-32, FA-GYM-33 · FA-EXER-10 · FR-19, FR-20 · Abnahmekriterium 27
- Bezug: ADR 0055 (Gyms im Client) · ADR 0056 (Geräte und Mitglieder-Gerätekatalog) · ADR 0010 (Overlays) · ADR 0024/0025 (lokale Daten und Abgleich)

## Kontext

Mit #83 gibt es Gerätedatensätze, Gym-Geräte, Sammelpflege und Kopie auf dem Server. Der Client soll ein Gym nach dem Anlegen einrichten („Schritt 2 von 2“), Geräte in drei Eingaben übernehmen, neue Geräte in drei Schritten erfassen, Werte und Status pflegen und ein Gym als Abhakliste eines anderen starten. Alles muss offline gehen; wer zuerst ein Gerät erfasst, legt den Datensatz für alle an.

## Entscheidung

- **Lokale Tabellen (Schema 12):** `gym-equipment` (Index `gymId`, `modelId`) ist der Spiegel der Gym-Geräte im Bereich `gym:<id>`; `equipment-model` hält die Datensätze, die dieses Gerät kennt (selbst erfasst oder ergänzt), ohne eigenen Serverspiegel. `ENTITY_DEPENDENCIES`: `equipment-model` nach `exercise` (eigene Übungen zuerst), `gym-equipment` nach `gym` und `equipment-model`.
- **Gerätespeicher `EquipmentStore` (`core/gyms/equipment.service.ts`):** einziger Weg zu Geräten im Client. Alle Änderungen gehen als `op: COMMUNITY` mit `action` über die Warteschlange (`adopt`, `update`, `confirm`, `report`, `remove`; Datensätze mit leerem Stand plus Feldern). Bestand fremder Gyms, die nicht im Spiegel sind, lädt `refresh` beim Ansehen über `GET /api/gyms/{id}/equipment` in dieselbe Tabelle; Geräte mit offenen Operationen bleiben dabei stehen.
- **Lokaler Stand neben dem Patch:** `LocalChange.record` trägt bei `COMMUNITY` den lokal anzuzeigenden Datensatz, wenn er nicht dem Patch entspricht (Übernehmen: Gerät mit Angaben des Datensatzes; Ergänzen: Datensatz mit allen Übungen). Der Patch bleibt so, wie ihn der Server erwartet.
- **Gemeinsame Daten nach dem Abgleich:** `resolveCommunity` löscht einen Datensatz mit Serverversion nicht mehr, sondern ruft nur die Regel auf; gelöscht werden nur Datensätze, die es nur lokal gibt. Wird ein lokal angelegtes Gym als Dublette übernommen, hängt `COMMUNITY_RULES.gym.adopt` seine Geräte und offenen Patches auf das vorhandene Gym um; wird es verworfen, fallen sie weg.
- **Gewichte am Gerät in kg:** Gewichtswerte von Geräten stehen und erscheinen in kg mit bis zu zwei Nachkommastellen, wie sie am Gerät beschriftet sind (1,25-kg-Scheiben), nicht in der bevorzugten Einheit und nicht über `normalizeKg`. Abweichend markiert der Client nur Werte, die gesetzt sind und vom Datensatz abweichen; „Wert des Datensatzes wiederherstellen“ sendet `null`.
- **Übernehmen in drei Eingaben:** Das Sheet „Gerät hinzufügen“ sucht online über `GET /api/equipment-models` (mit `gymId`; kennt der Server das Gym noch nicht, ohne), offline über die lokal bekannten Datensätze. Auswahl übernimmt Anzahl 1 und die Werte des Datensatzes, Details sind eingeklappt. Kein Treffer: „„X“ als neues Gerät erfassen“ öffnet `GeraetNeu` mit dem Suchtext.
- **Neues Gerät:** drei Schritte auf dem Smartphone, ab 900 px eine Seite. Die Übungsauswahl sortiert über die Arten aus `GET /api/equipment-types` vor (ohne Verbindung die festen Arten aus `DEFAULT_EQUIPMENT_TYPES`), ordnet nichts automatisch zu und legt fehlende Übungen inline als eigene Übung an. Datensatz und Gym-Gerät gehen in einer lokalen Transaktion in die Warteschlange.
- **Abhakliste (FA-GYM-07):** Zeilen starten nicht abgehakt, damit niemand ungeprüft eine ganze Vorlage übernimmt. Online in ein leeres Gym, das der Server kennt: `copy-from`, danach eine Sammelpflege (abgehakte bestätigen, geänderte Anzahl setzen, nicht abgehakte entfernen oder als ungeprüft behalten, zusätzliche übernehmen), je höchstens 100 Einträge. Sonst übernimmt die Warteschlange die abgehakten Geräte einzeln.
- **Navigation nach Sheets:** Wer direkt nach dem Schließen eines Sheets navigiert, wartet auf `BackStackService.beforeNavigation()`; sonst nähme das verspätete `history.back()` des Sheets die Navigation zurück.
- **Bildschirme:** `gp-equipment-list` zeigt Geräte nach Bereich mit „Stimmt“ in einem Tippen, Wischen nach links für Defekt und Nicht mehr da, Zeilenmenü; ab Tablet als Tabelle mit bearbeitbarer Anzahl (Pfeiltasten wechseln die Zeile, Enter speichert). Eigene Übungen an Geräten melden über `equipmentExerciseUsage` ihre Verwendung (Bereich `gyms`).

## Folgen

- #85 rechnet die ausführbaren Übungen und füllt die Vorschau rechts beim Einrichten sowie den Zähler; „Ausschließen“ und gym-eigene Zuordnungen kommen dort dazu.
- #87 macht Meldungen für alle wirksam; der Client zeigt bis dahin den eigenen Stand.
- #88 braucht einen Übersetzungsschlüssel für den Verlaufseintrag `equipment-model-exercises-removed`.
