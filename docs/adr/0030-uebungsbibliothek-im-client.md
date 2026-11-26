# ADR 0030: Übungsbibliothek im Client: Spiegelung, Offline-Suche und Detail

- Status: angenommen
- Datum: 26.11.2026
- Aufgabe: #55 (Schritt 32 von 115), Epic #7 Übungsbibliothek
- Anforderungen: FA-EXER-01, FA-EXER-03, FA-EXER-04 · E-55
- Bezug: docs/01 §4.7, §5 · docs/02 §3.6, §3.10 · docs/04 §5.9, §9 · ADR 0024 (lokale Datenhaltung), ADR 0025 (Synchronisation im Client), ADR 0029 (Bibliothek auf dem Server)

## Kontext

Die gemeinsame Bibliothek (1.520 Übungen) muss im Gerät liegen und offline während der Eingabe durchsuchbar sein, Ziel unter 30 ms je Eingabe auf einem Mittelklasse-Smartphone. Der Server liefert dafür seit #54 eine Version und einen Gesamtabzug mit `ETag` (ADR 0029).

## Entscheidung

### Spiegelung

- Neue lokale Tabelle `exerciseLibrary` (Schema-Version 4, Schlüssel `id`, eindeutiger Index `slug`) in der Datenbank der Person, Stand in `meta` unter `exerciseLibrary` (Version, Fassung, Zeitpunkt der letzten Prüfung, Anzahl).
- `ExerciseLibraryService` (`core/exercises`) prüft beim Öffnen der Datenbank, nach jeder Wiederverbindung und beim Aufruf der Bibliothek (höchstens alle fünf Minuten) `GET /api/exercises/library-version`. Nur wenn die Version von der gespiegelten abweicht oder nichts gespiegelt ist, lädt er `GET /api/exercises/library` (mit `If-None-Match` der gespiegelten Version; gzip handelt der Browser aus) und ersetzt Tabelle und Stand in **einer** Transaktion. Suche und Pläne sehen so nie eine halbe Bibliothek; bricht der Download ab, bleibt die alte Fassung.
- Die Tabelle ist ein **Lesespiegel** des Servers wie die Daten aus `GET /api/sync/changes`: Sie wird nicht über `LocalStore.write` und die Warteschlange geschrieben, weil die Person sie nicht ändert. Eigene Übungen (#56) kommen über die normale Synchronisation in eine eigene Tabelle `exercise`.
- Der Spiegel liegt in der Datenbank der Person, nicht in einer gemeinsamen Datenbank aller Konten. Er wird mit den übrigen lokalen Daten gelöscht und nach einem Kontowechsel neu geladen (etwa 0,3 MB komprimiert). Eine zweite Datenbank hätte eigene Migrationen und eine eigene Löschregel gebraucht.
- Fehler zeigt die Bibliothek als Hinweis „Stand vom …“; der Spiegel bleibt nutzbar. Ist noch nichts gespiegelt, erklärt ein leerer Zustand, dass einmal Verbindung nötig ist.

### Offline-Suche

- Eigener Index im Speicher (`ExerciseSearchIndex`, etwa 150 Zeilen) statt einer Bibliothek wie MiniSearch: Die Anforderungen (Umlaut-Faltung wie auf dem Server, Teilwörter, Tippfehler) brauchen ohnehin eigene Normalisierung, und ein zusätzliches Paket hätte Prüfung, Lizenz und Größe gekostet.
- Normalisierung `normalizeSearchText` wie `ExerciseSearchText` auf dem Server (Testfälle aus `ExerciseSearchTextTest`): klein, `ß` → `ss`, `ä` → `ae`, ohne Akzente, Satzzeichen als Leerzeichen. Der Index enthält Wörter der Namen beider Sprachen und der Aliasnamen in beiden Schreibweisen (`ä` → `ae` und `ä` → `a`).
- Jedes Wort der Anfrage muss vorkommen: genau, als Wortanfang, als Teilwort (ab drei Zeichen, „beuge“ findet „Frontkniebeuge“) oder mit Tippfehler (ab vier Zeichen einer, ab acht zwei; Damerau-Levenshtein, auch gegen den Wortanfang). Die Anfrage wird gegen die Wortliste geprüft (einige Tausend Wörter), nicht gegen jede Übung.
- Rangfolge: Summe der Worttreffer, dann voller Name oder Namensanfang in der App-Sprache, dann in der anderen Sprache, dann kürzerer Name, dann alphabetisch. Ohne Suchtext nach Name in der App-Sprache.
- Sichtbar wie auf dem Server: aktiv, nicht abgelehnt, nicht zusammengeführt. Das Detail zeigt auch deaktivierte und zusammengeführte Übungen, weil Pläne und Historie auf sie zeigen.
- Messung: Der Test `exercise-search.spec.ts` sucht im echten Grundbestand eine Folge typischer Eingaben (Tippen von „kniebeuge“ Zeichen für Zeichen, Tippfehler, zwei Wörter). Der Test verlangt im Mittel unter 10 ms je Eingabe, ein Drittel des Budgets, als Reserve für langsamere Geräte. Der E2E-Test `exercises.e2e.ts` sucht im Flugmodus nach „Kniebeuge“, „kniebeuge“ und „squat“ und prüft im Netzwerkprotokoll, dass der Gesamtabzug nach einem Neuladen nicht erneut geladen wird.

### Bildschirme

- `Bibliothek` (`/exercises`): Suchfeld, wischbare Reihe aus der Schaltfläche „Filter“ (Sheet mit Muskelgruppe, Equipment, Schwierigkeit, Kategorie), den groben Muskelgruppen als Schnellfilter und den übrigen gewählten Filtern als entfernbare Chips. Innerhalb eines Filters oder-verknüpft, untereinander und-verknüpft (wie ADR 0029). Grobe Muskelgruppen nach docs/01 §5 (`MUSCLE_FILTERS`); Unterarme, Nacken und Ganzkörper gehören zu keiner und sind über die Suche erreichbar.
- Liste virtualisiert mit `cdk-virtual-scroll-viewport` und `scrollWindow` (feste Zeilenhöhe 76 px), Zeilen mit `aria-setsize` und `aria-posinset`, weil nur ein Ausschnitt im DOM steht.
- Herkunftskennzeichen als Text (docs/04 §5.9): „geprüft“ (mit Häkchen), „ungeprüft“ (Grundbestand), „Mitglieder, ungeprüft“, „Trainer, ungeprüft“; „eigen“ kommt mit #56.
- `UebungDetail`: Auf dem Smartphone öffnet die Liste das Detail als Sheet (Artboard), Suche und Scrollposition bleiben. Ab 900 px (Stufe L) steht es rechts neben der Liste unter `/exercises/:id` (Muster `gp-list-detail`, docs/04 §4.2), damit Links und Neuladen funktionieren; ein direkter Link auf dem Smartphone zeigt es als eigenen Bildschirm. Beschreibung in der App-Sprache, sonst die andere Sprache mit Kennzeichnung und `lang`-Attribut. Fehlt eine Übung im Spiegel, fragt das Detail `GET /api/exercises/{id}`.
- `BibliothekLeer`: Satz mit dem Suchtext und „Suche und Filter zurücksetzen“. Die beiden großen Schaltflächen „Trainer fragen“ (#102) und „Selbst anlegen“ (#56) sowie die schwebende Schaltfläche „Neue Übung“ kommen mit diesen Aufgaben; bis dahin gäbe es kein Ziel.
- Das Artboard für Desktop zeigt die Filter wie auf Tablet als Chip-Reihe; die Seitenspalte aus docs/04 §5.9 („Größer“) entfällt zugunsten des Artboards.
- Übersetzungen der normierten Werte liegen im Bereich `exercises` (`exercises.value.<feld>.<wert>`); Pläne und Training melden den Bereich mit `withAreaTranslations('exercises')` an.

### Über Gymprint

- Einstellungen → Hilfe und Rechtliches → „Über Gymprint“ (`/settings/about`): Quellen der Übungen aus `GET /api/exercises/sources` mit Anzahl je Lizenz und Link auf den Lizenztext, Umfang je Quelle (wger nur Namen und Zuordnungen, Urheber je Übung im Detail), Schriften (Inter, Space Grotesk, SIL OFL 1.1) und Symbole (eigene Gestaltung, ADR 0008). Die Quellen liegen danach ein Jahr im Lese-Cache, damit die Seite auch offline vollständig ist.

## Folgen

- #56 legt die Tabelle `exercise` für eigene Übungen an (neue Schema-Version), nimmt sie in Index und Liste auf („eigen“) und ergänzt „Selbst anlegen“ und „Neue Übung“.
- #59 und #60 nutzen `ExerciseLibraryService.exercises()` und `ExerciseSearchIndex` für die Übungsauswahl.
- #71 und #79 füllen die vorgesehenen Plätze im Detail (Übungseinstellungen, Verlauf mit „Zuletzt“ und „Bestes Set“).
- #102 ergänzt „Trainer fragen“ im leeren Zustand.
- Umgesetzt mit #56 in ADR 0031: lokale Tabelle `exercise` (Schema-Version 5), Kennzeichen „eigen“, „Neue Übung“ und „Selbst anlegen“.
