# ADR 0093: Übersicht, Verlauf und Verwaltung der Kontrahenten

- Status: angenommen
- Datum: 28.11.2026
- Aufgabe: #120, Epic Kontrahenten-Modus (#19)
- Anforderungen: FA-RIVAL-16 bis FA-RIVAL-18, FA-RIVAL-20, FA-RIVAL-25, E-69 (90 Tage), TNFA-05 · docs/02 §3.8a · docs/04 §5.3, §5.21 · Benutzerhandbuch 11.16, 11.17
- Bezug: ADR 0088 (Modul, Zugriff) · ADR 0089 (Verbindungen) · ADR 0091 (Mitteilungen, `rival_delivery`) · ADR 0092 (Reaktionen) · ADR 0024/0025 (Warteschlange, Lese-Cache)

## Kontext

Bis #119 zeigte `/rivals` nur eine einfache Liste der eingegangenen Mitteilungen (`RivalFeed`, `GET /api/rivals/events`), nur online. #120 bringt die eigentliche Übersicht nach den Artboards `Kontrahenten`, `KontrahentDetail`, `KontrahentenAlle`, `KontrahentenPausiert`, `KontrahentenLeer`, `KontrahentenDesktop`, die Sheets zum Melden, Beenden und Blockieren, die Dashboard-Karte und den Zähler „ungelesen“. Aus den Prüfungen von #118 und #119 waren offen: Beenden einer Verbindung muss die Zustellungen zwischen beiden löschen (FA-RIVAL-18), und die Reaktionsauswahl soll mit der Übersicht offline vorliegen, auch für Mitteilungen, deren Blatt nie online offen war.

## Entscheidung

### Server (`RivalContactService`, `RivalResource`)

- `GET /api/rivals/contacts`: Kontrahenten nach letzter Aktivität (Mitteilung oder Verbindung), je Person Name, Vorname, verbunden seit, letzter Start mit Plan, pausiert und eigene Stummschaltung; dazu `max` und `incoming`, die Zeitpunkte der jüngsten 100 eingegangenen Mitteilungen und Reaktionen (Grundlage für „ungelesen“ ohne Inhalte).
- `GET /api/rivals/contacts/{id}`: dazu der Wochenvergleich (Trainingsstarts und Bestleistungen beider seit Montag in der Zeitzone der ansehenden Person, FA-RIVAL-25). Nicht verbunden = 404.
- `GET /api/rivals/history?language&rival&before&limit`: gemeinsamer Verlauf der letzten 90 Tage, neueste zuerst, Seiten über einen Schlüssel `"<Zeitpunkt>_<ID>"`. Eigene Mitteilungen stehen als ganzer Satz mit „Du“ (`own.*` in `i18n/rival*.properties`, gefiltert auf das, was beim Gegenüber ankam) mit den lesbaren Reaktionen darauf; fremde tragen Absender, Text, die eigene Reaktion und die **fertige Reaktionsauswahl** in der Fassung der empfangenden Person (`RivalReactionOptions`, je Absender und Anlass einmal berechnet). Rohe Vorlagen und die Fassung verlassen den Server weiterhin nie.
- Stummschalten über die Warteschlange: synchronisierte Entität `rival-mute` (ID = andere Person, Version = `updated_at` in Millisekunden, `RivalMuteSyncHandler`, `FIELD_LATEST_WINS`, Patch genau `{muted}`; nicht verbunden = `DISCARDED`). Beim Verbinden meldet `RivalPairingService` `CREATED` für beide, beim Beenden, Blockieren und Widerruf `DELETED`. Die Gegenseite erfährt davon nichts; der Versand prüfte die Stummschaltung schon (ADR 0091).
- Lesestand als ein Zeitpunkt `rival_profile.read_at` über die bestehende Entität `rival-profile` (`readAt`, nur vorwärts). Ungelesen rechnet der Client aus `incoming` und `readAt`; so gilt „gelesen“ auf allen Geräten.
- Beenden (`DELETE /api/rivals/contacts/{id}`) und Blockieren (`POST …/block`, Status `blocked`, `blocked_by`) nur online. Beide löschen zuerst über `eraseBetween` alle Reaktionen zwischen den beiden (mit `DELETED` für `rival-reaction`) und alle Zustellungen in beide Richtungen; die Mitteilungen selbst bleiben für andere Kontrahenten. Danach ist der gemeinsame Verlauf auf beiden Seiten leer, die andere Seite bekommt keine Nachricht. Beide sperren zuerst die Verbindung (`for update`); das Anlegen von Zustellungen (`listConnectedShared`) und Reaktionen (`connectedShared`) hält sie mit `for share`, damit keine Zustellung oder Reaktion an einem gleichzeitigen Beenden vorbei entsteht. Freigeben (`DELETE /api/rivals/blocked/{id}`) nur für eigene Sperren; danach verbinden nur wieder persönlich.
- Melden (`POST /api/rivals/contacts/{id}/report`): Anlass aus `unwanted`, `reactions`, `name`, `other`, optional bis 500 Zeichen Beschreibung, optional danach beenden (Vorgabe im Sheet: an). Erlaubt bei bestehender Verbindung oder eigener Sperre, höchstens zehn je Tag und Person (429 `error.rival.reportLimit`). Tabelle `rival_report` (meldende Person bei Kontolöschung geleert, Meldungen über eine gelöschte Person mit ihr gelöscht); die Liste für die Administration kam mit #121 (ADR 0094). Im Export als Abschnitt `rivalReport` (eigene Meldungen ohne IDs der gemeldeten Person). Protokolliert wird nur, dass eine Meldung einging.
- `GET /api/rivals/events` entfällt; der Verlauf ersetzt ihn.

### Client (`RivalOverviewService`, `features/rivals`)

- Kontrahenten und die erste Seite des Verlaufs (je Sprache und Filter) liegen 90 Tage im Lese-Cache (`rivals:contacts`, `rivals:history:<Sprache>:<Person|all>`), damit Übersicht, Detail und Dashboard-Karte offline lesbar sind („Offline: Stand vom letzten Laden“). Weitere Seiten nur online.
- Die Auswahl aus dem Verlauf legt `RivalReactionService.remember` in denselben Lese-Cache wie das Blatt (`rival-reaction-options/<Mitteilung>/<Sprache>`, Prüf-Fix #119). Damit wählt das Reaktionsblatt offline auch für Mitteilungen, die nur im Verlauf geladen wurden.
- Stummschalten schreibt sofort lokal (`rival-mute`, neue Tabelle in `local-schema.ts` Version 24), die Anzeige folgt dem Spiegel (`withLocalMutes`). Beenden, Blockieren, Melden und Freigeben sind online-only; danach verschwindet die Person sofort aus der Liste, ihr gefilterter Verlauf und die Reaktionsauswahl zu ihren Mitteilungen aus dem Lese-Cache, im Verlauf aller bleiben nur Einträge ohne sie (`withoutRival`). Fehlt beim Laden eine Person, die vorher in der Liste stand (die andere Seite hat beendet), geschieht dasselbe.
- Übersicht `/rivals`: Reihe nach Aktivität mit Zustand als Form und Text (Ring „gestartet“ in der letzten Stunde, Punkt „heute trainiert“, gedämpft „pausiert“, Glocke „stumm“), ab zehn Kontrahenten „Alle“ (`/rivals/all`, durchsuchbar). Antippen filtert den Verlauf, „Details“ führt zu `/rivals/:id`. Pausiert: Band mit „Einschalten“, Reagieren und Hinzufügen gesperrt, Verlauf lesbar. Ohne Kontrahenten der leere Zustand mit „Kontrahent hinzufügen“. Pushes öffnen weiter `?event=` (Reaktionsblatt) und `?reaction=` (Hervorhebung). Nach dem Verbinden geht es zur Übersicht (`AFTER_CONNECT`).
- Öffnen der Übersicht setzt den Lesestand; Punkt am Home-Symbol und Zähler in der Seitenleiste (`ShellStateService.rivalsUnread`) setzt `RivalOverviewService.start` aus `unreadCount`, nur bei eingeschaltetem Modus.
- Dashboard-Karte `gp-rival-card` nur bei eingeschaltetem Modus: jüngste fremde Mitteilung mit „Reagieren“ (führt zur Übersicht mit dem Blatt), darunter bis zu fünf Kreise und „+n“; ohne Mitteilung in sieben Tagen nur die Kreise; ohne Kontrahenten nur „Kontrahent hinzufügen“ (docs/04 §5.3).
- Blockierte Personen unter `/rivals/blocked` (aus den Einstellungen), nur online.

## Abweichungen

- Melden: Anlässe nach dem Artboard `KontrahentMelden` (vier statt der drei aus docs/04 §5.21), dazu optional Beschreibung und „Verbindung danach beenden“.
- Desktop: kein eigenes rechtes Panel, sondern zwei Spalten in der Seite (Kontrahenten links, Verlauf rechts) ab Stufe L; das Detail ist eine eigene Seite mit Zurück.
- Beendet die andere Seite die Verbindung, verschwindet der gemeinsame Verlauf aus dem Lese-Cache erst beim nächsten Laden mit Netz.
- Der Wochenvergleich braucht Netz; offline zeigt das Detail Kopf und Verlauf aus dem Lese-Cache.

## Folgen

- Neue Tabelle `rival_report` und Spalte `rival_profile.read_at` (`rival-0005-rival-overview`), beide in `RivalDataEraser` bzw. im Export berücksichtigt.
- `RivalContactIT` prüft Übersicht, Filter, fremde IDs (404), Wochenvergleich, Seiten, das Löschen zwischen beiden beim Beenden und Blockieren, Freigeben, Stummschalten über die Warteschlange, Lesestand und Meldungen.
- Die Administration der Meldungen und Reaktionsvorlagen kam mit #121 (ADR 0094).
