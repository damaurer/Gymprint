# Überwachung einrichten und betreiben

Die Überwachung (#124, ADR 0097) läuft als eigenes Compose-Projekt `gymprint-monitoring` auf demselben Server wie Gymprint und hängt sich an dessen interne Netze. Dazu kommt eine kleine Prüfung von außen an einem zweiten Standort, weil ein ausgefallener Server sich nicht selbst melden kann. Prüfpunkte und Schwellen: docs/03 B6, Bedeutung und Maßnahme je Alarm: docs/03 B10a. Dateien: `ops/monitoring/`.

```
                       Server (gymprint)                                   zweiter Standort
 ┌─────────────────────────────────────────────────────────────┐      ┌───────────────────────┐
 │ gymprint, caddy ──(gymprint_app)──┐                          │      │ prometheus, blackbox  │
 │ postgresql ──(gymprint_internal)──┤                          │◀─443─│ alertmanager ──▶ SMTP │
 │                                   ▼                          │      └───────────────────────┘
 │ prometheus ◀── node/postgres/blackbox exporter               │
 │     │                                                        │
 │     ▼                                                        │
 │ alertmanager ──(outbound)──▶ SMTP des Betriebs               │
 │ grafana (127.0.0.1:3000, SSH-Tunnel) ◀── loki ◀── alloy ◀── Journal (Log-Treiber journald)
 └─────────────────────────────────────────────────────────────┘
```

| Dienst | Aufgabe | Netz |
|---|---|---|
| Prometheus | Metriken (30 s), Regeln, Aufbewahrung 62 Tage (höchstens 8 GB) | `monitoring`, `gymprint_app` |
| Alertmanager | E-Mail, gruppiert; Warnungen nur 7 bis 22 Uhr | `monitoring`, `outbound` |
| Grafana | Dashboards per Provisioning, Explore für Logs, Stummschalten über die Datenquelle Alertmanager | `monitoring`, `outbound` (Plugins und Updates sind abgeschaltet) |
| Loki | Logs, Aufbewahrung 14 Tage | `monitoring` |
| Alloy | liest das Journal und gibt die Container-Logs an Loki | `monitoring` |
| node_exporter | CPU, Speicher, Platten des Servers | `monitoring` |
| postgres_exporter | Datenbank mit der Rolle `gymprint_monitor` (`pg_monitor`) | `monitoring`, `gymprint_internal` |
| Blackbox | Gesundheit direkt, HTTPS über Caddy, OIDC-Konfiguration des Keycloak über den ausgehenden Proxy | `monitoring`, `gymprint_app` |

Alle Container laufen wie Gymprint ohne root, schreibgeschützt, ohne Capabilities, mit Grenzen und per Digest (`ops/monitoring/test/check.sh` prüft das). Nach außen reichen nur Alertmanager (SMTP) und Grafana; Grafana ist nur auf 127.0.0.1 veröffentlicht. Der Squid-Proxy kennt nur HTTPS, deshalb geht SMTP direkt.

## Einmal einrichten

Voraussetzung: Gymprint läuft nach `produktion.md` bzw. `testumgebung.md` unter `/opt/gymprint`.

1. **Journal:** Docker schreibt die Container-Logs ins Journal (`deploy/compose.yaml`, Log-Treiber `journald`). Das Journal dauerhaft und mit Frist ablegen:

   ```bash
   sudo install -d /etc/systemd/journald.conf.d
   printf '[Journal]\nStorage=persistent\nMaxRetentionSec=14day\nSystemMaxUse=4G\n' | sudo tee /etc/systemd/journald.conf.d/gymprint.conf
   sudo systemctl restart systemd-journald
   getent group systemd-journal | cut -d: -f3   # Gruppe für Alloy, unten GYMPRINT_JOURNAL_GID
   ```

2. **Dateien:**

   ```bash
   sudo -u gymprint cp -r /tmp/gymprint-src/ops/monitoring /opt/gymprint/monitoring
   cd /opt/gymprint/monitoring
   sudo -u gymprint cp monitoring.env.example monitoring.env && sudo chmod 600 monitoring.env
   ```

   In `monitoring.env` Umgebung (`staging` oder `production`), Empfänger, Absender, SMTP-Server und -Benutzer und `GYMPRINT_JOURNAL_GID` eintragen.

3. **Geheimnisse und Datenbankrolle:** `bin/gymprint-monitoring setup` legt fehlende Werte in `/opt/gymprint/secrets/` an (Token für die Metriken, Grafana-Passwort und Passwort der Rolle `gymprint_monitor` zufällig; das SMTP-Passwort fragt es ab) und legt die Rolle in PostgreSQL an bzw. setzt ihr Passwort. Danach Gymprint neu ausrollen (`bin/gymprint-deploy deploy <laufender Digest>`), damit es `GYMPRINT_METRICS_TOKEN` liest. Ohne Token beantwortet Gymprint `/management/prometheus` nur Administratoren.

4. **Kosten:** in `gymprint.env` `GYMPRINT_AI_MONTHLY_BUDGET` (USD, Vorgabe 50) setzen. Preise je Modell (USD je Million Tokens, mit `valid-from` und Preisen für den Zwischenspeicher) stehen in `application.yml` unter `gymprint.ai.costs.prices` (ADR 0110); ein neues Modell ohne Preis meldet `LlmModelWithoutPrice`.

5. **Starten:** `bin/gymprint-monitoring up`, danach `bin/gymprint-monitoring status` (alle Ziele `up`).

6. **Testalarm:** `bin/gymprint-monitoring test-alert` (siehe unten). Kommt keine E-Mail, Logs des Alertmanager prüfen (`docker logs gymprint-monitoring-alertmanager-1`).

## Prüfung von außen

Auf einem zweiten, kleinen Server (1 vCPU, 512 MB) an einem anderen Standort in Deutschland, ohne Zugang zum Gymprint-Server:

```bash
sudo install -d -o 65534 -g 10001 /opt/gymprint-probe
cp -r ops/monitoring/. /opt/gymprint-probe/          # render.sh und Vorlagen werden mitbenutzt
cd /opt/gymprint-probe/external
cp probe.env.example probe.env                        # Domain, Empfänger, SMTP
install -d -m 0750 -g 10001 secrets && (umask 0337; printf '%s' '<SMTP-Passwort>' > secrets/GYMPRINT_SMTP_PASSWORD) && chgrp 10001 secrets/GYMPRINT_SMTP_PASSWORD
docker compose -f compose.yaml --env-file probe.env up -d
```

Sie prüft alle 30 s Readiness und Zertifikat unter der öffentlichen Adresse und meldet `GymprintUnreachableFromOutside` nach zwei Fehlversuchen. Feuert nur dieser Alarm und schweigt die Überwachung auf dem Server, ist der Server selbst oder sein Netz betroffen.

## Im Betrieb

- **Grafana:** `ssh -L 3000:127.0.0.1:3000 <betreiber>@<server>`, dann http://localhost:3000, Benutzer `betrieb`, Passwort in `secrets/GYMPRINT_GRAFANA_ADMIN_PASSWORD`. Dashboards im Ordner „Gymprint“; Änderungen in der Oberfläche gehen beim Neustart verloren, dauerhaft nur über `ops/monitoring/grafana/dashboards/*.json`.
- **Logs:** Explore → Loki, z. B. `{container=~"gymprint-gymprint-.+", level="ERROR"}` oder eine Korrelations-ID aus einer Fehlermeldung: `{container=~"gymprint-gymprint-.+"} | correlation_id="<ID>"`. Logs enthalten keine Inhalte (TNFA-05), Abfrageparameter in Adressen entfernt Alloy.
- **Stummschalten:** Grafana → Alerting → Silences (Datenquelle Alertmanager) oder `docker compose exec alertmanager amtool silence add …`, immer mit Ende und Kommentar, etwa für ein Wartungsfenster.
- **Alarme ändern:** nur in `ops/monitoring/prometheus/rules/gymprint.yml` mit Test unter `prometheus/tests/` und Eintrag in docs/03 B10a; `ops/monitoring/test/check.sh` muss grün sein. Danach die Dateien auf den Server kopieren und `bin/gymprint-monitoring up` (Prometheus liest beim Neustart).
- **Updates der Images:** Digest in `compose.yaml` ersetzen, `check.sh`, dann `up`.

### Testalarme

`bin/gymprint-monitoring test-alert` schickt einen kritischen Alarm `GymprintTestAlarm` an den Alertmanager, der sich nach 5 Minuten selbst auflöst; die E-Mail kommt nach etwa 30 Sekunden. Nach jeder Änderung an SMTP, Empfängern oder Vorlagen ausführen.

Die Kette vom Messwert bis zur E-Mail prüft `ops/monitoring/test/probe.test.sh` mit einem Stub statt Gymprint und Mailpit statt SMTP (Docker mit journald nötig, etwa 15 Minuten): Erreichbarkeit (`GymprintDown`), Fehlerrate (`ApiErrorRateHigh`) und Anonymisierung (`AnonymizationCheckFailed`) müssen als E-Mail mit Verweis auf docs/03 B10a ankommen. In der Testumgebung zusätzlich `GymprintDown` echt auslösen: `docker compose stop gymprint` für 2 Minuten, danach `start`. Fehlerrate und Anonymisierung lassen sich an der echten Anwendung nicht gefahrlos auslösen; dafür ist der Stub da.

## Datenschutz

- Metriken tragen keine Personen: keine IDs, Namen oder E-Mail-Adressen als Label. `MetricsPrivacyFilter` ersetzt Werte, die wie eine UUID oder E-Mail aussehen, durch `redacted` und warnt einmal im Log; `MetricsPrivacyIT` prüft die Ausgabe.
- `/management/prometheus` ist von außen gesperrt (Caddy 404) und verlangt das Token.
- Logs 14 Tage (Loki und Journal), Metriken 62 Tage; beides nur auf dem Server in Deutschland. E-Mails der Alarme enthalten nur Zusammenfassung, Labels und Verweis.
