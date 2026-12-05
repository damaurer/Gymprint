# ADR 0089: Kontrahenten verbinden per QR-Code und Zahlencode (Server)

- Status: angenommen
- Datum: 28.11.2026
- Aufgabe: #116, Epic Kontrahenten-Modus (#19)
- Anforderungen: FA-RIVAL-04, FA-RIVAL-05, FA-RIVAL-06, FA-RIVAL-07, FA-RIVAL-19, FA-RIVAL-26 · E-68, E-70 · Abnahmekriterien 29 (Verbinden) und 30 (Serverteil) · Klärung #23 Punkt 1
- Bezug: ADR 0088 (Modul, Einwilligung, `RivalAccessPolicy`) · ADR 0071 (Ereignisstrom des Trainers) · ADR 0006 (Ratenbegrenzung)

## Kontext

Kontrahenten verbinden sich nur persönlich: Eine Person zeigt einen QR-Code, die andere scannt ihn, beide bestätigen innerhalb von 2 Minuten. Eine PWA kann Screenshots nicht sperren (E-70); ein Screenshot muss deshalb wertlos sein. Der Zahlencode ist der Ersatz ohne Kamera und darf sich nicht erraten lassen. Der Client folgt in #117.

## Entscheidung

### Daten (Liquibase `rival/0002-rival-pairing.yaml`, JDBC-Stores statt Entitäten)

- `rival_connection` (`RivalConnectionStore`): gemeinsame Daten zweier Personen, daher keine `OwnedEntity` und kein `owner_id`. `person_a` ist immer die kleinere UUID in der Ordnung von PostgreSQL (`RivalConnectionStore.order` vergleicht die Textform, nicht `UUID.compareTo`), Prüfregel `person_a < person_b`, eindeutiger Index `ux_rival_connection_person_a_person_b`. Status `confirmed` oder `blocked` (mit `blocked_by`, ab #120), `muted_by_a`/`muted_by_b` für #120.
- `rival_pairing_token` (`RivalPairingStore`): Art `qr` oder `code`, nur `value_hash` (SHA-256 über `<art>:<wert>`), `expires_at`; nach dem Einlösen ist die Zeile der **Vorgang** (Vorgangs-ID = Token-ID) mit `scanner_id`, `confirm_deadline`, `owner_confirmed_at`, `scanner_confirmed_at` und `outcome` (`connected`, `not_connected`; leer = offen).
- Zusätzlich zum Datenmodell aus docs/02 §3.3: `rival_pairing_display` (eine Anzeige des eigenen Codes: Beginn, Ende) und `rival_pairing_failure` (Fehlversuche beim Zahlencode). Beide tragen die Ratenbegrenzung in der Datenbank statt im Speicher (ADR 0006 zählt je Instanz), damit sie auch mit zwei Instanzen hält und einen Neustart übersteht.

### Ablauf (`RivalPairingService`, `/api/rivals/pairing`)

1. **Anzeigen:** `POST /displays` beginnt eine Anzeige (höchstens 10 je Stunde, sonst 429 mit `Retry-After`; laufende Anzeigen der Person enden) und liefert QR-Token (128 Bit aus `SecureRandom`, base64url, 15 Sekunden), Zahlencode (sechsstellig, 60 Sekunden) und das Ende der Anzeige (5 Minuten). `POST /displays/{id}/token` holt den nächsten QR-Token; es bleiben höchstens zwei gültig (der neueste bisherige für einen Scan im Augenblick des Wechsels und der neue). Einen neuen Zahlencode gibt es erst, wenn der alte in weniger als 3 Sekunden abläuft; sonst ist `code` leer, weil der Server ihn nur als Prüfsumme kennt. Kein Token und kein Code gilt über das Ende der Anzeige hinaus. Nach dem Ende 409 `rival-pairing-display-ended` („Antippen zum Fortsetzen“). `DELETE /displays/{id}` macht alle Token sofort ungültig (Ausblenden bei `visibilitychange` in #117).
2. **Einlösen:** `POST /redeem` mit `token` oder `code` im Body, nie in der URL (der QR-Code trägt `https://<host>/rivals/connect#<token>`). Geprüft: Einwilligung und eingeschalteter Modus der scannenden Person (`requireActive`, sonst 403/409 wie in ADR 0088), Gültigkeit und einmalige Verwendung (sonst 410 `rival-pairing-expired`), beim Zahlencode genau ein offener passender Code (sonst ebenfalls 410 und ein Fehlversuch; 5 je 10 Minuten, danach 429), dann `isActive` der zeigenden Person, bestehende Verbindung (409 `rival-already-connected`) oder Sperre, die eigene Person und die Höchstzahl auf beiden Seiten (409 `rival-limit-reached`, `gymprint.rival.max-rivals`, Standard 100). Gegenseite pausiert, ausgeschlossen, ohne Einwilligung oder blockiert ergibt immer dasselbe 409 `rival-pairing-unavailable`, damit der Grund nicht erkennbar ist. Gesperrt wird immer erst die Anzeige, dann das Token (wie beim Wechsel und Beenden), beim Zahlencode vorher das Kontrahentenprofil der scannenden Person, damit parallele Versuche die Zählung nicht überholen. Danach ist das Token verbraucht, alle anderen offenen Token der zeigenden Person sind gelöscht und ihre Anzeige beendet. Antwort: Vorgang, Name der zeigenden Person, Frist.
3. **Bestätigen:** `POST /{id}/confirm` von beiden innerhalb von 2 Minuten (sonst 410 `rival-pairing-deadline`, auch wenn der Vorgang schon verworfen ist). Mit der zweiten Bestätigung werden die beiden `rival_profile`-Zeilen in fester Reihenfolge gesperrt, alles erneut geprüft und die Verbindung mit `on conflict do nothing` angelegt; eine schon bestehende Verbindung (zweiter gleichzeitiger Vorgang, zweite Instanz) zählt als Erfolg. `POST /{id}/decline` verwirft den Vorgang. `GET /{id}` liefert den Stand (`pending`, `connected`, `not_connected`, `expired`) nur den beiden Beteiligten, allen anderen 404.
4. **Ereignisstrom:** `GET /events` (SSE je Person, Heartbeat alle 15 Sekunden, höchstens 8 Minuten): `scanned` an die zeigende Person (Vorgang, Name, Frist), `confirmed` an die Gegenseite, `connected` an beide, `not-connected` an die Gegenseite bzw. bei Fristablauf an beide, ohne Grund. Ereignisse sind `RivalPairingNotice` und gehen erst nach dem Commit hinaus; die Ströme liegen wie die Läufe des Trainers im Speicher der Instanz (`RivalPairingStream`), ein verpasstes Ereignis liest der Client über `GET /{id}` nach. Der Fristablauf meldet sich über einen Zeitgeber im Dienst.
5. **Aufräumen:** `RivalPairingCleanupJob` stündlich mit ShedLock (`gymprint.rival.pairing.cleanup-cron`): abgelaufene und verbrauchte Token, Vorgänge nach der Frist, Anzeigen nach einer Stunde, Fehlversuche nach 10 Minuten. Seit #125 Aufbewahrungsregel `rival-pairing` im stündlichen Teil des gemeinsamen Laufs (ADR 0098).

### Weitere Folgen

- `RivalAccessPolicy.canRead` gilt jetzt auch für bestätigte Verbindungen (eine Sperre ist keine); ein drittes Mitglied sieht von beiden nichts.
- `RivalDataEraser`: Widerruf löscht bestätigte Verbindungen und alle Token und Vorgänge der Person (die Gegenseite eines offenen Vorgangs erhält nach dem Commit `not-connected`; `RivalPairingStream` hört deshalb als `@TransactionalEventListener`) (Sperren, Anzeigen und Fehlversuche bleiben bis zum Aufräumen, damit Widerruf und neue Einwilligung keine Grenze zurücksetzen); die Kontolöschung löscht alles, auch Sperren gegen die Person.
- Export (Abschnitt `rival`, Typ `rivalConnection`): je Kontrahent nur Name und „verbunden seit“; der Import stellt keine Verbindung her. Übersicht `GET /api/rivals` zählt Kontrahenten und blockierte Personen.
- Metriken ohne Personenbezug: `gymprint.rival.pairing` (`outcome` `started`, `redeemed` mit `via`, `connected`), `gymprint.rival.pairing.failed` (`reason`), `gymprint.rival.pairing.code_failures`, `gymprint.rival.pairing.code_rate_limited`.
- Grenzen als Konfiguration unter `gymprint.rival.pairing` (`RivalProperties.Pairing`); die Höchstzahl wird mit #121 in der Administration einstellbar.

## Begründung

- Ein Token als Vorgang spart eine eigene Tabelle und macht „einmal verwendbar“ zu einer Sperre auf genau einer Zeile (`for update`).
- Fehlversuche je scannender Person in der Datenbank sind gegen Erraten wirksam, auch wenn Anfragen auf mehrere Instanzen verteilt würden. Ein Code passt nur, solange genau ein offener Code mit derselben Prüfsumme existiert; Zusammenstöße zweier zufälliger Codes verbinden so nie die falsche Person.
- Der Grund einer Ablehnung bleibt bei Blockierung, Ausschluss und Pause gleich, damit niemand aus der Antwort erfährt, dass er blockiert wurde.

## Folgen

- #117 baut den Client: Anzeige mit Wechsel alle 10 Sekunden (neues Token rund 2 Sekunden vorher), Ausblenden über `DELETE /displays/{id}`, Scanner, Zahlencode, Sheets nach den Ereignissen.
- Mit mehreren Instanzen müsste der Ereignisstrom über PostgreSQL `LISTEN/NOTIFY` verteilt werden; bis dahin hilft `GET /{id}`.
