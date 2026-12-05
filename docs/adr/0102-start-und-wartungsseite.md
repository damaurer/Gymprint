# ADR 0102: Start mit Go/No-Go-Liste, technischer Startprüfung und Wartungsseite

- Status: angenommen
- Datum: 03.12.2026
- Aufgabe: #130 (Schritt 107 von 115), Epic #20 Qualität, Betrieb und Start
- Anforderungen: NFA-04, NFA-05 · FA-AUTH-06, FA-AUTH-07 · E-08 · docs/01 §9 · docs/03 B3, B4, B5, B8, B9, B11
- Bezug: docs/betrieb/start.md (Checkliste und Protokoll) · ADR 0028 und 0096 (Betrieb, Härtung) · ADR 0097 (Überwachung) · ADR 0098 (Sicherung) · ADR 0099 (Lasttests) · ADR 0101 (Abnahme)

## Kontext

Der Start ist überwiegend Arbeit am Server, an Verträgen und an Geräten; sie lässt sich nicht im Repository erledigen. Damit der Start trotzdem nachvollziehbar und wiederholbar ist, braucht es eine Stelle, an der Freigabe, Schritte und Befunde festgehalten werden, und eine Prüfung, die vor der ersten Einladung zuverlässig sagt, ob der Server so eingerichtet ist, wie es die Liste verlangt. Vor allem die Reste aus den Lasttests (#126) sind leicht zu übersehen: Konten, Gyms, Gerätedatensätze, Push-Abonnements beim Stub, eine Modellkonfiguration, Einstellungen in `gymprint.env` und `egress.local.txt`.

Der Notfallplan aus #130 verlangt eine Wartungsseite am Proxy. Bisher gab es nur den Rücksprung (ADR 0096).

## Entscheidung

### Checkliste als Dokument im Repository

- `docs/betrieb/start.md` enthält die Go/No-Go-Liste mit Nachweis je Punkt, den Ablauf nach docs/03 B3 als Protokolltabelle, die Schritte vor der ersten Einladung, die Wellen, die täglichen Prüfungen der Startphase, den Rückblick mit Kennzahlen und den Notfallplan.
- Ausgefüllt wird auf einem Branch per Pull Request. Festgehalten werden Zeitpunkte, Kürzel und Zahlen, nie Namen eingeladener Personen, Inhalte oder Geheimnisse.

### Technische Startprüfung `bin/gymprint-start-check`

- Ein Skript neben den übrigen Betriebsskripten prüft lesend Konfiguration, Geheimnisse (nur vorhanden oder nicht), Dienste, Sicherung (aus den Kennzahlen von `bin/gymprint-backup metrics`) und die Datenbank (nur `count(*)` über `psql` im Container) und endet mit Go oder No-Go.
- Die Ausgabe nennt nur Prüfungen und Zahlen (TNFA-05). Die Muster der Lasttestdaten stammen aus `tools/loadtest` (Präfix `last-`, Domäne `loadtest.invalid`, Namen „Lasttest-Gym“ und „Lasttest Gerät“, Region `loadtest`); ändert sich die Suite, muss die Prüfung mitziehen.
- Vor der ersten Einladung sind höchstens 3 Konten erlaubt (`--max-profiles`), damit eine nicht neu aufgesetzte Datenbank auffällt.
- Verträge, rechtliche Prüfung, Testkonten im Realm, zweiter Faktor und Gerätetests bleiben bewusst Handarbeit in der Liste.

### Wartungsseite am Proxy

- Caddy prüft bei jeder Anfrage, ob `maintenance/active` existiert (Matcher `file`). Dann antwortet er mit 503, `Retry-After: 300` und `Cache-Control: no-store`: Seiten mit einer statischen, zweisprachigen Seite aus `maintenance/www/`, `/api/*` mit Problem Details. Geschaltet wird mit `bin/gymprint-maintenance on|off|status`, ohne Neustart.
- Die Seite hat kein Skript und lädt ihren Stil als Datei; die CSP der Wartung erlaubt nur `style-src 'self'`. HSTS, `nosniff` und `Referrer-Policy` setzt der Block selbst, weil die Vorgaben mit `?` für diese Antworten nicht greifen (Probe in `deploy/test/proxy.test.sh`).
- Farben sind eine Kopie der Tokens aus `frontend/src/styles/tokens.scss`, weil Caddy die Seite ohne die App ausliefert. `deploy/test/check.sh` bricht, wenn ein Wert dort nicht mehr vorkommt.
- Die Gesundheitsprüfung auf 127.0.0.1:8080 bleibt unberührt. So können `bin/gymprint-deploy` und der Rücksprung während der Wartung ausrollen und auf readiness warten.
- Die installierte App arbeitet offline weiter: Bei 5xx startet der Service Worker die gespeicherte Shell statt der Wartungsseite (ADR 0013), und die Warteschlange behandelt 503 wie einen vorübergehenden Fehler und sendet mit wachsendem Abstand erneut (docs/02 §3.6). Nur Browser ohne installierte Version sehen die Wartungsseite.

## Folgen

- Die Startprüfung ersetzt weder die Abnahme (ADR 0101) noch die externe Prüfung von TLS und Headern. Sie fängt aber die typischen Einrichtungsfehler ab, bevor echte Personen Daten anlegen.
- Die Wartungsseite ist während der Wartung die einzige Antwort unter der öffentlichen Adresse. Die Prüfung von außen (#124) meldet deshalb einen Ausfall. Das ist gewollt, denn eine Wartung soll im Alarmkanal sichtbar sein. Geplante Wartungen werden vorher angekündigt.
- Die Texte der Wartungsseite liegen außerhalb der Übersetzungsdateien der App, weil sie ohne die App ausgeliefert wird. Es ist die einzige Ausnahme von dieser Regel.
