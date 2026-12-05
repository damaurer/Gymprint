# Start (Go-live): Go/No-Go, Ablauf und Startphase

Gymprint geht für die ersten eingeladenen Personen in Produktion (#130, docs/01 §9, docs/03 B3, B4, B5, B8, B9, B11). Dieses Dokument ist zugleich **Checkliste und Protokoll**: Jeder Punkt bekommt beim Erledigen Zeitpunkt (UTC) und Kürzel. Es wird auf einem Branch ausgefüllt und per Pull Request festgehalten; Geheimnisse, Namen eingeladener Personen und Inhalte gehören nicht hinein.

Reihenfolge: [Go/No-Go-Liste](#1-gono-go-liste) freigeben → [Ablauf nach B3](#2-ablauf-nach-docs03-b3) → [technische Startprüfung](#3-technische-startprüfung) → [vor der ersten Einladung](#4-vor-der-ersten-einladung) → [Einladungen in Wellen](#5-einladungen-in-wellen) → [Startphase](#6-startphase-zwei-wochen) → [Rückblick](#7-rückblick-nach-zwei-wochen). Im Fehlerfall gilt der [Notfallplan](#8-notfallplan).

Rollen (docs/03 B11): **Betreiber** richtet Server, Datenbank, Sicherung und Keycloak ein; **Administratoren** pflegen KI-Konfiguration und Datenschutzhinweise; **Maurer** gibt die Go/No-Go-Liste, das Release und jede weitere Welle frei.

## 1. Go/No-Go-Liste

Start nur, wenn jede Zeile erfüllt ist. Stand bei Abschluss von #130 (03.12.2026): Die Punkte aus der Entwicklung sind vorbereitet, alle Punkte mit Verträgen, Servern und Geräten sind offen.

| # | Punkt | Nachweis | Stand | Erledigt (UTC, Kürzel) |
|---|---|---|---|---|
| G1 | Abnahme bestätigt (#128) | formaler Lauf `abnahme` und `abnahme-ki` gegen `staging` in [`docs/abnahme.md`](../abnahme.md), manuelle Kriterien abgehakt | offen: formaler Lauf, `abnahme-ki`, manuelle Prüfungen | |
| G2 | Dokumentation nachgezogen (#129) | docs/01 bis 04 und 07 auf gebautem Stand, `frontend/tools/handbook-check.mjs` grün | erledigt im Repository (PR #263) | |
| G3 | Alle Punkte der Klärung #23 entschieden | E-73 bis E-84 in docs/05 von Maurer bestätigt | offen | |
| G4 | Keine offenen Fehler mit hoher Schwere | Issues mit Label `bug` und `schwere: hoch` (siehe [Startphase](#befunde)) leer | offen | |
| G5 | Leistungsnachweis (#126) | Tabelle „Offen“ in [`leistung.md`](leistung.md) auf `staging` gemessen, reale Geräte protokolliert | offen | |
| G6 | Barrierefreiheit mit Studio-Test (#127) | manuelle Prüfungen #260 abgeschlossen | offen | |
| G7 | Sicherung in beiden Ablagen, Wiederherstellung geprobt (#125) | `bin/gymprint-start-check` Bereich „Sicherung“ ok; Probe aus repo2 in [`wiederherstellungsproben.md`](wiederherstellungsproben.md) | offen | |
| G8 | Alarme aktiv, Empfänger getestet (#124) | `bin/gymprint-monitoring status` alle Ziele oben, `bin/gymprint-monitoring test-alert` bei allen Empfängern angekommen, Prüfung von außen läuft ([`ueberwachung.md`](ueberwachung.md)) | offen | |
| G9 | Lasttestdaten und Testkonten aus #126 entfernt, Produktionsdatenbank neu aufgesetzt | Lief die Suite auf der Produktion: `bin/gymprint-loadtest cleanup` und Wiederherstellung auf den Zeitpunkt davor ([`leistung.md`](leistung.md)); sonst Datenbank-Volume vor Schritt 1 neu. Realm: Benutzersuche nach `last-` und `loadtest.invalid` leer. `bin/gymprint-start-check` Bereich „Datenbank“ ok | offen | |
| G10 | Vertrag Hosting mit Auftragsverarbeitung (Art. 28 DSGVO), Rechenzentrum in Deutschland | Vertrag, Standort im Verarbeitungsverzeichnis | offen | |
| G11 | Vertrag Objektspeicher am zweiten Standort (repo2) mit Auftragsverarbeitung, Rechenzentrum in Deutschland | Vertrag, Standort im Verarbeitungsverzeichnis | offen | |
| G12 | LLM-Anbieter: Zusagen zu Region, Löschung und keiner Nutzung der Eingaben zum Training | Vertrag bzw. Bedingungen mit Datum; Entscheidung des Betreibers, ob für anonymisierte Anfragen zusätzlich ein AV-Vertrag nötig ist (docs/03 B8) | offen | |
| G13 | Suchdienst für die Websuche (falls `GYMPRINT_AI_WEB_SEARCH_URL` gesetzt): dieselben Zusagen wie G12 | Vertrag bzw. Bedingungen; sonst „aus“ | offen | |
| G14 | Push-Dienste der Browserhersteller stehen in den Datenschutzhinweisen (nur verschlüsselte Nutzlasten) | [`datenschutzhinweise.de.md`](../datenschutz/datenschutzhinweise.de.md) und `.en.md` | erledigt im Entwurf (#129) | |
| G15 | Datenschutzhinweise und Verarbeitungsverzeichnis rechtlich geprüft, Platzhalter `[…]` gefüllt; DSFA nach [`schwellwertanalyse-dsfa.md`](../datenschutz/schwellwertanalyse-dsfa.md) durchgeführt | Prüfvermerk, DSFA-Dokument beim Betreiber | offen | |
| G16 | Kosten: Monatsbudget und Tageskontingente gesetzt, Kostenalarm aktiv | `GYMPRINT_AI_MONTHLY_BUDGET` in `gymprint.env`, Tageskontingent der Konfiguration „Trainer und Chat“, Alarme `LlmCostOverBudget` und `LlmCostForecastOverBudget` in Prometheus geladen; `bin/gymprint-start-check` | offen | |

**Freigabe:** Alle Zeilen erfüllt, Start freigegeben am ____________ (UTC) durch Maurer.

## 2. Ablauf nach docs/03 B3

Ausführlich in [`produktion.md`](produktion.md) und docs/03 B3; hier nur Haken und Zeitpunkt. Befehle als Benutzer `gymprint` in `/opt/gymprint`.

| Schritt | Was | Nachweis | Erledigt (UTC, Kürzel) |
|---|---|---|---|
| 1 | Datenbank mit dem Image aus #125 (`GYMPRINT_DB_IMAGE` per Digest), Sicherung sofort aktiv: `bin/gymprint-backup stanza`, Timer `gymprint-backup-*` aktiv, erste Vollsicherung `bin/gymprint-backup full` | `systemctl list-timers 'gymprint-backup*'`; Erweiterungen `pg_trgm`, `unaccent` prüft die Startprüfung | |
| 2 | Realm `gymprint` mit dem Betrieb des zentralen Keycloak aus `keycloak/realm/` des Release-Tags (keycloak-config-cli, [`keycloak.md`](keycloak.md)); Selbstregistrierung aus | `bin/gymprint-realm-drift` ohne Abweichung | |
| 3 | Neue Client-Geheimnisse (`gymprint-web`, `gymprint-admin-client`) mit `bin/gymprint-secret set`, an den Keycloak-Betrieb auf sicherem Weg | `bin/gymprint-secret check` | |
| 4 | SMTP im Realm (Einladung, Verifizierung, Passwort vergessen) | Test-Mail aus der Keycloak-Konsole angekommen | |
| 5 | LLM-Anbieter: Hauptmodell (Zweck „Trainer und Chat“) und schnelles Modell (Zweck „Sprachbefehle“, E-31) im Admin-Bereich, Schlüssel `GYMPRINT_AI_KEY_<NAME>` im Geheimnisspeicher, Ziel in der Freigabeliste (#123), Verbindungstest mit Anonymisierungsprüfung, beide aktiv; `abnahme-ki` gegen `staging` mit derselben Konfiguration (#128) | Verbindungstest grün (Startprüfung: „aktiv und getestet“), Lauf `abnahme-ki` verlinkt | |
| 6 | VAPID-Schlüssel einmalig (`node frontend/tools/vapid-keys.mjs`), privater mit `bin/gymprint-secret set GYMPRINT_VAPID_PRIVATE_KEY`, öffentlicher in `gymprint.env`, beide verschlüsselt im Geheimnisspeicher der Betreiber (#125) | Ablage im Geheimnisspeicher vermerkt | |
| 7 | Release-Tag `vX.Y.Z`, Freigabe in der Umgebung `production`, Deployment über `release.yml` (#123); Liquibase legt Schema und Übungsbibliothek (1.520 Übungen) an; Photon-Index aufbauen (`ops/photon/photon-index.sh update`) und mit `ops/photon/samples.txt` prüfen (#81) | Tag und Digest: ________; `bin/gymprint-deploy status`; Stichprobe Photon bestanden | |
| 8 | Proxy mit TLS, Sicherheitsheadern und SSE-Einstellungen (`deploy/Caddyfile`), ausgehender Proxy; externe Prüfung von TLS und Headern | `bin/gymprint-smoke https://gymprint.<domain>`, SSL Labs Note A, securityheaders.com, `bin/gymprint-egress-check` | |
| 9 | Ersten Administrator im zentralen Keycloak anlegen, `ROLE_ADMIN` zuweisen, zweiten Faktor (TOTP) einrichten (B9) | Anmeldung mit TOTP gelungen | |
| 10 | Abnahme: Gesundheitsendpunkt, Anmeldung, KI-Verbindungstest, Testbenachrichtigung auf Android und iPhone (installiert auf dem Home-Bildschirm), Smoke-Test; Abnahmetabelle in [`produktion.md`](produktion.md) | Tabelle „Abnahme“ in produktion.md abgehakt | |

## 3. Technische Startprüfung

`bin/gymprint-start-check` prüft auf dem Server alles, was sich aus der Go/No-Go-Liste und Schritt 1 bis 10 maschinell prüfen lässt, und endet mit **Go** oder **No-Go** (Exitcode 0 bzw. 1). Die Ausgabe nennt nur Prüfungen und Zahlen, nie Inhalte oder Geheimnisse (TNFA-05); sie kommt vollständig ins Protokoll unten.

```bash
cd /opt/gymprint
sudo -u gymprint bin/gymprint-backup metrics      # aktuelle Kennzahlen der Sicherung
sudo -u gymprint bin/gymprint-start-check         # vor der ersten Einladung höchstens 3 Konten
sudo -u gymprint bin/gymprint-start-check --max-profiles 5
```

| Bereich | Prüfungen |
|---|---|
| Konfiguration | `GYMPRINT_ROBOTS=all` (Produktion, nicht staging); zweite Ablage `GYMPRINT_BACKUP_S3_BUCKET`; Signaturprüfung nur für `release.yml` auf Tags; keine Einstellungen der Lasttests (`LOADTEST`, `ai-stub`, `push-stub`, `ALLOWINSECURE=true`) in `gymprint.env` und `egress.local.txt`; öffentlicher VAPID-Schlüssel; Monatsbudget `GYMPRINT_AI_MONTHLY_BUDGET`; Feedback-Link mit `https` |
| Geheimnisse | `bin/gymprint-secret check`; privater VAPID-Schlüssel; mindestens ein `GYMPRINT_AI_KEY_*`; kein Schlüssel der Lasttests |
| Dienste | readiness über 127.0.0.1:8080; Wartungsseite aus |
| Sicherung | Vollsicherung repo1 und repo2 jünger als 26 Stunden; WAL-Archivierung der letzten 15 Minuten ohne späteren Fehler; `verify` und Wiederherstellungsprobe bestanden |
| Datenbank | `pg_trgm` und `unaccent`; mindestens 1.520 Übungen der Bibliothek; keine Konten (`last-…`, `@loadtest.invalid`), Gyms, Gerätedatensätze, Push-Abonnements oder Modellkonfigurationen der Lasttests; höchstens N Konten; Hauptmodell und schnelles Modell aktiv und getestet, Hauptmodell mit Tageskontingent; Datenschutzhinweise aktiv |

Nicht maschinell prüfbar und deshalb nur in der Go/No-Go-Liste: Verträge, rechtliche Prüfung, Testkonten im Realm (G9), zweiter Faktor der Administratoren, Gerätetests, externe TLS- und Header-Bewertung.

**Protokoll der Startprüfung:**

| Zeitpunkt (UTC) | Ergebnis | Abweichungen und Maßnahme | Kürzel |
|---|---|---|---|
| | | | |

## 4. Vor der ersten Einladung

| Punkt | Wie | Erledigt (UTC, Kürzel) |
|---|---|---|
| Datenschutzhinweise Version 1 | Administration → „Datenschutzhinweise“: neue Fassung mit den geprüften Texten aus [`datenschutzhinweise.de.md`](../datenschutz/datenschutzhinweise.de.md) und [`.en.md`](../datenschutz/datenschutzhinweise.en.md) anlegen, Vorschau prüfen, aktivieren (#45, ADR 0020). Die Administratoren stimmen danach selbst zu | |
| Feedback-Link | `GYMPRINT_FEEDBACK_URL` in `gymprint.env` zeigt auf die GitHub-Issues (Vorgabe), Link in „Einstellungen“ geprüft (B4) | |
| Einladungs-E-Mail | eine Einladung an eine eigene Adresse: Gymprint-Design, Links, Sprache, Ziel nach dem Passwort `/welcome` (#47); danach die Einladung zurückziehen bzw. das Konto löschen | |
| Kontingent der Mitglieder | Administration → „Einladungen“: Kontingent je Mitglied 0 (B4) | |
| Startprüfung | `bin/gymprint-start-check` ergibt **Go** (Abschnitt 3) | |

## 5. Einladungen in Wellen

Einladungen verschickt nur die Administration (Kontingent der Mitglieder bleibt 0). Je Welle wird nur die Zahl festgehalten, keine Namen.

| Welle | Größe | Voraussetzung | Eingeladen am (UTC) | Zugestimmt / erstes Training |
|---|---|---|---|---|
| Pilot | 5 bis 10 Personen | Go aus Abschnitt 1 und 3 | | / |
| 2 | nach Entscheidung im Rückblick | Rückblick (Abschnitt 7) mit „weiter“ | | / |

Begleittext zur Einladung (per E-Mail oder Messenger, zusätzlich zur Einladungs-E-Mail von Keycloak):

> Du bist bei den Ersten, die Gymprint ausprobieren. Das Benutzerhandbuch findest du hier: [Link auf docs/07 bzw. das PDF]. Bekannte Grenzen: Benachrichtigungen auf dem iPhone gibt es nur, wenn du Gymprint über „Zum Home-Bildschirm“ installierst (ab iOS 16.4). Sprachbefehle laden beim ersten Einschalten rund 60 MB. Fehler und Wünsche bitte über „Feedback“ in den Einstellungen melden.

Kriterium für die Pilotgruppe (Akzeptanz in #130): Die ersten Personen sind eingeladen, haben den Datenschutzhinweisen zugestimmt und ein Training aufgezeichnet. Nachweis ohne Personenbezug: Administration → „Kennzahlen“ (aktive Konten, abgeschlossene Einheiten).

## 6. Startphase (zwei Wochen)

Täglich, am besten vormittags nach dem Nachtlauf; Dauer etwa 15 Minuten.

| Prüfung | Wo | Auffällig, wenn |
|---|---|---|
| Alarme der letzten 24 Stunden | Alertmanager-E-Mails, Grafana „Gymprint – Überblick“ | jeder kritische Alarm; Warnungen, die sich wiederholen |
| Fehlerrate und Antwortzeiten | Grafana „Gymprint – Überblick“ und „Gymprint Leistung“ | 5xx über 0,5 %, Lesen p95 über 200 ms, Schreiben p95 über 300 ms |
| Sync-Fehler | Grafana „Gymprint – Sync“ | abgelehnte Operationen oder Konflikte steigen |
| KI | Grafana „Gymprint – KI“: Fehler, Wartezeit, Anonymisierung, Kosten gegen Monatsbudget | jede fehlgeschlagene Anonymisierungsprüfung; Kosten über dem anteiligen Budget |
| Nachtlauf und Vorschläge | Grafana „Gymprint – Programme“ | Lauf nicht fertig, Vorschläge nach 7 Uhr |
| Push und Erinnerungen | Grafana „Gymprint – Push“ | Zustellquote unter 90 % |
| Sicherung | `bin/gymprint-start-check` Bereich „Sicherung“ oder Grafana „Gymprint – Infrastruktur“ | Vollsicherung älter als 26 Stunden, WAL-Fehler |
| Feedback | GitHub-Issues, Administration (offene Punkte) | neue Meldungen |
| Logs | Grafana „Explore“ (Loki), Stufe `ERROR` | neue Fehlerarten |

### Befunde

Jeder Befund wird ein GitHub-Issue mit Label `bug` und einer Schwere: `schwere: hoch` (Datenverlust, Sicherheit, Datenschutz, Anmeldung oder Training aufzeichnen unmöglich), `schwere: mittel` (Funktion gestört, Umweg vorhanden), `schwere: niedrig` (Darstellung, Text). Hohe Schwere wird als Patch-Release `vX.Y.Z+1` über dieselbe Pipeline korrigiert (Release-Tag, Freigabe in `production`, `bin/gymprint-deploy` sichert vorher und springt bei fehlender readiness selbst zurück); der Rücksprung ist geprobt (#123). In Issues nie Inhalte oder Namen von Personen, nur Korrelations-IDs aus den Problem Details.

### Tagesprotokoll

| Tag | Datum | Alarme | Auffälligkeiten | Neue Issues | Kürzel |
|---|---|---|---|---|---|
| 1 | | | | | |
| 2 | | | | | |
| 3 | | | | | |
| 4 | | | | | |
| 5 | | | | | |
| 6 | | | | | |
| 7 | | | | | |
| 8 | | | | | |
| 9 | | | | | |
| 10 | | | | | |
| 11 | | | | | |
| 12 | | | | | |
| 13 | | | | | |
| 14 | | | | | |

## 7. Rückblick nach zwei Wochen

| Kennzahl | Quelle | Wert |
|---|---|---|
| Fehlerquote (5xx-Anteil der API über 14 Tage) | Grafana „Gymprint – Überblick“ | |
| Antwortzeiten (p95 Lesen und Schreiben, Anteil unter 200 bzw. 300 ms) | Grafana „Gymprint Leistung“ | |
| Web Vitals aus dem Betrieb (LCP, INP, CLS, 75. Perzentil) | Grafana „Gymprint Leistung“ | |
| Annahmequote der Programmvorschläge | Administration → „Kennzahlen“ (Programme) | |
| Kosten je aktiver Person (KI-Kosten 14 Tage / aktive Konten) | Grafana „Gymprint – KI“, Administration → „Kennzahlen“ | |
| Sync-Fehler und Konflikte | Grafana „Gymprint – Sync“ | |
| Offene Issues nach Schwere | GitHub | hoch: / mittel: / niedrig: |
| Rückmeldungen der Pilotgruppe | Feedback-Issues | |

**Entscheidung** (Maurer, Datum): nächste Welle ja / nein / später, Größe ______; Beginn der Ausbaustufe 2 (#131) ja / nein. Begründung:

## 8. Notfallplan

| Lage | Maßnahme |
|---|---|
| Fehler nach einem Ausrollen, Daten intakt | `bin/gymprint-deploy rollback` (vorheriges Image, gleiche Prüfungen, vorher Sicherung). Geht ohne Rücksicherung, weil Migrationen „erst erweitern, später aufräumen“ folgen (ADR 0005); danach `bin/gymprint-smoke`. |
| Längere Arbeiten, Ausfall der App oder Verdacht auf fehlerhafte Daten | Wartungsseite einschalten: `bin/gymprint-maintenance on` (Caddy antwortet sofort mit 503 und einer zweisprachigen Seite, API mit Problem Details und `Retry-After`, ohne Neustart). Die installierte App arbeitet offline weiter; die Warteschlange sendet nach dem Ende erneut. Ausrollen und Rücksprung gehen währenddessen weiter (Gesundheitsprüfung auf 127.0.0.1:8080). Ende: `bin/gymprint-maintenance off`, `bin/gymprint-smoke`. Stand: `bin/gymprint-maintenance status`. |
| Daten beschädigt oder Server verloren | Wartungsseite an, Wiederherstellung nach [`ops/backup/RESTORE.md`](../../ops/backup/RESTORE.md) (Szenario A: Server verloren, aus repo2; Szenario B: Wiederherstellungspunkt `release-<digest>` oder Zeitpunkt), danach `bin/gymprint-backup post-restore` und Abgleich mit Keycloak. Ziel: höchstens 15 Minuten Datenverlust, Wiederanlauf in 4 Stunden. |
| Datenschutzvorfall (z. B. Inhalte in Logs, falscher Empfänger) | Wartungsseite an, Ursache eingrenzen, Meldung an die Aufsichtsbehörde binnen 72 Stunden prüfen (Art. 33 DSGVO, Ablauf docs/03 B8/B9). |
| LLM-Anbieter fällt aus oder Kosten laufen davon | Administration → KI-Konfiguration deaktivieren oder globalen Schalter aus; die App läuft ohne Trainer weiter, Training und Pläne bleiben nutzbar. Tageskontingent senken. |

Information der Pilotgruppe bei jeder Lage mit Ausfall über 30 Minuten: kurze Nachricht über denselben Weg wie der Begleittext, mit erwartetem Ende.
