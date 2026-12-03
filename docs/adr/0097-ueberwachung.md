# ADR 0097: Überwachung, Alarme und zentrale Logs

- Status: angenommen
- Datum: 28.11.2026
- Aufgabe: #124 (Schritt 101 von 115), Epic #20 Qualität, Betrieb und Start
- Anforderungen: TNFA-05, TNFA-06, TNFA-11 · NFA-05
- Bezug: docs/03 B1, B6, B8, B10a · docs/betrieb/ueberwachung.md · ADR 0006 (Logging, Korrelations-ID) · ADR 0028 und ADR 0096 (Betrieb, Härtung) · ADR 0070 (Anonymisierung)

## Kontext

docs/03 B6 nennt Prüfpunkte mit Schwellen, die Anwendung liefert über Micrometer viele davon schon als Metriken. Es fehlten: ein Stapel, der sie sammelt, auswertet und meldet, Dashboards, zentrale Logs, eine Prüfung von außen und Metriken für einige Prüfpunkte (Keycloak-Anmeldungen, Kosten, fehlgeschlagene Anonymisierung, Rückstau der Outbox, Takt der Nachtprüfung). `/management/prometheus` war nur für Administratoren mit Sitzung erreichbar und damit für Prometheus nicht nutzbar.

## Entscheidung

### Stapel als Code unter `ops/monitoring`

- Eigenes Compose-Projekt `gymprint-monitoring` auf dem Server von Gymprint: Prometheus, Alertmanager, Grafana, Loki, Alloy, node_exporter, postgres_exporter und Blackbox, alle per Digest und gehärtet wie ADR 0096. Es hängt sich an die Netze `gymprint_app` und `gymprint_internal` (extern eingebunden) und hat ein eigenes internes Netz `monitoring`. Getrennt von `deploy/compose.yaml`, damit `bin/gymprint-deploy` nur Gymprint anfasst und ein Rücksprung die Überwachung nicht mitnimmt.
- Prometheus und Alertmanager lesen keine Umgebungsvariablen in ihrer Konfiguration. `render.sh` (POSIX-Shell und awk, im Image vorhanden) setzt `${GYMPRINT_…}` beim Start ins tmpfs ein und bricht bei fehlenden Werten ab. Kein eigenes Image, kein Template-Werkzeug.
- Nach außen reichen nur Alertmanager (SMTP) und Grafana (Netz `outbound`); Squid kann kein SMTP, ein Relais nur dafür wäre ein weiterer Dienst. Grafana ist nur auf 127.0.0.1:3000 veröffentlicht, Zugriff per SSH-Tunnel; kein öffentlicher Weg über Caddy und keine zweite Anmeldung über Keycloak, solange nur Betreiber hineinsehen.
- `bin/gymprint-monitoring` legt Geheimnisse über `bin/gymprint-secret` an, erzeugt die Datenbankrolle `gymprint_monitor` (`pg_monitor`, Passwort nur über die Standardeingabe) und schickt Testalarme.

### Metriken nur intern

- Eine eigene Filterkette (`MetricsScrapeConfiguration`, `@Order(1)`) für `/management/prometheus` mit `Authorization: Bearer`: Token aus `GYMPRINT_METRICS_TOKEN` (configtree), Vergleich in konstanter Zeit, sonst 401, ohne Sitzung und CSRF. Ohne Bearer gilt weiter die Hauptkette (Administratoren). Ohne konfiguriertes Token gibt es keinen Zugriff per Token.
- Caddy beantwortet `/management/prometheus` von außen mit 404. Prometheus erreicht Gymprint direkt im Netz `gymprint_app`.
- Keine Personen in Labels: `MetricsPrivacyFilter` (MeterFilter) ersetzt Werte, die wie eine UUID oder E-Mail aussehen, durch `redacted` und warnt einmal je Meter; `MetricsPrivacyIT` liest die Ausgabe mit Token nach typischen Aufrufen und sucht UUIDs und E-Mail-Adressen.

### Neue Metriken

| Metrik | Zweck (B6) |
|---|---|
| `gymprint.auth.logins` (`outcome`, `error`) | Keycloak: Fehlerrate der Anmeldungen, über Success- und Failure-Handler von `oauth2Login` |
| `gymprint.ai.cost` (seit #254 USD, `purpose`, `kind`, `model`), `gymprint.ai.budget.monthly`, `gymprint.ai.tokens.unpriced` | LLM-Anbieter: Kosten aus Tokens mal Preis (`gymprint.ai.costs.prices`, USD je Million, ADR 0110), Budget aus `GYMPRINT_AI_MONTHLY_BUDGET` |
| `gymprint.ai.anonymization.failures` (`check`) | Anonymisierung: gesperrte Anfragen (`not_anonymized`, `excluded_content`, `other`) und Funde des Kanarientests (`canary_leak`) |
| `gymprint.events.outbox.oldest`, `gymprint.events.outbox.failed`, `gymprint.rival.outbox.oldest` | Kontrahenten-Mitteilungen: Alter der Outbox |
| `gymprint.program.automation.last-tick`, `gymprint.program.nightly.late`, `gymprint.program.proposal.stuck` | Nachtprüfung und Vorschläge: Lauf nicht abgeschlossen, unerledigt nach 7 Uhr |

Histogramme für `http.server.requests`, `gymprint.geo.requests` und `gymprint.ai.run.queue.wait`, SLO 1,5 s für `gymprint.voice.interpret`; gemeinsames Label `application`.

### Alarme

- Je Zeile in B6 mindestens eine Regel in `prometheus/rules/gymprint.yml` mit Labels `b6`, `severity` (`critical`, `warning`), `component` (`app`, `infra`) und `runbook_url` auf `### <Alarm>` in docs/03 B10a. Jede Regel hat einen promtool-Test, der sie auslöst und an der Schwelle nicht auslöst (`prometheus/tests/`, Auswertung alle 30 s bzw. für Monatswerte alle 10 Minuten). `test/check.sh` prüft Abdeckung von B6, Verweise, Tests, Metriknamen gegen den Code und die Konfigurationen; `test/probe.test.sh` startet den Stapel mit einem Stub und Mailpit und verlangt drei Testalarme als E-Mail.
- Auslegung der Schwellen: „2 Fehlversuche in Folge“ = zwei Proben im Abstand von 30 s; Quoten über ein Fenster mit Mindestzahl, damit einzelne Fehler nachts nicht melden; „Anstieg“ = mehr als das Dreifache des Mittels der letzten 7 Tage mit Mindestzahl; „deutlicher Rückgang“ der Akzeptanz = mehr als 15 Prozentpunkte gegenüber 30 Tagen zuvor; einzelne Ereignisse (Anonymisierung, verpasste Erinnerung) auch beim ersten Wert einer Reihe (`or (x unless x offset w)`), weil `increase()` ihn übersieht.
- Alertmanager gruppiert nach Alarm und Umgebung, kritische Alarme sofort, Warnungen nur 7 bis 22 Uhr (Europe/Berlin). Feuert `GymprintDown`, schweigen Alarme mit `component=app`.

### Logs

- Docker schreibt alle Container ins Journal (Log-Treiber `journald` statt `local` aus ADR 0096). Alloy liest das Journal als Gruppe `systemd-journal`; so braucht kein Dienst den Docker-Socket. Gymprint-Zeilen (ECS-JSON) bekommen die Stufe als Label, Korrelations-ID und Logger als strukturierte Metadaten (keine Labels mit hoher Kardinalität); Abfrageparameter in Adressen entfernt Alloy. Loki und das Journal halten 14 Tage.
- Der Client sendet je Anfrage an `/api`, `/management` und `/voice` eine eigene `X-Request-Id` (`requestIdInterceptor`), die `CorrelationIdFilter` übernimmt und in Problem Details zurückgibt; Betreiber finden damit die Zeilen in Loki.

### Prüfung von außen

`ops/monitoring/external/` ist ein kleiner Stapel (Prometheus, Blackbox, Alertmanager) für einen zweiten Server an einem anderen Standort. Er prüft Readiness und Zertifikat über die öffentliche Adresse und meldet selbst per E-Mail. Kein Dienst eines Anbieters, weil die Daten (Adresse, Antwortzeiten) im eigenen Betrieb bleiben und die Regeln dieselben Tests haben.

## Abweichungen

- **Monatsbudget als gleitende 30 Tage** statt Kalendermonat; dazu eine Vorhersage aus den letzten 24 Stunden. Maßgeblich bleibt die Rechnung des Anbieters.
- **Herstellerabfrage** (Ausbaustufe 2) ohne Alarm, bis es die Metriken gibt.
- **API-Latenz** ohne `/api/ai/**`, `/api/voice/**` und Ereignisströme; sie haben eigene Prüfpunkte, und ein Ereignisstrom ist absichtlich lang.
- **Zugriffsprotokoll von Caddy** bleibt als Datei (7 Tage, ADR 0096) und geht nicht nach Loki.
- **Dashboards mit echten Werten aus staging** sind erst nach dem Ausrollen prüfbar; in der Entwicklung geprüft mit Stub und echtem Stapel (`probe.test.sh`).

## Folgen

- Neue Prüfpunkte in B6 brauchen eine Regel, einen Test und einen Eintrag in B10a, sonst bricht `check.sh`.
- Neue Metriken mit Personenbezug in Labels sind ein Fehler; der Filter verdeckt sie nur und warnt.
- Ein liegen gebliebener Vorschlag in `generating` (Neustart während der Erstellung) wird jetzt gemeldet, aber nicht automatisch zurückgesetzt.
