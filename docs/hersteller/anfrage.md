# Anfrage an Hersteller: Produktliste und Nutzungserlaubnis

Stand: 03.12.2026 · Aufgabe #131 · E-17, FA-HERST-08 · Auswertung in [quellen.md](quellen.md)

Dieses Anschreiben verschickt der Betreiber, nicht die App und nicht Claude. Es geht an die Vertriebs- oder Partnerabteilung der acht Hersteller aus [quellen.md](quellen.md#anfragen-und-antworten). Deutschsprachige Hersteller bekommen die deutsche Fassung, alle anderen die englische. Anhänge:

- [`produktliste-vorlage.csv`](produktliste-vorlage.csv): Kopfzeile der gewünschten Datei
- die Feldbeschreibung unten (als Text in der Nachricht oder als PDF)

Vor dem Versand ausfüllen: `[Name]`, `[Funktion]`, `[Betreiber]`, `[Adresse]`, `[E-Mail]`, `[Website]`, `[Frist]` (Vorschlag: vier Wochen nach Versand). Nach dem Versand trägt der Betreiber Datum und Weg in die Tabelle in [quellen.md](quellen.md#anfragen-und-antworten) ein. Antworten und Vereinbarungen legt er in seinem Ablagesystem ab. Ins Repository kommen nur der Verweis darauf und die Kernbedingungen.

## Deutsche Fassung

**Betreff:** Anfrage: Produktliste Ihrer Studiogeräte zur Anzeige in der Trainings-App Gymprint

Sehr geehrte Damen und Herren,

wir betreiben Gymprint, eine Trainings-App für Menschen, die im Fitnessstudio trainieren ([Website]). Die Mitglieder halten darin gemeinsam fest, welche Geräte ihr Studio hat. Daraus ergibt sich, welche Übungen dort möglich sind und mit welchen Gewichten trainiert werden kann. Heute erfassen die Mitglieder Modellname, Gewichtsbereich und Übungen eines Geräts selbst. Wir möchten stattdessen Ihre offiziellen Angaben verwenden, damit Ihre Geräte korrekt und mit dem richtigen Namen erscheinen.

Ihre Web- und PDF-Kataloge lesen wir bewusst nicht automatisch aus. Deshalb fragen wir Sie direkt:

1. **Produktliste:** Können Sie uns eine Liste Ihrer Studiogeräte (Kraft und Cardio, aktuelle und eingestellte Modelle) als CSV, Excel oder BMEcat zur Verfügung stellen? Die gewünschten Felder stehen in der beigefügten Vorlage und unten. Es genügt, was Sie ohnehin pflegen. Fehlende Felder ergänzen wir nicht aus anderen Quellen.
2. **Lieferweg und Aktualisierung:** Wie würden Sie die Liste bereitstellen (E-Mail, Download, Datenfeed, Schnittstelle), und wie oft wird sie aktualisiert?
3. **Nutzungserlaubnis:** Dürfen wir die Daten speichern, den Mitgliedern in der App anzeigen und daraus abgeleitete Angaben verwenden? Dazu zählen die Zuordnung zu Übungen und Gerätetypen sowie die Übernahme der Gewichtsbereiche in die Geräte eines Studios. Wir benötigen diese Erlaubnis schriftlich, eine E-Mail genügt.
4. **Bedingungen:** Welche Quellenangabe wünschen Sie (zum Beispiel „Herstellerdaten: [Ihr Name], Stand TT.MM.JJJJ“ am Gerät und in den rechtlichen Hinweisen)? Gibt es weitere Bedingungen, etwa zur Weitergabe oder zur Löschung bei Vertragsende?

Die Nutzung ist für Sie kostenfrei und unverbindlich, und wir geben Ihre Daten nicht weiter. Die Mitglieder sehen die Angaben nur bei den Geräten ihres Studios. Personenbezogene Daten benötigen wir nicht. Werbung oder Preise zeigen wir nicht an.

Über eine Antwort bis [Frist] würden wir uns freuen. Sollte eine andere Stelle in Ihrem Haus zuständig sein, sind wir für eine Weiterleitung dankbar.

Mit freundlichen Grüßen
[Name], [Funktion]
[Betreiber], [Adresse]
[E-Mail]

## English version

**Subject:** Request: product list of your commercial equipment for display in the Gymprint training app

Dear Sir or Madam,

We run Gymprint, a training app for people who work out in gyms ([Website]). Members record together which equipment their gym has, and the app derives which exercises are possible there and with which weights. Today members enter the model name, weight range and exercises of each machine themselves. We would much rather use your official data, so that your equipment appears correctly and under its proper name.

We deliberately do not extract data from your web or PDF catalogues automatically. Instead, we are asking you directly:

1. **Product list:** Could you provide a list of your commercial equipment (strength and cardio, current and discontinued models) as CSV, Excel or BMEcat? The fields we are interested in are listed in the attached template and below. Whatever you already maintain is enough. We do not fill missing fields from other sources.
2. **Delivery and updates:** How would you provide the list (e-mail, download, data feed, API), and how often is it updated?
3. **Permission:** May we store the data, display it to members in the app and use information derived from it? This covers matching models to exercises and equipment types and applying weight ranges to the machines of a gym. We need this permission in writing; an e-mail is sufficient.
4. **Conditions:** Which attribution would you like (for example "Manufacturer data: [your name], as of DD.MM.YYYY" on the machine and in the legal notices)? Are there further conditions, for example on passing data on or on deletion when the agreement ends?

The use is free of charge and non-binding for you, and we will not pass your data on to anyone. Members only see the data on the machines of their own gym. We do not need any personal data, and we show no advertising or prices.

We would appreciate a reply by [deadline]. If another department is responsible, we would be grateful if you could forward this request.

Kind regards
[Name], [Role]
[Operator], [Address]
[E-mail]

## Feldbeschreibung / Field description

Eine Zeile je Modell, UTF-8, Komma als Trenner, Werte mit Komma in Anführungszeichen (RFC 4180). Mehrere Werte in einem Feld werden mit `|` getrennt. Excel mit denselben Spalten ist ebenso willkommen, BMEcat mit den entsprechenden Merkmalen auch.

One row per model, UTF-8, comma-separated, values containing commas in double quotes (RFC 4180). Multiple values in one field are separated by `|`. Excel with the same columns is just as welcome, and so is BMEcat with corresponding features.

| Spalte / Column | Inhalt | Content | Beispiel / Example |
|---|---|---|---|
| `article_number` | Artikelnummer | Article number | `BW-1002` |
| `model_name` | Modellname | Model name | `Seated Leg Curl` |
| `product_line` | Produktlinie | Product line | `Beispielwerk Select` |
| `equipment_type` | Gerätetyp, wie Sie ihn nennen | Equipment type in your own terms | `Leg Curl` |
| `weight_kind` | Gewichtsart: `plates` (Scheiben), `stack` (Steckgewicht), `set` (Hantelsatz), `bodyweight` (Körpergewicht) | Weight kind: `plates`, `stack` (selectorized), `set` (dumbbell set), `bodyweight` | `stack` |
| `weight_min`, `weight_max` | Kleinstes und größtes Gewicht | Minimum and maximum weight | `5`, `100` |
| `weight_step` | Schrittweite | Increment | `5` |
| `weight_unit` | `kg` oder `lb` | `kg` or `lb` | `kg` |
| `adjustments` | Verstellbare Punkte | Adjustment points | `Sitzhöhe\|Rückenpolster` |
| `exercises` | Übungen, die Sie für das Gerät nennen | Exercises you name for the machine | `Seated Leg Curl` |
| `status` | `current` (aktuell) oder `discontinued` (eingestellt) | `current` or `discontinued` | `current` |
| `external_id` | Stabile ID in Ihrem System, falls vorhanden | Stable ID in your system, if any | `bw-1002` |

Pflicht ist nur `model_name`, dazu `article_number` oder `external_id`. Alle anderen Felder sind willkommen, aber nicht nötig.

Only `model_name` is required, together with `article_number` or `external_id`. All other fields are welcome but optional.
