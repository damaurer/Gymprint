# ADR 0107: Gym bestücken über Hersteller und Vorlagen

- Status: angenommen
- Datum: 03.12.2026
- Aufgabe: #135 (Schritt 112 von 115), Ausbaustufe 2
- Anforderungen: FA-GYM-07, FA-GYM-30 · FR-19 · TNFA-14 · Abnahmekriterium 12
- Bezug: ADR 0056/0057 (Geräte) · ADR 0058 (Ausführbarkeit) · ADR 0103 (Herstellerquellen) · ADR 0104 (Gerätekatalog) · ADR 0105 (Herstellerabfrage)

## Kontext

Bis #135 richtet eine Person ein Gym Gerät für Gerät ein (#84) oder kopiert ein anderes Gym. Die Ausbaustufe 2 soll ein neues Gym in wenigen Minuten bestücken: über die Hersteller des Gyms und ihre Modelle oder, ohne Hersteller, über eine Vorlage. Bis ein Hersteller zusagt, gibt es keine Modelle aus Quellen (ADR 0103); der Weg über Vorlagen muss allein tragen. Vorlagen nennen Gerätetypen (ADR 0104), Gym-Geräte verweisen aber immer auf einen Gerätedatensatz (`equipment_model`).

## Entscheidung

### Ablauf in vier Schritten

1. `GymNameOrt` wie bisher (#84), danach `/gyms/:id/manufacturers`.
2. `GymHersteller`: Suche über Name und Aliasnamen aus dem Spiegel des Gerätekatalogs (auch offline, `matchManufacturers`), Vorschläge vom Server (Hersteller anderer Standorte desselben Anbieters zuerst, dann die häufigsten), ohne Antwort die Hersteller mit den meisten Modellen aus dem Spiegel. „Weiter“ speichert die Zuweisung (nur online) und öffnet die Abhakliste; „Hersteller unbekannt“ führt zur Vorlage. Homegyms starten direkt bei der Vorlage.
3. Vorlage (`/gyms/:id/template`): Karten der Vorlagen aus dem Spiegel, „Als Kopie eines anderen Gyms starten“ (MVP) und „Ohne Vorlage“ (Einrichtung aus #84). Kein eigenes Artboard, Bausteine wie `GymHersteller`.
4. `GymAbhakliste` (`/gyms/:id/stock`, mit `?template=` aus einer Vorlage): Zeilen nach Bereich (Vorlage) bzw. Art des Geräts (Hersteller), Filter-Chips je Hersteller, großes Kontrollkästchen, Anzahl erst nach dem Haken; ab 900 px Tabelle mit änderbarer Anzahl und Gewichtsbereich und rechts der Vorschau der ausführbaren Übungen. Der Zähler „N Geräte ausgewählt · M Übungen ausführbar“ rechnet lokal über `ExecutabilityService.preview` mit denselben Regeln wie der Server (FR-11, `ausfuehrbarkeit-fixtures.json`). „Fertig“ übernimmt alle abgehakten Zeilen über `EquipmentStore.adoptAll`: online über die Sammelpflege in Stapeln (`POST /api/gyms/{id}/equipment/batch`), offline oder bei Verbindungsfehler der Rest über die Warteschlange (`adopt`).

Abhaken gilt als Bestätigung: übernommene Geräte sind nicht „ungeprüft“. Nicht abgehakte Zeilen entstehen gar nicht erst.

### Typmodelle

Je aktivem Gerätetyp gibt es einen Gerätedatensatz mit Herkunft `type` (`equipment_model.origin`), ID deterministisch aus dem Typ (`TypeModels.modelId`, `UUID.nameUUIDFromBytes("gymprint:device-type:" + id)`). Name, Art und Gewichtswerte folgen dem Typ; die Pflichtübungen des Typs stehen als Übungen mit Herkunft `auto` am Datensatz. `TypeModels.sync` gleicht nach jedem Import von Gerätetypen, Zuordnung oder Vorlagen und nach jeder Änderung eines Typs oder einer Zuordnung in der Administration ab und gibt geänderte Gewichtswerte wie bei Herstellern über `EquipmentStore.propagate` an Gym-Geräte ohne eigene Werte weiter (FR-19).

So bleibt jedes Gym-Gerät ein Verweis auf einen Datensatz, die Vorlage ist offline über die bestehende Warteschlange übernehmbar (die ID steht im Spiegel), und Gerätetypen sind in „Gerät hinzufügen“ ohne Sonderweg suchbar. Typmodelle sind gesperrt: Mitglieder dürfen nur Übungen ergänzen (`EquipmentModelService.patch`, sonst 400).

### Vorlagen

- Startbestand in `docs/daten/gym-vorlagen.json` (Schema `docs/formate/gym-vorlagen.schema.json`): typisches Fitnessstudio, kleines Studio, Homegym; je Eintrag Gerätetyp, Standardanzahl und Bereich (de, en).
- Liquibase `GymTemplateChange` (`runOnChange`, Prüfsumme über Typen, Zuordnung und Vorlagen) importiert wie der Gerätekatalog; in der Administration lädt der Katalog-Import die Datei als Art `templates` mit Probelauf (`CatalogImportService`). Von der Administration geänderte Vorlagen (`curated_at`) bleiben stehen, fehlende werden abgeschaltet, unbekannte oder abgeschaltete Typen fallen aus der Vorlage.
- Der Client bekommt Vorlagen (mit `modelId` je Eintrag) und Hersteller (Name, Aliasnamen, Modellzahl) im Spiegel `GET /api/equipment-catalog`; die Version des Spiegels enthält die Vorlagenfassung.

### Hersteller eines Gyms

- `GET`/`PUT /api/gyms/{id}/manufacturers` (`GymManufacturerService`): lesen wie das Gym (`visibleTo`, sonst 404), ändern nur mit Pflegerecht (`requireMaintain`), über `GymWriteGuard` (Ausschluss, Tageslimit), höchstens 30, neue Hersteller müssen aktiv sein. Jede Änderung schreibt einen Verlaufseintrag `gym-manufacturers-changed` mit den Namen vorher und nachher; er lässt sich nicht zurücknehmen.
- `GET /api/manufacturers/{id}/models` liefert die wählbaren Modelle eines aktiven Herstellers mit nur den nötigen Feldern (höchstens 2.000, zurückgehaltene `catalog_hold`, verworfene und zusammengeführte nicht), eingestellte bleiben wählbar und stehen hinten; Grenze `gymprint.rate-limits.manufacturer-models`. Der Client hält Hersteller und Modelle je Gym bzw. Hersteller 30 Tage im Lese-Cache (`GymStockService`), damit die Abhakliste auch ohne Verbindung trägt.
- In „Gerät hinzufügen“ stehen Modelle der Hersteller des Gyms zuerst (`EquipmentStore.search` mit `gymId`), danach wie bisher Anbieter und Verbreitung.
- Die Gym-Seite zeigt die Hersteller als Zeile mit „Ändern“ (`?edit=1`).

## Folgen

- Gerätetypen erscheinen als Datensätze in der Suche; der Name des Typmodells ist deutsch gespeichert, der Client zeigt Vorlagenzeilen aber in der Sprache der Person.
- Die Offline-Suche in „Gerät hinzufügen“ kennt nur bereits gespiegelte Datensätze, keine Modelle aus dem Lese-Cache der Hersteller.
- Vorlagen pflegt die Administration über den Datei-Import mit Probelauf; eine eigene Bearbeitungsseite folgt bei Bedarf.
- Ohne zugesagte Hersteller prüft der Ablauf mit Herstellern sich nur mit der Beispielquelle (E2E mit vorgespielten Modellen, `GymStockIT` mit eigenen Datensätzen); Abnahmekriterium 12 läuft über die Vorlage (`ak-12.spec.ts`).
