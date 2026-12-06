# Herstellerquellen: Erlaubnis, Bedingungen und Format

Stand: 03.12.2026 · Aufgabe #131 · FA-HERST-08 · E-17, E-50 · Entscheidung in [ADR 0103](../adr/0103-herstellerquellen.md)

Gymprint lädt Herstellerdaten nur aus Quellen, deren Nutzung schriftlich erlaubt ist (FA-HERST-08, docs/02 §3.7.12). Diese Datei ist die Stelle, an der das für jede Quelle steht. Eine Quelle lässt sich in der Administration nur aktivieren, wenn sie hier mit Erlaubnis eingetragen ist (#133, #134). Ihr Lizenzhinweis verweist auf den Abschnitt hier.

**Was hier steht und was nicht:** Hier stehen der Verweis auf die Vereinbarung (Ablagekennzeichen beim Betreiber, Datum) und deren Kernbedingungen. Die Vereinbarung selbst, Ansprechpersonen, E-Mail-Adressen und Zugangsdaten liegen im Ablagesystem des Betreibers bzw. im Geheimnisspeicher, nie im Repository.

## Ergebnis am 03.12.2026

- **Keine nutzbare Herstellerquelle.** Die Recherche vom 12.11.2026 (Planungsunterlagen `recherche/e17-herstellerdaten.md`) fand keine öffentliche, lizenzierte Modelldatenbank. Eine Nachsuche am 03.12.2026 ergab nichts Neues: Die Hersteller zeigen weiter nur Web- und PDF-Kataloge ohne Datei oder Lizenz.
- **Anfragen:** Das Anschreiben an die acht Hersteller liegt in [anfrage.md](anfrage.md) bereit (Deutsch und Englisch, mit Vorlage [produktliste-vorlage.csv](produktliste-vorlage.csv)). Verschicken muss es der Betreiber. Bis zum 03.12.2026 ist nichts verschickt, also liegt auch keine Antwort vor.
- **Folge (ADR 0103):** Ausbaustufe 2 startet ohne Herstellerquelle mit Gerätetypen-Datei, globaler Zuordnung, Vorlagen und Mitgliederdatensätzen (#132, #135). #133 baut nur die Datei-Quelle, getestet mit erfundenen Beispieldaten ([beispiel/](beispiel/)). Jede Zusage eines Herstellers wird danach eine Datei-Quelle, ohne neuen Code.
- **Nutzbar heute:** nur Wikidata für Herstellerstammdaten (CC0), siehe unten.
- **Nachtrag 06.12.2026:** Matrix als eigene Modellliste ohne Gewichtsangaben, auf Entscheidung von Maurer (ADR 0117, Abschnitt unten).

## Anfragen und Antworten

Je Hersteller eine Zeile. Der Betreiber trägt Versand und Antwort ein, sobald es sie gibt. „Weg“ meint die Art des Kontakts (Kontaktformular, Vertrieb Deutschland, Händler), keine Adresse.

| Hersteller | Gehört zu (Stand 12/2026) | Sprache | Verschickt (Datum, Weg) | Antwort (Datum) | Ergebnis |
|---|---|---|---|---|---|
| gym80 | gym80 International GmbH, Gelsenkirchen | de | offen | – | – |
| Technogym | Technogym S.p.A., Cesena (IT) | en (de über Technogym Germany) | offen | – | – |
| Life Fitness / Hammer Strength | Life Fitness; Hammer Strength ist eine Marke von Life Fitness, eine Anfrage für beide | de (Life Fitness Deutschland) | offen | – | – |
| Matrix | Johnson Health Tech | de (Johnson Health Tech Germany) | offen | – | – |
| Precor | Peloton (Geschäftsbereich für Studios) | en | offen | – | – |
| EGYM | EGYM GmbH, München | de | offen | – | – |
| Panatta | Panatta S.r.l., Apiro (IT) | en | offen | – | – |
| Nautilus (Studiogeräte) | Core Health & Fitness (Marke Nautilus für Studios) | en | offen | – | – |

Ergebnis ist einer dieser Werte: `zugesagt` (Erlaubnis liegt vor, Quelle unten eintragen), `zugesagt mit Bedingungen`, `abgelehnt`, `nur über Partnervertrag`, `keine Antwort` (nach zwei Erinnerungen im Abstand von vier Wochen).

## Bewertung je Quelle

Jede Quelle bekommt einen Abschnitt nach diesem Muster. Felder ohne Inhalt bleiben stehen und tragen „–“.

```markdown
### <Hersteller>: <Art der Quelle>

- Status: nutzbar | nicht nutzbar | zurückgestellt
- Rechtsgrundlage: Vereinbarung vom TT.MM.JJJJ, Ablage <Kennzeichen beim Betreiber>
- Bedingungen: Quellenangabe (genauer Wortlaut) · Weitergabe · Löschpflicht bei Vertragsende · sonstige
- Art: Schnittstelle | Datenfeed | Datei
- Format und Felder: z. B. Excel, Spalten → Felder der Vorlage (Spaltenzuordnung für #133)
- Authentifizierung und Abrufgrenzen: – bzw. Name des Eintrags im Geheimnisspeicher, Grenzen
- Ziel für die Freigabeliste: Host (deploy/egress/allowlist.txt), bei Dateien –
- Aktualisierung: Rhythmus, Lieferweg
- Qualität: Stichprobe von 20 Modellen gegen den Herstellerkatalog (Datum, Abweichungen)
- Aufwand für den Adapter: Datei-Adapter mit Spaltenzuordnung | eigener Adapter (Begründung)
- Beispieldaten: erlaubt als Testdaten ja/nein, Pfad
```

**Stichprobe zur Qualität:** 20 Modelle quer über Kraft (Scheiben, Steckgewicht), Kabelzug und Cardio, darunter mindestens zwei eingestellte. Verglichen werden Modellname, Artikelnummer, Gewichtsbereich, Schrittweite und Gewichtsart mit dem öffentlichen Katalog oder dem Typenschild. Das Ergebnis steht als Zahl der Abweichungen je Feld da. Mehr als zwei falsche Gewichtsbereiche bedeuten: Die Quelle wird erst nach Rückfrage beim Hersteller aktiv.

### Wikidata: Herstellerstammdaten

- Status: nutzbar
- Rechtsgrundlage: Die strukturierten Daten von Wikidata stehen unter CC0 1.0 (gemeinfrei). Eine Vereinbarung ist nicht nötig.
- Bedingungen: keine. Gymprint nennt Wikidata trotzdem unter „Hilfe und Rechtliches“. **Logos sind ausgenommen:** Sie liegen auf Wikimedia Commons unter eigenen Lizenzen oder sind Marken. Gymprint übernimmt keine Logos.
- Art: Datei. Die Stammdaten (Name, Land, offizielle Website, Wikidata-ID) werden einmal von Hand bzw. per Skript übernommen und als Teil der Datendatei der Hersteller gepflegt (#132). Eine regelmäßige Abfrage ist nicht nötig. Die App fragt Wikidata nie selbst ab, daher gibt es kein Ziel auf der Freigabeliste.
- Format und Felder: `label` (Name), `P17` (Land), `P856` (offizielle Website), Wikidata-ID
- Authentifizierung und Abrufgrenzen: – (öffentliche SPARQL-Schnittstelle, nur beim Pflegen der Datei)
- Aktualisierung: mit jeder neuen Fassung der Datei, nach Bedarf
- Qualität: Gerätemodelle führt Wikidata praktisch nicht, nur Unternehmen. Deshalb taugt es nicht für den Modellkatalog.
- Aufwand: keiner in der App; Abruf beim Pflegen der Datei

### Matrix: eigene Modellliste

- Status: nutzbar (Freigabe durch Maurer am 06.12.2026, ADR 0117)
- Rechtsgrundlage: keine Vereinbarung mit Matrix. Eigene Zusammenstellung aus den öffentlichen Produktübersichten von matrixfitness.com (Stand 06.12.2026), beschränkt auf Modellname, Serie und Modellnummer. Gerätetyp, Ausschluss von Ablagen und Schreibweise sind eigene Arbeit. Übernommen werden keine Bilder, Beschreibungen, Datenblätter oder Gewichtsangaben.
- Bedingungen: Quellenangabe „Modellnamen: Matrix Fitness (eigene Zusammenstellung)“ · keine Weitergabe als Liste außerhalb von Gymprint · entfernen, wenn Matrix widerspricht
- Art: Datei
- Format und Felder: CSV nach der Vorlage, `docs/hersteller/matrix/matrix-produktliste.csv`; keine Spaltenzuordnung nötig. Gefüllt sind nur `article_number` (Modellnummer, bei Cardio und Group Training leer), `model_name`, `product_line`, `equipment_type` (englischer Name eines Gerätetyps aus `docs/daten/geraetetypen.json`), `status` und `external_id`.
- Authentifizierung und Abrufgrenzen: –
- Ziel für die Freigabeliste: –
- Aktualisierung: von Hand nach Bedarf, dann neuer Upload mit Probelauf
- Qualität: Modellnummern und Namen gegen die Produktseiten (06.12.2026); Gewichtsangaben gibt es nicht
- Aufwand für den Adapter: Datei-Adapter ohne Spaltenzuordnung
- Beispieldaten: nein

Umfang: alle Serien (Aura, Ultra, Versa, Go, G1, Magnum, Varsity, Xult), Cardio (Performance Plus, Performance, Onyx, Endurance, Lifestyle, T3xm, R3xm, Virtual Training Cycle) und Group Training (Training Cycles, Upper Body Cycles, S-Drive, S-Force, Rower, Connexus, Stretch Platform). Nicht enthalten sind reine Ablagen und Zubehör. Modelle ohne passenden Gerätetyp (z. B. Squat Lunge, Olympic Shoulder Bench, S-Drive, Connexus-Rigs) landen beim Abgleich als `unknown-type` in der Prüfliste.

### Life Fitness Halo: Geräteliste je Anlage

- Status: zurückgestellt
- Rechtsgrundlage: keine. Die Endpunkte `get_equipment_list` und die Anlageninfos gibt Life Fitness nur nach eigener Freigabe heraus, und das betroffene Studio muss zustimmen.
- Art: Schnittstelle (OAuth2 und API-Key)
- Inhalt: nur die vernetzten Geräte einer Anlage, ohne Gewichtsbereiche und Artikelnummern. Für den Modellkatalog reicht das nicht, für das Vorbefüllen eines Gyms wäre es hilfreich.
- Wieder aufnehmen, wenn Life Fitness eine Produktliste liefert (dann ergänzt Halo nur den Bestand) oder ein Studio ausdrücklich danach fragt.

### Nicht nutzbare Quellen

| Quelle | Warum nicht |
|---|---|
| Web- und PDF-Kataloge aller Hersteller | Als Datenbank geschützt (§ 87a ff. UrhG), Nutzungsbedingungen schließen das Auslesen aus. Kein Scraping (docs/02 §3.7.12). Einzelne Angaben dürfen Mitglieder selbst eintragen, das ist FA-HERST-06. |
| Technogym Mywellness, EGYM (Vendor APIs, Genius), Precor Preva | Schnittstellen für Trainingsdaten und Vernetzung, kein Modellkatalog; Zugang nur über Partnerverträge |
| Icecat, GS1 | Studiogeräte kaum enthalten, keine Trainingsmerkmale, GS1 kostenpflichtig |
| Offene Übungsdatenbanken (wger, free-exercise-db) | Nur allgemeine Gerätearten, keine Herstellermodelle; die Gerätearten deckt die Gerätetypen-Datei aus #132 ab |
| Händlerdaten (Händlerverträge) | Nur für Händler, keine Weitergabe an Dritte erlaubt |

## Beispieldaten

[`beispiel/beispielwerk-produktliste.csv`](beispiel/beispielwerk-produktliste.csv) ist eine **erfundene** Produktliste eines erfundenen Herstellers „Beispielwerk“ im Format der Vorlage. Sie dient #133 als Testdatei für den Datei-Adapter und deckt die Sonderfälle ab: Pfund statt Kilogramm, eingestelltes Modell, Körpergewicht ohne Bereich, mehrere Übungen und Verstellpunkte, ein Gerätetyp ohne Entsprechung in der Gerätetypen-Datei (`Hip Thrust Station Pro`). Daten echter Hersteller kommen nur ins Repository, wenn deren Vereinbarung es erlaubt. Einzige Ausnahme ist die eigene Modellliste von Matrix ohne Gewichtsangaben (ADR 0117). Das steht dann im Abschnitt der Quelle.

Das Format, das jeder Adapter erzeugt, beschreibt [`docs/formate/hersteller-zwischenform.schema.json`](../formate/hersteller-zwischenform.schema.json). `ManufacturerSourceFilesTest` prüft, dass Vorlage, Beispieldaten und Schema zusammenpassen.

## Ablauf, wenn eine Antwort kommt

1. Antwort und Vereinbarung beim Betreiber ablegen, Zeile in „Anfragen und Antworten“ nachtragen.
2. Bei Zusage: Abschnitt nach dem Muster anlegen und die Stichprobe machen. Erlaubt die Vereinbarung Testdaten, einen kleinen Auszug unter `beispiel/` ablegen.
3. In der Administration die Quelle als Datei-Quelle anlegen. Lizenzhinweis = Verweis auf den Abschnitt hier, Spaltenzuordnung aus „Format und Felder“. Dann Probelauf, Vorschau und Aktivieren (#133, #134).
4. Verlangt die Vereinbarung eine Quellenangabe, den Wortlaut als Quellenangabe der Quelle eintragen. Er erscheint am Gerät und unter „Hilfe und Rechtliches“ (ADR 0103).
5. Bietet ein Hersteller eine Schnittstelle oder einen Feed statt einer Datei an, entscheidet ein neues ADR über einen eigenen Adapter (Reihenfolge nach ADR 0103).
6. Endet eine Vereinbarung: Quelle in der Administration beenden (#134). Die Modelle der Quelle werden eingestellt und ihre Herstellerangaben gelöscht. Die Werte an den Gym-Geräten bleiben als Werte der Mitglieder erhalten (ADR 0103).
