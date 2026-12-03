# ADR 0104: Gerätekatalog – Gerätetypen, globale Zuordnung und Hersteller als Datendateien

- Status: angenommen
- Datum: 03.12.2026
- Aufgabe: #132 (Schritt 109 von 115), Ausbaustufe 2
- Anforderungen: FA-HERST-01 · FA-ADM-07 · FR-11 · docs/02 §3.3, §3.7.10, §3.7.12
- Bezug: ADR 0029 (Übungsbibliothek als Datei) · ADR 0032 (Import mit Vorschau) · ADR 0056 (Geräte im MVP) · ADR 0058 (Ausführbarkeit) · ADR 0063 (Prüfliste) · ADR 0082 (Entprellung der Vorschläge) · ADR 0103 (Herstellerquellen)

## Kontext

Im MVP hat jedes Gerät nur eine grobe Art (Freigewicht, Maschine, Kabelzug, Cardio, Sonstiges) und die Übungen, die Mitglieder am Gerätedatensatz eingetragen haben. Ausbaustufe 2 braucht feine Gerätetypen, damit Herstellerdaten (#133) und Vorlagen (#135) daran hängen können und damit ein Gerät seine Übungen nicht erst von Mitgliedern lernen muss. Gleichzeitig darf kein Gym eine ausführbare Übung verlieren, und eine globale Zuordnung ändert viele Gyms auf einmal.

## Entscheidung

### Drei Datendateien wie die Übungsbibliothek

- `docs/daten/geraetetypen.json` (Schema `docs/formate/geraetetypen.schema.json`): Slug-ID `eq-…`, Namen de/en, Art (`kind`, eine der fünf Arten aus #83), Equipment-Klassen der Bibliothek, Gewichtsart, Standardbereich, Schrittweite, verstellbare Punkte und Synonyme. Startbestand 135 Typen.
- `docs/daten/geraetetypen-uebungen.json` (Schema `…-uebungen.schema.json`): Übung, Typ, Rolle `required` oder `optional`, Grundlage `regel` oder `entschieden`. Das Skript `tools/geraetetypen/vorschlag.mjs` erzeugt die Zeilen mit Grundlage `regel` aus den Equipment-Feldern der Bibliothek und behält von Hand eingetragene (`entschieden`). Was keine Regel sicher trifft, steht in `docs/daten/geraetetypen-offen.md`; nichts wird geraten. Übungen mit Körpergewicht brauchen keinen Typ. Die CI prüft mit `--check`, dass die Datei dem Skript entspricht.
- `docs/daten/hersteller.json` (Schema `hersteller.schema.json`): Startbestand der Hersteller mit Land, Website und Aliasnamen. Wikidata-IDs sind noch leer (`source: manuell`), weil Wikidata aus der Entwicklungsumgebung nicht erreichbar war; sie werden beim Pflegen der Datei nachgetragen. Die App fragt Wikidata nie selbst ab (ADR 0103).
- `EquipmentCatalogFiles` liest alle drei streng (Muster, Längen, kein `<`/`>`, eindeutige Namen und Synonyme nach `GymSearchText`). `EquipmentCatalogFilesTest` hält Schemata und Code gleich und prüft, dass die Synonyme die Gerätearten der Beispielliste aus #131 abdecken; genau gleich ist alles außer „Hip Thrust Station Pro“, das über den Vorschlag in die Prüfliste geht.

### Laden und Import

- Beim Start gleicht Liquibase die drei Dateien ab (`gym-0013-equipment-catalog-import`, `runOnChange`, Prüfsumme über alle drei; `EquipmentCatalogChange` → `EquipmentCatalogImporter`), Reihenfolge Typen, Hersteller, Zuordnung.
- Die Administration lädt neue Fassungen über `POST /api/admin/equipment-catalog/imports` hoch (`CatalogImportService`, Art aus dem Inhalt). Die Vorschau ist derselbe Lauf, zurückgerollt, mit Zählungen, Beispielen und Wirkung (Gyms, Sportler). Ausführen wiederholt den Lauf; weichen die Zahlen ab, bleibt alles beim Alten (409).
- Was die Administration geändert hat, lässt der Dateiimport stehen: Typen und Hersteller mit `curated_at`, Zuordnungen mit `origin = admin`. Entfernt die Administration eine Zeile der Datei, bleibt sie als `role = removed` stehen, damit der nächste Import sie nicht wieder anlegt.
- Typen und Hersteller werden nie gelöscht, nur abgeschaltet (`active = false`), weil Datensätze auf sie zeigen.

### Ausführbarkeit

- Ein Gerät macht die Übungen seines Datensatzes ausführbar und zusätzlich die notwendigen (`required`) Übungen seines feinen Typs, solange der Typ aktiv ist. Das geschieht in `ExecutabilityStore.equipment` (Server) und über `equipmentRef`/`exercisesWithType` (Client); `ExecutabilityRules`, `executability.ts` und die gemeinsamen Fälle bleiben unverändert. `optional` ist nur ein Hinweis (Zubehör).
- Weil nur hinzugefügt wird, verliert kein Gym eine Übung, wenn Datensätze einen Typ bekommen (`EquipmentCatalogIT`, Fixture mit Namen aus der Beispielliste).
- Jede Änderung an Typ oder Zuordnung markiert die betroffenen Gyms fällig (`gym_executability.due_at`). Die Neuberechnung veröffentlicht `GymExecutabilityChanged`; die Programmvorschläge laufen darüber in die Entprellung aus #109.
- Vor dem Ändern einer Zuordnung zeigt die Administration die Wirkung: Gyms mit einem verfügbaren Gerät des Typs, in denen sich die Übung ändert, und die Zahl der Personen, deren festes Gym, Favorit oder Anbieter eines davon ist (`POST …/assignments/impact`). Nur Zahlen, keine Personen.

### Übernahme der MVP-Daten

- Bestehende Datensätze behalten ihre grobe Art und ihre Übungen; `device_type_id` ist zunächst leer.
- Ein nächtlicher Lauf (`EquipmentCatalogService.suggestDeviceTypes`, ShedLock, `gymprint.gym.catalog.suggestion-cron`) schlägt über `DeviceTypeMatcher` einen Typ vor: ganze Wörter aus Name und Modelltext gegen Namen und Synonyme, der längste Treffer gewinnt, gleiche Art geht vor, Gleichstand ergibt keinen Vorschlag. Jeder Datensatz bekommt einen Prüfpunkt `unknown-type` in der Prüfliste aus #90 (auch ohne Vorschlag). Bis zur Freigabe gilt die grobe Art.
- Freie Herstellertexte ordnet derselbe Lauf über normalisierten Namen oder Alias einem Hersteller zu; was nicht eindeutig passt, wird ein Prüfpunkt `unknown-manufacturer`.
- Ein Vorschlag über das Sprachmodell (JSON-Schema nur mit vorhandenen Typ-IDs, docs/02 §3.7.12) ist vorgesehen, aber nicht umgesetzt: Die Regeln treffen die üblichen Namen, und unklare Fälle sieht ohnehin die Administration. Er kommt mit #133, falls Herstellerlisten viele unklare Typen bringen.

### Tabellen

Neu als Erweiterung ohne Umbau (`gym/0013-equipment-catalog.yaml`): `device_type`, `device_type_exercise`, `equipment_catalog_state` (Fassungen und Revision), `equipment_catalog_import`, `manufacturer`, `manufacturer_source` (Zugangsdaten nur als Referenz `GYMPRINT_…`, Lizenzhinweis Pflicht, `attribution`, Spaltenzuordnung, Zustand `inactive`/`active`/`ended`), `catalog_sync_run`, `gym_manufacturer`. `equipment_model` bekommt Hersteller, Quelle, Produktlinie, Artikelnummer, externe ID und den feinen Typ, die Prüfliste die neuen Arten. Personenbezogene Daten liegen in keiner der Tabellen.

### Client

- `EquipmentCatalogService` spiegelt `GET /api/equipment-catalog` (ETag aus der Revision, 304) in `meta`, damit die Ausführbarkeit über den Typ auch offline gilt.
- Die Administration „Gerätetypen und Hersteller“ (`/admin/device-catalog`, Bereich `catalog`) zeigt Vorschläge mit Freigabe, Typen mit Zuordnung (Wirkung vor jeder Änderung), Hersteller und den Import mit Vorschau. Arten und Gerätedatensätze der Mitglieder bleiben auf der Seite „Gerätekatalog“ aus #90.

## Folgen

- Maurer prüft den Startbestand der Typen und entscheidet die 50 offenen Übungen in `geraetetypen-offen.md` (Eintrag als `entschieden` in der Zuordnungsdatei, dann Skript laufen lassen). Erst danach ist das erste Akzeptanzkriterium von #132 ganz erfüllt.
- Wikidata-IDs der Hersteller fehlen noch.
- #133 ordnet Herstellerdaten über dieselben Synonyme zu und legt Modelle mit `manufacturer_id`, `source_id` und `device_type_id` an. #135 baut Vorlagen aus Gerätetypen.
- Eine globale Zuordnung wirkt auf alle Gyms mit dem Typ. Das ist gewollt, deshalb zeigt die Oberfläche die Wirkung vorher und das Protokoll der Administration hält jede Änderung fest.
