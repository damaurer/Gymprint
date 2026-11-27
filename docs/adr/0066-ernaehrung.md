# ADR 0066: Ernährung mit Tagesansicht, Einträgen, Wasser und Zielen

- Status: angenommen
- Datum: 27.11.2026
- Aufgabe: #93 (Schritt 70 von 115), Epic Ernährung
- Anforderungen: FA-NUTR-01 bis FA-NUTR-07 · FA-STAT-12 · docs/02 §3.3, §3.6 · docs/04 §5.10
- Bezug: ADR 0023 (Synchronisation) · ADR 0024 (lokale Datenbank) · ADR 0025 (Abgleich) · ADR 0027 (Datenauskunft) · ADR 0049 (Dashboard) · ADR 0052 (Statistik-Bildschirm)

## Kontext

Die Person trägt ein, was sie isst und trinkt, und sieht gegen ihre Tagesziele, was übrig ist. Das muss offline gehen, kurz nach Mitternacht am richtigen Tag landen und auf zwei Geräten zugleich funktionieren. Bei Wasser ist das heikel: Tippen zwei Geräte offline je einmal „+250 ml“, soll danach 500 ml stehen, nicht 250 ml. Mit „neuester gewinnt“ ginge eine der beiden Eingaben verloren. Außerdem sollen vergangene Tage gegen das Ziel zählen, das damals galt, nicht gegen das heutige.

## Entscheidung

### Modul `nutrition`

Drei Entitäten, alle `OwnedEntity` und nur über die Synchronisation geschrieben (keine eigenen REST-Endpunkte zum Schreiben):

- `nutrition-goals` (Tabelle `nutrition_goals`): je Person eine Zeile mit der Profil-ID als ID. Kalorien (500 bis 10.000), Protein, Kohlenhydrate und Fett in g (0 bis 1.000) und Wasser in ml (0 bis 10.000). „Neuester gewinnt“ je Feld. Ohne gespeicherte Ziele gelten Startwerte (2.500 kcal, 180 g, 280 g, 75 g, 3.000 ml).
- `nutrition-day` (Tabelle `nutrition_day`): je Person und Kalendertag eine Zeile mit Wasser (`water_ml`) und der Momentaufnahme der Ziele (`goal_*`). Die ID ist aus Person und Datum abgeleitet (UUIDv8 aus SHA-256 über `gymprint/nutrition-day/{Profil-ID}/{Datum}`, `NutritionIds.day` bzw. `nutritionDayId`). So erzeugen zwei Geräte offline dieselbe ID, und es entsteht nie ein zweiter Tag. Der Server lehnt andere IDs mit 404 ab. Das Datum ist nach dem Anlegen nicht änderbar, Tage werden nie gelöscht (nur mit dem Konto).
- `food-entry` (Tabelle `food_entry`): Bezeichnung (1 bis 80 Zeichen), Kalorien (0 bis 10.000), Makros in g mit einer Nachkommastelle (leer erlaubt), Mahlzeit (`breakfast`, `lunch`, `dinner`, `snack`), Zeitpunkt, Favorit und Datum. „Neuester gewinnt“ je Feld, Löschen gewinnt. Beim Speichern legt der Server den Tag an, falls er fehlt, und hängt den Eintrag an ihn.

### Wasser als Zähler (`ConflictRule.COUNTER`)

Neue Konfliktregel für Zähler. Das Gerät sendet für `nutrition-day` nur `waterDeltaMl`, also die Differenz (negativ für „Rückgängig“). Der Server addiert sie und begrenzt auf 0 bis 50.000 ml. Doppelt gesendete Operationen addiert er nicht zweimal, das sichert der Idempotenzschlüssel der Warteschlange (ADR 0023).

Im Client beschreibt `COUNTER_FIELDS` (`core/offline/local-db.ts`) je Entität, welches Patch-Feld eine Differenz ist und auf welches Feld sie wirkt. `LocalStore.write` schreibt lokal den neuen Wert (`waterMl`), in die Warteschlange aber die Differenz. Kommt ein Serverstand an (Quittung, Änderungsfolge, Erstbefüllung), übernimmt `SyncService.applyServer` den Wert des Servers und rechnet die noch nicht bestätigten eigenen Differenzen dazu. Zähler-Entitäten werden nicht zusammengefasst (`COALESCED_ENTITIES`), jede Differenz bleibt eine eigene Operation.

### Tage und Zeitzone

Der Kalendertag eines Eintrags kommt vom Gerät, in dessen Zeitzone (`calendarDay`). Ein Eintrag um 00:15 Uhr in Berlin gehört zum neuen Tag, auch wenn es in UTC noch der alte ist. Der Server übernimmt das Datum, rechnet „heute“ für die Ziele aber in der Zeitzone des Profils (UTC, wenn keine gesetzt ist).

### Ziele als Momentaufnahme

Ein neuer Tag bekommt beim Anlegen die aktuellen Ziele. Ändert die Person ihre Ziele, übernehmen der heutige und spätere Tage die neuen Werte (`NutritionDays.followGoals`), vergangene behalten ihre. Eine eigene Tabelle mit Zielversionen wäre genauer, bringt hier aber nichts: Jeder Tag mit Daten hat eine Zeile, auf der die Momentaufnahme stehen kann. Die Spalten schreibt nur der Server. Im Client gilt für Tage ohne Momentaufnahme und für heute und später das aktuelle Ziel (`goalsFor`). Das Gerät sendet beim Speichern nur die geänderten Ziele, sonst überschriebe ein unveränderter Wert die neuere Änderung eines anderen Geräts.

### Statistik und Dashboard

- `GET /api/statistics/nutrition?period=…` liefert je Tag mit Einträgen oder Wasser die Summen und die Ziele dieses Tages, dazu die aktuellen Ziele. Die Antwort kommt aus `NutritionStatistics` (Modul `nutrition`), der Endpunkt liegt bei den übrigen Statistik-Endpunkten.
- Die Karte „Ernährung“ (`gp-statistics-nutrition`) zeigt Kalorien je Tag gegen das aktuelle Ziel als Linie. In der Kernaussage zählt jeder Tag gegen sein damaliges Ziel. Die Karte steht im Bereich der Diagramme, wird erst im sichtbaren Bereich geladen (`@defer (on viewport)`) und erscheint nur mit Daten.
- Auf dem Desktop (ab 1.200 px) zeigt die Startseite die kompakte Übersicht `gp-nutrition-today` (übrige Kalorien, Wasser, Link zur Ernährung). Sie liest lokal, steht also offline.

### Oberfläche

Bildschirm `/nutrition` (`features/nutrition`): Tag in der URL (`?day=`, nie nach heute; ohne `?day=` folgt die Seite nach Mitternacht dem neuen Tag), Pfeile und Wischen (nur Touch und Stift), übrige Kalorien als Hero-Kennzahl, Makros, Wasser mit den Schritten 250, 500, 750 und 1.000 ml (auch über das Ziel hinaus) und „Rückgängig“ für den letzten Schritt, Einträge nach Mahlzeit, „Häufig“ und „Eintrag hinzufügen“. Tablet zwei Spalten, Desktop zusätzlich „Letzte Tage“. Die Tagesziele öffnet ein Symbol in der Kopfzeile (`*gpHeaderAction`), denn die Seite hat sonst kein Menü.

- Eintragen und Bearbeiten im Bottom Sheet `NutritionEntrySheet`. Die Mahlzeit ist nach Uhrzeit vorbelegt (`mealForTime`), Zahlenfelder nehmen Komma und Punkt.
- Löschen zeigt eine Meldung mit „Rückgängig“. Das legt den Eintrag mit neuer ID wieder an, weil auf dem Server Löschen gewinnt.
- „Häufig“ (FA-NUTR-07) rechnet das Gerät aus den eigenen Einträgen (`frequentFoods`). Favoriten stehen vorn und erscheinen ab einem Eintrag, andere ab zwei gleichen (Bezeichnung ohne Groß- und Kleinschreibung plus Kalorien). Ein Tippen trägt den Eintrag für den gezeigten Tag erneut ein.

### Datenauskunft

Abschnitt `nutrition` (`UserDataOrder.NUTRITION`, vor den Übungen) mit den Typen `goals`, `day` und `entry`, im Client über `nutritionExportSection` auch offline. Der Import ergänzt: Tage und Einträge mit fremder ID bekommen eine neue, Ziele werden übernommen. Die Kontolöschung entfernt Einträge, Tage und Ziele.

## Abweichungen vom Issue

- Wasser wird nicht gesetzt, sondern als Differenz gesendet. Nur so kommen die Eingaben zweier Geräte zusammen (Abnahmekriterium).
- Statt eigener REST-Endpunkte für Tag, Eintrag und Ziele läuft alles über die Synchronisation, wie bei den übrigen Fachdaten. Lesen geht über die lokale Kopie, die Statistik über `/api/statistics/nutrition`.
- Die Ziele öffnet ein Symbol in der Kopfzeile, nicht ein Menüeintrag.
- Legen zwei Anfragen denselben Tag im selben Moment an, schlägt eine am eindeutigen Schlüssel fehl. Das Gerät versucht es beim nächsten Abgleich erneut, dann besteht der Tag schon.

## Folgen

- Weitere Zähler (etwa Schritte) tragen sich in `COUNTER_FIELDS` ein und nutzen im Server `ConflictRule.COUNTER`.
- Der KI-Trainer (`get_nutrition_summary`) kann `NutritionStatistics.days` nutzen.
- Ein Lebensmittelkatalog oder Barcodes sind nicht Teil dieser Aufgabe.
