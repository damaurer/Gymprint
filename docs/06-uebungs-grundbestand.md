# Gymprint – Übungs-Grundbestand

| | |
|---|---|
| Stand | 13.11.2026 |
| Datei | [`daten/uebungen-grundbestand.json`](daten/uebungen-grundbestand.json) |
| Umfang | 1.520 Übungen |
| Bezug | [Fachliche Anforderungen](01-fachliche-anforderungen.md) FA-EXER-01 und Abschnitt 5, Entscheidung E-51 |

Die Datei ist der Startbestand der gemeinsamen Übungsbibliothek. Vorgabe war: so viele Übungen wie möglich, ohne Obergrenze. Sie enthält nur Daten, keinen Programmcode.

## 1. Quellen und Lizenzen

| Quelle | Übungen | Lizenz | Was übernommen wurde |
|---|---|---|---|
| LOCALlift (eigener Bestand) | 133 | eigen | Namen, deutsche Beschreibungen, Zuordnungen; gelten als geprüft |
| free-exercise-db | 791 | Unlicense (Public Domain) | Namen, englische Beschreibungen, Muskeln, Equipment, Niveau |
| wger Workout Manager | 534 | CC-BY-SA 3.0 bzw. 4.0, vereinzelt CC0 (je Eintrag vermerkt) | nur Namen (englisch, teils deutsch), Muskeln und Equipment; **keine Beschreibungstexte** |
| Eigene Ergänzungen | 62 | eigen | Cardiogeräte, Intervallformen, gängige Studiomaschinen, Tragen, Ringe, Mobilität |

Jeder Eintrag trägt Quelle, Lizenz und, wo vorhanden, den Autor. Die App nennt Quellen und Lizenzen unter „Über Gymprint“. Ob die wger-Daten so genutzt werden oder ihre Beschreibungen zusätzlich unter CC-BY-SA übernommen werden, ist als E-55 offen. Diese Einordnung ist keine Rechtsberatung und sollte vor dem Start geprüft werden.

Weitere Quellen ließen sich aus der Arbeitsumgebung nicht abrufen oder sind nicht frei nutzbar. Die Bibliothek wächst danach durch Mitglieder und durch die Websuche des Agenten (FA-EXER-10 bis FA-EXER-15).

## 2. Aufbau eines Eintrags

| Feld | Inhalt |
|---|---|
| `id` | stabile ID mit Präfix `ex-`; die IDs aus LOCALlift sind unverändert, damit Importe alter Sicherungen passen |
| `nameDe`, `nameEn`, `aliases` | Anzeigenamen und weitere Bezeichnungen für die Suche |
| `category`, `movementPattern`, `equipment`, `muscleGroups`, `difficulty` | normierte Werte nach Abschnitt 5 der fachlichen Anforderungen; die erste Muskelgruppe ist die Hauptmuskelgruppe |
| `trackingType`, `allowedTrackingTypes`, `unilateral` | Standard-Erfassungsart, erlaubte Arten, Kennzeichen „einseitig“ |
| `descriptionDe`, `descriptionEn` | Beschreibung der Ausführung, soweit vorhanden |
| `source`, `sourceId`, `license`, `licenseAuthor` | Herkunft |
| `reviewStatus` | `geprueft` (LOCALlift) oder `ungeprueft` |
| `nameDeSource` | `quelle` (aus der Quelle) oder `uebersetzt` (für Gymprint übersetzt) |
| `descriptionDeSource`, `descriptionEnSource`, `descriptionDeDate`, `descriptionEnDate` | Herkunft je Beschreibung: `quelle`, `uebersetzt`, `generiert` (Stapellauf, ADR 0077) oder `redaktion`; fehlt das Feld bei vorhandenem Text, gilt `quelle`. Datum des Laufs |
| `descriptionGap` | `unsicher` (Modell kennt die Übung nicht sicher) oder `pruefung` (automatische Prüfungen zweimal nicht bestanden); die Übung steht in der Prüfliste |

## 3. Umfang

| Kategorie | Anzahl | | Erfassungsart | Anzahl |
|---|---|---|---|---|
| push | 349 | | Wiederholungen mit Gewicht | 863 |
| pull | 285 | | Wiederholungen mit Körpergewicht | 353 |
| mobility | 176 | | Halten auf Zeit | 213 |
| legs | 173 | | Ausdauer | 43 |
| conditioning | 162 | | Gewicht und Strecke | 24 |
| core | 148 | | Intervall | 16 |
| hinge | 91 | | Wiederholungen mit Unterstützung | 8 |
| olympic | 62 | | | |
| kettlebell | 51 | | | |
| calisthenics | 23 | | | |

123 Übungen sind als einseitig gekennzeichnet. Runden-Formate (AMRAP, EMOM) und Supersätze sind Planstrukturen und stehen deshalb nicht als eigene Übungen in der Datei.

## 4. Wie der Bestand entstanden ist

1. Die drei Quellen wurden in ein gemeinsames Schema überführt.
2. Dubletten wurden über normalisierte Namen zusammengeführt (Schreibweisen, Mehrzahl, Abkürzungen, Wortreihenfolge). Bei Dubletten gilt LOCALlift vor free-exercise-db vor wger; abweichende Namen bleiben als Alias erhalten. 277 Dubletten wurden so zusammengeführt.
3. Aus wger wurden 146 Einträge verworfen: Namen in anderen Sprachen, Platzhalter und offensichtliche Dubletten.
4. Kategorie, Bewegungsmuster und Erfassungsart wurden für fremde Quellen regelbasiert aus Name, Muskelangaben und Equipment abgeleitet.
5. 1.162 deutsche Namen wurden für Gymprint übersetzt; gängige englische Fachbegriffe (z. B. „Hammer Curl“, „Face Pull“) bleiben englisch, wie im Studio üblich.

## 5. Bekannte Lücken vor dem Start

| Thema | Stand | Vorgehen |
|---|---|---|
| Deutsche Beschreibungen | 133 vorhanden, 787 nur englisch, 600 ohne Beschreibung | Stapellauf (ADR 0077, Betriebshandbuch B5) übersetzt bzw. ergänzt, Prüfliste „Beschreibungen“ nach Nutzungshäufigkeit (E-56) |
| Prüfung | 1.387 Einträge ungeprüft | Übungsprüfung im Admin-Bereich, nach Nutzungshäufigkeit |
| Abgeleitete Zuordnungen | regelbasiert, mit Fehlern ist zu rechnen, vor allem bei wger-Einträgen ohne Muskelangabe | Stichproben, Korrektur in der Prüfung (E-57) |
| Schwierigkeit | bei 645 Einträgen leer | in der Prüfung ergänzen |
| Ähnliche Übungen | nahe Varianten sind bewusst getrennt geblieben; echte Dubletten mit sehr unterschiedlichen Namen können noch enthalten sein | Zusammenführen in der Prüfung |
| Animationen | alle Übungen: 16 eigene Clips (14 Kernübungen, Rumänisches Kreuzheben, Kniebeuge ohne Gewicht), alle übrigen über den Musterclip ihres Bewegungsmusters (26 Muster, 21 eigene Musterclips mit Gerätevarianten) | Clips je Übung in Chargen auf dem Volume, gerendert mit `tools/animation`, Format und Ablage nach ADR 0118 (FA-EXER-16) |

## 6. Gerätetypen

Die Equipment-Felder der Übungen sind die Grundlage der globalen Zuordnung zu Gerätetypen (#132, ADR 0104). Wer eine Übung hinzufügt oder ihr Equipment ändert, lässt danach `node tools/geraetetypen/vorschlag.mjs` laufen und entscheidet neue offene Fälle in `docs/daten/geraetetypen-offen.md`; die CI prüft, dass `docs/daten/geraetetypen-uebungen.json` aktuell ist.
