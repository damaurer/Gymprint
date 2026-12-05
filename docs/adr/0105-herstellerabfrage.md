# ADR 0105: Herstellerabfrage – Datei-Adapter, Zeitplan, Abgleich und Weitergabe an die Gyms

- Status: angenommen
- Datum: 03.12.2026
- Aufgabe: #133 (Schritt 110 von 115), Ausbaustufe 2
- Anforderungen: FA-HERST-02 bis FA-HERST-05, FA-HERST-08 · FR-19 · TNFA-05, TNFA-13 · Abnahmekriterium 13 · docs/02 §3.7.12 · docs/03 B4, B6, B10a
- Bezug: ADR 0103 (Herstellerquellen, Datei-Quelle zuerst) · ADR 0104 (Gerätekatalog) · ADR 0056 (Geräte, `*_custom`) · ADR 0058 (Ausführbarkeit) · ADR 0061 (Verlauf) · ADR 0063 (Zusammenführen) · ADR 0096 (Freigabeliste) · ADR 0097 (Überwachung)

## Kontext

ADR 0103 hat entschieden, mit einer allgemeinen Datei-Quelle zu starten: Hersteller schicken eine Liste nach Vorlage (`docs/hersteller/produktliste-vorlage.csv`), die Administration lädt sie hoch. Ein „Feed“ ist dieselbe Datei unter fester Adresse. BMEcat und Schnittstellen entfallen. #133 baut darauf den Adapter, den regelmäßigen Lauf, den Abgleich mit dem Gerätekatalog (#132) und die Weitergabe an die Gym-Geräte. Werte, die ein Gym bewusst anders gesetzt hat, dürfen dabei nie überschrieben werden (FR-19), und nichts Unsicheres darf ohne Prüfung wirken (FA-HERST-05).

## Entscheidung

### Adapter und Zwischenform

- `ManufacturerAdapter` liefert die Zwischenform `ManufacturerRecord` (`docs/formate/hersteller-zwischenform.schema.json`) und Zeilenfehler mit festem Grund. Einziger Adapter ist `FileManufacturerAdapter` (ID `file`) für CSV (RFC 4180, nur UTF-8, Trennzeichen `,` `;` oder Tab, BOM erlaubt) und xlsx (erstes Blatt laut Arbeitsmappe).
- Spaltenzuordnung je Quelle (`column_mapping`, Zielspalte = Spalte der Vorlage → Spaltenname der Datei); ohne Angabe gelten die Namen der Vorlage. Pflicht sind Modellname und Artikelnummer oder externe ID, sonst scheitert die Datei mit `missing-column`.
- Gewichte immer in kg mit zwei Nachkommastellen; `lb` wird mit 0,45359237 umgerechnet (kaufmännisch gerundet), Dezimalkomma ist erlaubt. Ohne externe ID gilt die Artikelnummer; Zeilen ohne beides, doppelte IDs und ungültige Werte werden als Zeilenfehler gezählt, die übrigen Zeilen gelten.
- Vorbereitete Dateien werden abgewiesen: Zellen mit `=`, `+`, `-` oder `@` am Anfang (Formeln, auch Formelzellen in xlsx), `<`, `>` oder Steuerzeichen (HTML), zu lange Zellen. xlsx wird mit StAX ohne DTD und Entitäten gelesen; eine DTD oder Entität bricht ab (`xml-entities`). Zip-Bomben fallen über Grenzen beim Lesen (20 MB je Eintrag, 50 MB gesamt, 1.000 Einträge, Verhältnis 200). Höchstens 10 MB und 20.000 Zeilen je Datei.

### Quellen und Läufe

- Quellen pflegt nur die Administration (`/api/admin/manufacturer-sources`, Seite `/admin/manufacturer-sources`, `ManufacturerSourceService`). Jede Quelle hat einen Lizenzhinweis auf ihren Abschnitt in `docs/hersteller/quellen.md`; ohne ihn lässt sie sich nicht aktivieren. Eine Quellenangabe (nur wenn die Vereinbarung sie verlangt) steht am Gerät neben „Herstellerdaten, Stand …“ und unter „Hilfe und Rechtliches“ (Katalogspiegel, `sources`).
- **Datei**: Die Administration lädt eine Datei mit ihrem Stand (Datum der Liste) hoch. Sie liegt bis zur Übernahme als `pending_content` an der Quelle und wird sofort im Probelauf geprüft. Übernommen wird sie beim nächsten regelmäßigen Lauf oder mit „Jetzt abfragen“.
- **Feed**: nur HTTPS auf Port 443, ohne Zugangsdaten in der Adresse, Host in `gymprint.gym.manufacturer-sync.allowed-hosts` (aus `GYMPRINT_GYM_MANUFACTURER_SYNC_ALLOWED_HOSTS`, zusätzlich in `egress.local.txt` des Proxys). Ohne Freigabe heißt es „Ziel nicht freigegeben“, und die Quelle lässt sich nicht aktivieren. Abruf über `OutboundHttp.external()` ohne Weiterleitungen, mit Größen- und Zeitgrenze; Zugangsdaten nur als Name eines Geheimnisses (`GYMPRINT_…`), der Wert kommt zur Laufzeit aus dem Geheimnisspeicher. Es gibt keine festen Feed-Ziele in `deploy/egress/allowlist.txt`.
- **Probelauf**: derselbe Abgleich in einer Transaktion, die zurückgerollt wird. Er zeigt Zählungen, Beispiele (Modellnamen), Zeilenfehler und die Wirkung als Zahl (Gyms, Gym-Geräte mit neuem Wert). Aktivieren verlangt einen Probelauf mit genau der Datei, die gerade ansteht (Prüfsumme).
- **Zeitplan**: `@Scheduled` mit ShedLock (`manufacturer-sync`) im Fenster nachts (Startwert alle 15 Minuten von 2 bis 5 Uhr), fällig nach `next_run_at` (Fensterbeginn plus Abstand der Quelle in Tagen). Jeder Lauf läuft in einem eigenen Thread niedriger Priorität mit Zeitlimit und `statement_timeout`, damit er den Betrieb nie stört.
- **Unverändert**: Hat die Datei dieselbe Prüfsumme wie beim letzten Erfolg, entsteht ein Lauf „unverändert“ ohne weitere Arbeit.
- **Fehlschläge**: Jeder Lauf steht mit Auslöser, Status, Grund und Zählern im Protokoll (`catalog_sync_run`). Nach einem Fehlschlag wartet die Quelle (1 Stunde, verdoppelt, höchstens 24 Stunden, `Retry-After` der Quelle wird beachtet). Nach drei Fehlschlägen in Folge pausiert sie; das löst den Alarm `ManufacturerSourcePaused` aus. Ein erfolgreiches „Jetzt abfragen“ hebt die Pause auf.

### Abgleich

- Modelle werden über die externe ID innerhalb der Quelle gefunden, sonst über Hersteller und Artikelnummer (übernimmt ein Modell, das vorher von Hand oder aus einer anderen Quelle kam).
- **Neu**: Datensatz mit Herkunft `manufacturer`, Quelle und Stand. Gerätetyp nur bei exaktem Treffer auf Namen oder Synonym eines aktiven Typs (ADR 0104). Ohne Treffer bleibt das Modell zurückgehalten (`catalog_hold`, Art „Sonstiges“), ist in Suche, Dubletten und Vorschlägen unsichtbar und geht als „unbekannter Typ“ mit Vorschlag von `DeviceTypeMatcher` in die Prüfliste; erst die Freigabe unter „Gerätetypen“ gibt es frei.
- **Geändert**: Werte, verstellbare Punkte und neue Übungen werden übernommen; Übungen werden nie entfernt. Die Weitergabe an die Gym-Geräte geht über `EquipmentStore.propagate`, also nur für Felder ohne `*_custom` (FR-19). Jede Weitergabe meldet sich bei der Synchronisation (`recordScoped`), schreibt einen Verlaufseintrag `manufacturer-data` mit altem und neuem Wert (ohne Person, „aus Herstellerdaten“, nicht rückgängig zu machen) und markiert die Ausführbarkeit der Gyms als fällig.
- **Fehlt**: Modelle der Quelle, die in der Datei nicht mehr vorkommen, werden als eingestellt markiert, nie gelöscht.
- **Übungen**: Namen des Herstellers gehen nur bei eindeutigem Treffer über `LibraryMatcher.byNames` direkt an das Modell; alles andere wird ein Prüfpunkt „Übung unklar“ mit dem Text des Herstellers. Ein Vorschlag durch das Sprachmodell ist bewusst nicht Teil von #133: Er bräuchte einen Modellaufruf ohne Person in jedem Lauf, und die Prüfliste bleibt ohnehin Pflicht.
- **Dubletten**: Neue Modelle mit Typ werden mit Mitgliederdatensätzen desselben Herstellers (Name oder Alias im Feld „Hersteller“) und derselben Art verglichen (Trigramm-Ähnlichkeit ab 0,5). Treffer werden ein Prüfpunkt; die Freigabe führt den Mitgliederdatensatz über `EquipmentAdmin.merge` in das Herstellermodell zusammen, die abweichenden Werte der Gyms bleiben.
- Prüfpunkte wirken erst nach der Freigabe. Der Alarm `CatalogReviewStale` meldet, wenn der älteste offene Prüfpunkt älter als 14 Tage ist.

### Datenschutz und Betrieb

- Logs und Vorschau enthalten nur Zählungen, Zeilennummern, Fehlerschlüssel und Modellnamen des Herstellers, nie Inhalte von Personen. Aktionen der Administration protokolliert `AdminAuditService`.
- Metriken: `gymprint.catalog.sources.paused`, `gymprint.catalog.review.oldest-age` (Sekunden) und `gymprint.catalog.sync.runs{outcome}`, ohne Quelle oder Person als Label.
- Das Beenden einer Quelle (Widerruf, Zustand `ended`) gehört zu #134 (ADR 0106).

## Folgen

- Ein neuer Hersteller braucht nur eine Quelle mit Spaltenzuordnung, keinen Code. Abnahmekriterium 13 läuft mit der Beispieldatei aus #131 und fester Uhr in `ManufacturerSyncIT`; mit echten Daten erst nach einer Zusage eines Herstellers (docs/hersteller/anfrage.md).
- Feeds brauchen pro Umgebung zwei Einträge (Eigenschaft und `egress.local.txt`). Das ist gewollt, damit kein Ziel unbemerkt erreichbar wird.
- Herstellermodelle ohne bekannten Typ sind bis zur Freigabe nicht nutzbar; dafür landen keine falsch zugeordneten Geräte in den Gyms.

## Verworfen

- **BMEcat- und Schnittstellen-Adapter**: entfallen nach ADR 0103, weil keine Quelle sie anbietet.
- **Direktes Überschreiben der Gym-Werte**: verletzt FR-19; die Weitergabe folgt den `*_custom`-Kennzeichen wie jede Änderung am Datensatz.
- **Löschen fehlender Modelle**: Gym-Geräte und Verlauf zeigen auf sie; „eingestellt“ reicht.
- **Feeds über beliebige Hosts mit Prüfung nur am Proxy**: Ein Fehler würde erst im Lauf auffallen; die Freigabe in der App erklärt ihn schon beim Aktivieren.
