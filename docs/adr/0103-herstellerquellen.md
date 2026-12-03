# ADR 0103: Herstellerquellen – Start ohne Herstellerquelle, Datei-Quelle zuerst

- Status: angenommen
- Datum: 03.12.2026
- Aufgabe: #131 (Schritt 108 von 115, Spike), Ausbaustufe 2
- Anforderungen: FA-HERST-01 bis FA-HERST-08 · FR-19 · E-17, E-50 · docs/01 §4.14a · docs/02 §3.7.12
- Bezug: docs/hersteller/quellen.md (Erlaubnis und Bewertung je Quelle) · docs/hersteller/anfrage.md (Anschreiben) · docs/formate/hersteller-zwischenform.schema.json · ADR 0056 (Geräte) · ADR 0096 (Freigabeliste)

## Kontext

Ausbaustufe 2 soll Herstellerdaten automatisch in den Gerätekatalog laden (FA-HERST-02 bis FA-HERST-05). Erlaubt ist das nur aus Quellen mit dokumentierter Nutzungserlaubnis (FA-HERST-08). Die Recherche vom 12.11.2026 und die Nachsuche am 03.12.2026 fanden keine öffentliche, lizenzierte Modelldatenbank. Die Schnittstellen der Hersteller (Life Fitness Halo, Technogym Mywellness, EGYM, Precor Preva) dienen Trainingsdaten und sind nur über Partnerverträge zugänglich. Web- und PDF-Kataloge sind als Datenbank geschützt, Scraping ist ausgeschlossen.

Die Anfrage an acht Hersteller ist vorbereitet (docs/hersteller/anfrage.md), aber noch nicht verschickt. Antworten dauern erfahrungsgemäß Wochen und können ganz ausbleiben. E-50 band den Start von Ausbaustufe 2 an geklärte Herstellerquellen. Ohne diese Entscheidung würden #132 bis #135 auf unbestimmte Zeit warten, obwohl der größte Teil von ihnen (Gerätetypen, Vorlagen, Abhakliste, Prüfliste) keine Herstellerdaten braucht.

## Entscheidung

### Start ohne Herstellerquelle

- Ausbaustufe 2 beginnt jetzt, ohne Herstellerquelle. Der Katalog startet mit der Gerätetypen-Datei und der globalen Zuordnung (#132), den Vorlagen (#135) und den Mitgliederdatensätzen aus dem MVP.
- E-17 gilt damit als geklärt: Heute gibt es keine nutzbare Quelle, und das Verfahren für spätere Quellen steht. E-50 ist so angepasst, dass Ausbaustufe 2 nicht auf Antworten wartet.
- Herstellerdaten kommen später ohne Umbau dazu, sobald ein Hersteller zusagt (Ablauf in docs/hersteller/quellen.md).

### Reihenfolge der Quellenarten

1. **Datei** (jetzt, in #133): ein allgemeiner Datei-Adapter. Jeder Hersteller kann ohne Technik eine Liste schicken, der Administrator lädt sie hoch. Ein neuer Hersteller braucht nur Konfiguration (Spaltenzuordnung), keinen Code.
   - **CSV** nach der Vorlage docs/hersteller/produktliste-vorlage.csv. Fremde Spaltennamen ordnet die Spaltenzuordnung zu.
   - **Excel (xlsx)**, weil Hersteller Listen meist so pflegen. Erstes Tabellenblatt, gleiche Spaltenzuordnung.
   - **BMEcat** erst, wenn ein Hersteller tatsächlich BMEcat liefert. Die Merkmale (FEATURE) sind je Hersteller verschieden, ein Adapter ohne echte Datei wäre geraten.
2. **Datenfeed** (eine Datei unter fester Adresse): erst mit einer Zusage. Technisch ist das der Datei-Adapter mit Abruf über `OutboundHttp.external()` und einem Ziel auf der Freigabeliste.
3. **Schnittstelle**: nur mit Zusage und eigenem ADR, weil Authentifizierung, Abrufgrenzen und Änderungsmarken je Hersteller verschieden sind. Life Fitness Halo bleibt zurückgestellt (nur vernetzte Geräte einer Anlage, Freigabe durch Life Fitness und Studio nötig).

Wikidata liefert nur Herstellerstammdaten (Name, Land, Website; CC0). Sie werden beim Pflegen der Datendatei der Hersteller übernommen (#132), nicht von der App abgefragt. Logos werden nicht übernommen.

### Normierte Zwischenform

- Jeder Adapter liefert Datensätze nach `docs/formate/hersteller-zwischenform.schema.json`: `externalId`, `articleNumber`, `productLine`, `modelName`, `typeHint`, `weightKind`, `weightMinKg`, `weightMaxKg`, `weightStepKg`, `adjustments`, `exercises`, `status`.
- Gewichte stehen immer in Kilogramm. Der Adapter rechnet `lb` um (1 lb = 0,45359237 kg) und rundet auf zwei Nachkommastellen wie die Gerätewerte (ADR 0057). `weightKind` und `status` verwenden die Werte von `EquipmentEnums.WeightKind` und `ModelStatus`.
- Fehlt `external_id`, ist die Artikelnummer die externe ID. Fehlt beides, wird die Zeile abgewiesen und im Lauf als Fehler gezählt.
- `typeHint` und `exercises` bleiben Text des Herstellers. Die Zuordnung zu Gerätetypen (#132) und Übungen geschieht erst im Abgleich (#133) und landet bei Unsicherheit in der Prüfliste (FA-HERST-05).
- Alles ist reiner Text mit Längengrenzen. HTML, Formeln (Zellen, die mit `=`, `+`, `-` oder `@` beginnen) und leere Pflichtfelder weist der Adapter ab.

### Quellenangabe in der App

- Jede Quelle hat einen Lizenzhinweis: einen Verweis auf ihren Abschnitt in docs/hersteller/quellen.md. Ohne diesen Hinweis lässt sie sich nicht aktivieren (#133, #134).
- Verlangt eine Vereinbarung eine Quellenangabe, trägt die Quelle den Wortlaut als `attribution`. Er erscheint am Gerät neben „Herstellerdaten, Stand …“ (FA-HERST-07) und gesammelt unter „Hilfe und Rechtliches“.
- „Stand“ ist der Zeitpunkt des letzten erfolgreichen Laufs, der das Modell angelegt oder geändert hat, bei Dateien das Datum, das der Administrator beim Hochladen angibt.

### Ende einer Vereinbarung

- Eine Quelle kann beendet werden (#134). Dann werden ihre Modelle auf „eingestellt“ gesetzt und die Herstellerangaben (Artikelnummer, externe ID, Produktlinie, Quellenangabe) gelöscht. Die Datensätze gelten danach als „von Mitgliedern erfasst“.
- Die Werte an den Gym-Geräten bleiben, weil sie nach FR-19 Werte des Gyms sind. So verliert kein Gym eine ausführbare Übung.

## Folgen

- #132 und #135 hängen nicht mehr an Antworten der Hersteller. #135 testet den Ablauf mit Herstellern über die Beispieldaten aus docs/hersteller/beispiel/. Ohne echte Quelle sehen Personen in `GymHersteller` nur Hersteller aus der Datendatei und aus Mitgliederdatensätzen, ihre Abhakliste kommt aus den Vorlagen.
- #133 schrumpft um BMEcat und die Schnittstellen-Adapter. Abnahmekriterium 13 läuft mit der Datei-Quelle und erfundenen Daten. Mit echten Daten lässt es sich erst nach einer Zusage prüfen.
- Solange niemand zusagt, bleiben Herstellerdaten ein leerer Rahmen. Das ist der Preis dafür, nicht zu scrapen. Der Betreiber muss die Anfragen verschicken und nach vier und acht Wochen erinnern. Erst dann ist das erste Akzeptanzkriterium von #131 erfüllt.
- Eine Zusage mit Bedingungen, die Gymprint nicht erfüllen kann (Exklusivität, Werbung, Weitergabe personenbezogener Daten), wird abgelehnt und in quellen.md mit Grund festgehalten.
