# ADR 0106: Administration der Herstellerquellen und Prüfliste der Herstellerdaten

- Status: angenommen
- Datum: 03.12.2026
- Aufgabe: #134 (Schritt 111 von 115), Ausbaustufe 2
- Anforderungen: FA-ADM-10, FA-HERST-05, FA-HERST-08 · FR-19 · TNFA-05
- Bezug: ADR 0103 (Herstellerquellen, Datei-Quelle zuerst) · ADR 0104 (Gerätekatalog) · ADR 0105 (Herstellerabfrage) · ADR 0019 (Administration) · ADR 0032 (Prüfliste der Übungen)

## Kontext

#133 (ADR 0105) hat Adapter, Zeitplan und Abgleich gebaut und die Seite `/admin/manufacturer-sources` nur so weit, wie der Ablauf sie brauchte. #134 macht daraus die Administration aus docs/03 A13: Status jeder Quelle auf einen Blick, Formular mit Prüfung vor dem Aktivieren, Detail je Abfrage, Prüfliste für die drei Arten von Prüfpunkten aus der Herstellerabfrage und das Beenden einer Quelle (ADR 0103).

## Entscheidung

### Quellenliste und Formular

- Der Status ist ein Text mit Farbpunkt (nie Farbe allein): „Beendet“, „Nicht aktiv“, „Läuft“, „Pausiert“, „Abfrage fehlgeschlagen“, „n Änderungen offen“ (offene Prüfpunkte der Quelle), „Aktuell“ (Regel `sourceStatus`, Reihenfolge in dieser Folge). Tabelle mit Quelle, Status, Art, letzter und nächster Abfrage; auf dem Smartphone Karten (`gp-data-table`).
- Neue Quellen nur mit Art „Datei“ (ADR 0103). Bestehende Feeds aus #133 bleiben pflegbar.
- Formular einspaltig mit fester Leiste zum Speichern. Fehlt etwas zum Aktivieren, nennt die Seite es als Liste (`activationMissing`: Lizenzhinweis, freigegebenes Ziel, Probelauf mit der anstehenden Datei); der Server prüft dasselbe.
- Upload: im Client Prüfung auf Größe (10 MB) und Endung (`.csv`, `.xlsx`), auf dem Server zusätzlich auf den Inhalt (`looksLikeTable`: xlsx-Signatur oder Text ohne NUL und nicht PDF). Der Probelauf zeigt je Spalte der Vorlage die zugeordnete Spalte der Datei und die ersten drei Werte (gekürzt auf 80 Zeichen) sowie die nicht zugeordneten Spalten.
- „Jetzt abfragen“ ist gesperrt, solange eine Abfrage der Quelle läuft (Client `running`, Server 409 `manufacturer-source-running`).

### Detail je Abfrage

- Neue Tabelle `catalog_sync_change`: je Abfrage die neuen, geänderten und eingestellten Modelle mit Vorher und Nachher (nur Werte des Herstellers: Name, Gewichtsart und -bereich, Status, Produktlinie, Artikelnummer, Verstellmöglichkeiten, hinzugekommene Übungen) und der Zahl betroffener Gym-Geräte. Höchstens 5.000 Einträge je Abfrage, die Seite zeigt die ersten 1.000 (`changesTruncated`).
- Auch Probeläufe schreiben ihre Änderungen; die Zeilen hängen an der Abfrage (kein Fremdschlüssel auf das Modell, weil der Probelauf es zurückrollt).
- `GET /api/admin/manufacturer-sources/{id}/runs/{runId}` liefert Abfrage, Änderungen, Prüfpunkte der Abfrage und Fehler.

### Prüfliste

- Die Prüfpunkte der Herstellerdaten stehen in der gemeinsamen Prüfliste `/admin/review` als Art „Herstellerdaten“ (`gp-admin-catalog-review`), nicht mehr auf der Quellenseite. Die Quellenseite verlinkt mit Filter (`?source=…`, `&run=…`).
- `catalog_review_item` bekommt `run_id`, `confidence` (0 bis 1) und `suggestion_origin` (`rule`, `model`). Filter nach Quelle, Abfrage und Art über `GET /api/admin/manufacturer-sources/reviews`.
- Arten:
  - **Unbekannter Gerätetyp** (nur aus einer Quelle; Mitgliederdatensätze bleiben im Gerätekatalog): Vorschlag über den längsten Synonym-Treffer im Typtext des Herstellers, sonst im Modellnamen (halbe Sicherheit). „Typ zuweisen“ läuft über `EquipmentCatalogService.approveSuggestion`, „Modell ignorieren“ verwirft.
  - **Unsichere Übungszuordnung**: Vorschlag aus der Bibliothek über Trigramm-Ähnlichkeit (`LibraryMatcher.mostSimilar`, ab 0,45), freie Wahl über die Suche.
  - **Dublette eines Mitgliederdatensatzes**: beide Datensätze nebeneinander mit Gewichten; Freigeben führt nach Rückfrage zusammen (Gym-Geräte hängen um, abweichende Werte bleiben, FR-19).
- Sicherheit heute nur aus Regeln (`rule`); `model` ist für spätere Vorschläge des Sprachmodells vorgesehen.
- Sammelfreigabe nur für Vorschläge ab 0,90 Sicherheit (`HIGH_CONFIDENCE`, gleich in `isHighConfidence`) mit Rückfrage und Anzahl; der Server überspringt alle übrigen und meldet „freigegeben“ und „übersprungen“. Unbekannte Typen sind immer Einzelentscheidungen.
- Prüfpunkte älter als 14 Tage tragen „Seit über 14 Tagen offen“ (gleiche Schwelle wie Alarm `CatalogReviewStale`). Der Bereich `review` der Übersicht zählt sie mit; der Bereich `manufacturer-sources` zählt pausierte Quellen.

### Quelle beenden

- Vor dem Beenden zeigt die Rückfrage die Zahl der Modelle und Gym-Geräte (`GET …/{id}/end-impact`); `POST …/{id}/end` verlangt dieselbe Modellzahl, sonst 409 (es kam inzwischen etwas dazu). Während einer laufenden Abfrage geht es nicht.
- Wirkung (ADR 0103): Zustand `ended`, Quellenangabe und anstehende Datei gelöscht, offene Prüfpunkte verworfen; Modelle `discontinued` mit Herkunft „Mitglied“, Artikelnummer, externe ID, Produktlinie und Stand gelöscht. Werte an den Gym-Geräten bleiben; die Gyms bekommen eine Änderungsmeldung (`recordScoped`) und eine Neuberechnung der Ausführbarkeit (`markDue`). Eine beendete Quelle lässt sich nicht wieder aktivieren.

### Protokoll

- Jede Aktion (anlegen, ändern, hochladen, aktivieren, pausieren, fortsetzen, abfragen, beenden, freigeben, gesammelt freigeben, verwerfen) schreibt `AdminAuditService.record` in derselben Transaktion, nur mit IDs und Zählungen.

## Folgen

- Die Abfrage-Tabelle wächst mit jeder Abfrage; sie fällt mit dem Lauf (`on delete cascade`). Eine Frist für alte Läufe ist noch nicht nötig (wöchentliche Abfragen, wenige Quellen).
- Die gemeinsame Prüfliste lädt eine weitere Liste; offline oder ohne Herstellerquellen bleibt der Abschnitt leer.

## Verworfen

- **Eigene Prüfliste auf der Quellenseite**: zwei Orte für Prüfpunkte; die Übersicht zählt ohnehin unter „Prüfliste“.
- **Sammelfreigabe für alle Vorschläge**: unsichere Zuordnungen würden ungeprüft in die Gyms wirken (FA-HERST-05).
- **Beenden ohne Zählprüfung**: eine Abfrage zwischen Rückfrage und Bestätigung würde mehr Modelle treffen als angezeigt.
