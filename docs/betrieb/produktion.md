# Produktion einrichten und betreiben

Die Produktion läuft mit denselben Dateien wie die Testumgebung (`deploy/`, ADR 0028), gehärtet nach ADR 0096: TLS und Sicherheitsheader am Proxy, ausgehende Verbindungen nur über eine Freigabeliste, Container ohne root und schreibgeschützt, Geheimnisse als Dateien, Protokolle ohne Abfrageparameter und mit gekürzten IP-Adressen. Ausgeliefert wird nur ein freigegebenes, signiertes Release. Kurzfassung im Betriebshandbuch: docs/03 B1 bis B5, B9.

```
Internet ──443──▶ caddy ──(app)──▶ gymprint ──(internal)──▶ postgresql
                    │                  │
                 (public)            (app)
                    │                  ▼
                    └──────────────  egress ──443──▶ freigegebene Domains
```

## Einmal einrichten

### 1. Server

- Linux-Server in einem Rechenzentrum **in Deutschland**, Vertrag mit Auftragsverarbeitung (NFA-05). Ausstattung nach docs/03 B2: mindestens 4 vCPU, 8 GB RAM, 100 GB SSD für Gymprint, PostgreSQL und Proxy.
- Docker Engine mit Compose-Plugin (ab 2.24), `curl`, `flock`, cosign ab 2.4 (Paket oder Container, siehe `deploy.env.example`).
- Härtung des Hosts (docs/03 B9):
  - SSH nur mit Schlüssel: `PasswordAuthentication no`, `PermitRootLogin no`, `AllowUsers` nur für Betreiber und `gymprint`.
  - Firewall eingehend nur 443 (TCP und UDP), 80 (nur für die ACME-Prüfung und die Weiterleitung auf HTTPS) und 22 nur von den Adressen der Betreiber und der GitHub-Runner (oder über VPN). Docker umgeht `ufw` für veröffentlichte Ports; nur Caddy veröffentlicht 80 und 443, 8080 nur auf 127.0.0.1.
  - Automatische Sicherheitsupdates (`unattended-upgrades` mit Neustartfenster nachts), Zeit über NTP.
- DNS: `A`/`AAAA` von `gymprint.<domain>` auf den Server; CAA-Eintrag für Let's Encrypt (`0 issue "letsencrypt.org"`).

### 2. Dateien und Verzeichnisse

```bash
sudo groupadd --gid 10001 gymprint-secrets
sudo useradd --system --create-home --home-dir /opt/gymprint --groups docker,gymprint-secrets gymprint
sudo -u gymprint git -C /tmp clone --depth 1 --branch main https://github.com/damaurer/Gymprint.git gymprint-src
sudo -u gymprint cp -r /tmp/gymprint-src/deploy/. /opt/gymprint/
cd /opt/gymprint
sudo -u gymprint cp .env.example .env
sudo -u gymprint cp gymprint.env.example gymprint.env
sudo -u gymprint cp deploy.env.example deploy.env
sudo -u gymprint cp egress.local.txt.example egress.local.txt
sudo chmod 600 .env gymprint.env
# Caddy läuft als 65532: Zertifikate, Zustand und Zugriffsprotokoll gehören ihm
sudo install -d -o 65532 -g 65532 -m 700 caddy/data caddy/config logs/caddy
sudo -u gymprint install -d voice exercise-media state backups
# Animationen (ADR 0118): Aufträge schreibt die Anwendung (65532), Clips der Render-Dienst (10002)
sudo install -d -o 65532 -g 10001 -m 755 exercise-media-queue
sudo chown 10002:10001 exercise-media
```

- `.env`: `GYMPRINT_DOMAIN=gymprint.<domain>`, `GYMPRINT_ACME_EMAIL`, **`GYMPRINT_ROBOTS=all`**, `GYMPRINT_ACCESS_LOG_KEEP=168h` (Zugriffsprotokoll 7 Tage).
- `gymprint.env`: Issuer des Realms `gymprint` (`https://<keycloak>/realms/gymprint`), Konsole, VAPID-Schlüssel (öffentlicher Teil), `GYMPRINT_VOICE_MODEL_LOCATION=file:/srv/voice/` (Modell nach `voice/`, docs/03 B4), optional `GYMPRINT_EXERCISE_MEDIA_LOCATION=file:/srv/exercise-media/` (Clips je Übung nach `exercise-media/`, ADR 0118) und `GYMPRINT_EXERCISE_MEDIA_QUEUE_LOCATION=/srv/exercise-media-queue` für den Render-Dienst (in `.env` dann `GYMPRINT_RENDERER_IMAGE` mit Digest und `COMPOSE_PROFILES=renderer`, Image aus `tools/animation/service/build.sh`), optional `GYMPRINT_AI_WEB_SEARCH_URL`.
- `deploy.env`: `GYMPRINT_COSIGN_IDENTITY_REGEXP` aus der Vorlage einkommentieren (nur `release.yml` auf Tags `vX.Y.Z`), cosign-Aufruf mit festem Digest eintragen.
- `egress.local.txt`: Host des zentralen Keycloak, ggf. Suchdienst. Alles andere bleibt gesperrt.

### 3. Geheimnisse

Alle Werte nur über `bin/gymprint-secret` (liest ohne Echo, schreibt nach `secrets/` mit Gruppe 10001 und Rechten 0440, gibt Werte nie aus). Nie in `.env`, `gymprint.env`, das Repository oder das Image.

```bash
cd /opt/gymprint
openssl rand -base64 32 | sudo -u gymprint bin/gymprint-secret set GYMPRINT_DB_PASSWORD
openssl rand -base64 32 | sudo -u gymprint bin/gymprint-secret set GYMPRINT_OIDC_CLIENT_SECRET      # auch für keycloak-config-cli
openssl rand -base64 32 | sudo -u gymprint bin/gymprint-secret set GYMPRINT_KC_ADMIN_CLIENT_SECRET  # auch für keycloak-config-cli
sudo -u gymprint bin/gymprint-secret set GYMPRINT_VAPID_PRIVATE_KEY   # aus node frontend/tools/vapid-keys.mjs
sudo -u gymprint bin/gymprint-secret set GYMPRINT_AI_KEY_ANTHROPIC    # API-Schlüssel aus der Claude Console (nie ein Abo-Zugang, ADR 0108)
# nur mit Abrechnung der KI-Kosten (ADR 0112, docs/03 A13), Schlüssel des Live-Modus von Stripe
sudo -u gymprint bin/gymprint-secret set GYMPRINT_STRIPE_SECRET_KEY
sudo -u gymprint bin/gymprint-secret set GYMPRINT_STRIPE_WEBHOOK_SECRET
sudo -u gymprint bin/gymprint-secret check
```

Die beiden Client-Geheimnisse erhält der Betrieb des zentralen Keycloak auf einem sicheren Weg (nicht per E-Mail). Das VAPID-Paar wird **einmal** erzeugt und zusätzlich verschlüsselt im Geheimnisspeicher der Betreiber gesichert (B3 Schritt 6); ein neues Paar zwingt alle Geräte, Push neu zu abonnieren.

### 4. Realm `gymprint` im zentralen Keycloak

Der Betrieb des zentralen Keycloak wendet `keycloak/realm/gymprint.yaml` aus dem Release-Tag mit keycloak-config-cli an ([keycloak.md](keycloak.md)), mit `GYMPRINT_KC_REALM=gymprint`, `GYMPRINT_BASE_URL=https://gymprint.<domain>`, den beiden neu erzeugten Geheimnissen und dem echten SMTP-Dienst. Selbstregistrierung bleibt aus (Realm-Datei), nie `keycloak/local/`. Danach den ersten Administrator anlegen (docs/03 B3 Schritt 9).

### 5. Registry und Schlüssel für die CI

Wie in der Testumgebung (testumgebung.md, Abschnitte 3 und 5), mit eigenem Schlüssel `ci-production`:

```bash
sudo -u gymprint docker login ghcr.io -u damaurer      # PAT nur mit read:packages
ssh-keygen -t ed25519 -N '' -C ci-production -f ci-production
echo "command=\"/opt/gymprint/bin/gymprint-deploy\",restrict $(cat ci-production.pub)" | sudo -u gymprint tee -a /opt/gymprint/.ssh/authorized_keys
ssh-keyscan -t ed25519 gymprint.<domain>            # für PRODUCTION_SSH_KNOWN_HOSTS
```

### 6. GitHub

- Settings → Environments → `production`:
  - **Required reviewers:** die Personen, die eine Auslieferung freigeben (mindestens Maurer); „Prevent self-review“ nach Wunsch.
  - Deployment branches and tags: nur Tags `v*`.
  - Secrets: `PRODUCTION_SSH_HOST`, `PRODUCTION_SSH_USER` (`gymprint`), `PRODUCTION_SSH_KEY`, `PRODUCTION_SSH_KNOWN_HOSTS`. Variable: `PRODUCTION_URL` (`https://gymprint.<domain>`).
- Repository-Variable `PRODUCTION_DEPLOY` = `true`. Ohne sie endet `release.yml` nach dem Release.

### 7. Sicherung, Monitoring

- Sicherung: pgBackRest wie in testumgebung.md Abschnitt 7 (#125, ADR 0098): eigene Schlüssel und eigener Bucket für die Produktion, repo2 in einem zweiten Rechenzentrum in Deutschland. Schlüssel und alle übrigen Geheimnisse (auch die VAPID-Schlüssel) zusätzlich versioniert im Geheimnisspeicher der Betreiber; ohne sie ist repo2 nach Verlust des Servers nicht lesbar. Wiederherstellung: [`ops/backup/RESTORE.md`](../../ops/backup/RESTORE.md).
- Überwachung (Prometheus, Alertmanager, Grafana, Loki) und Prüfung von außen: [`ueberwachung.md`](ueberwachung.md).

### 8. Erstes Ausrollen

1. Release erstellen: Tag `vX.Y.Z` auf `main` pushen. `release.yml` baut, prüft, signiert und wartet dann auf die Freigabe in `production`.
2. Freigeben (Actions → Lauf → „Review deployments“). Der Job ruft `deploy <digest>` auf und danach `bin/gymprint-smoke` von außen.
3. Abnahme (unten) durchgehen. Der Start für die ersten Personen folgt danach der Checkliste in [start.md](start.md) (#130).

## Abnahme

| Prüfung | Wie | Erwartung |
|---|---|---|
| TLS | <https://www.ssllabs.com/ssltest/> für `gymprint.<domain>` | Note A oder besser |
| Header | <https://securityheaders.com/> und `bin/gymprint-smoke https://gymprint.<domain>` | Header vollständig (HSTS, CSP, X-Content-Type-Options, Referrer-Policy, Permissions-Policy, frame-ancestors), Smoke-Test bestanden |
| CSP | E2E-Läufe der CI (Fixture `checkCspViolations`) | keine Verstöße |
| Ereignisstrom | Als Administrator im KI-Trainer eine Frage stellen, die lange läuft, oder `curl -N` mit Sitzungs-Cookie auf `/api/ai/runs/<id>/events`; zusätzlich `GYMPRINT_SSE_SECONDS=300 deploy/test/proxy.test.sh` | 5 Minuten ohne Abbruch, Ereignisse kommen sofort (keine Pufferung) |
| Freigabeliste | `sudo -u gymprint bin/gymprint-egress-check` | ohne Proxy kein Weg hinaus, `example.com` abgelehnt, jede Freigabe erreichbar |
| Funktionen über den Proxy | Anmeldung, Einladung, KI-Verbindungstest im Admin-Bereich, Testbenachrichtigung an Android, iOS, Desktop | alles erfolgreich |
| Logs | `logs/caddy/access.log` und `docker compose … logs gymprint egress` nach einer Gym-Suche mit Standort, einem Chat und einer Kopplung | keine Abfrageparameter, Tokens, Koordinaten oder Inhalte; IP-Adressen enden auf `.0` |
| Rücksprung | nach dem zweiten Release: `bin/gymprint-deploy rollback`, danach `status` und Smoke-Test | vorheriges Release läuft, Daten unverändert; danach wieder vorwärts |
| Standort | Vertrag, Rechenzentrum, Sicherungsziel, Keycloak, Log-Sammlung | alle in Deutschland; Ergebnis im Verarbeitungsverzeichnis festhalten |

## Im Betrieb

| Aufgabe | Befehl (als `gymprint` in `/opt/gymprint`) |
|---|---|
| Neues Release | Tag `vX.Y.Z` auf `main`, in GitHub freigeben |
| Laufendes und vorheriges Image | `bin/gymprint-deploy status` |
| Rücksprung | `bin/gymprint-deploy rollback` (gleiche Prüfungen, vorher Sicherung) |
| Prüfung von außen | `bin/gymprint-smoke https://gymprint.<domain>` |
| Freigabeliste prüfen | `bin/gymprint-egress-check` |
| Freigabe ergänzen | Domain in `egress.local.txt` (feste Ziele per Pull Request in `deploy/egress/allowlist.txt`), dann `docker compose --env-file .env --env-file state/image.env restart egress` und `bin/gymprint-egress-check` |
| Logs | `docker compose --env-file .env --env-file state/image.env logs -f gymprint` · Zugriffe: `logs/caddy/access.log` |
| Wartungsseite an · aus · Stand (#130) | `bin/gymprint-maintenance on` · `off` · `status` (ohne Neustart von Caddy; Seite unter `maintenance/www/`) |
| Technische Startprüfung vor Einladungen (#130) | `bin/gymprint-start-check` (Go/No-Go, [start.md](start.md)) |

### Update

1. Release-Hinweise lesen (Schema, Konfiguration, neue Freigaben).
2. Wartungsfenster ankündigen, falls die Hinweise einen längeren Start erwarten (z. B. große Migrationen); sonst ist die App beim Ausrollen etwa 15 Sekunden nicht erreichbar, das aktive Training läuft offline weiter (NFA-04).
3. Ändern sich Dateien unter `deploy/` (Compose, Caddyfile, Squid, Skripte): vor dem Ausrollen vom Release-Tag nach `/opt/gymprint` kopieren (Dateien auf dem Server wie `.env`, `secrets/`, `egress.local.txt` bleiben). Eine geänderte Caddyfile oder Squid-Konfiguration braucht danach `restart caddy` bzw. `restart egress`.
4. Release freigeben. Das Skript sichert, rollt aus, wartet auf readiness und springt sonst selbst zurück; danach Smoke-Test.

### Rücksprung

`bin/gymprint-deploy rollback` startet das vorherige Image mit Signaturprüfung und Sicherung. Das gelingt ohne Rücksicherung, weil Migrationen nach „erst erweitern, später aufräumen“ entstehen (ADR 0005): Ein Release fügt Spalten und Tabellen hinzu, entfernt aber erst im übernächsten, was das vorige noch liest. Hält ein Release das nicht ein, steht es in den Release-Hinweisen; dann Rücksprung nur mit Rücksicherung (testumgebung.md, „Sicherung zurückspielen“).

### Geheimnisse tauschen

- **Client-Geheimnisse (jährlich):** neues Geheimnis mit dem Betrieb des Keycloak setzen, `bin/gymprint-secret set …`, dann `bin/gymprint-deploy deploy <laufender Digest>` (Neustart). Kurz schlägt die Anmeldung fehl, bis beide Seiten den neuen Wert haben.
- **Datenbank-Passwort:** `docker compose … exec postgresql psql -U gymprint -c "ALTER USER gymprint PASSWORD '<neu>'"`, dann `bin/gymprint-secret set GYMPRINT_DB_PASSWORD` und Neustart.
- **LLM-Schlüssel:** neuen Schlüssel beim Anbieter erzeugen, unter **neuem** Namen ablegen (`bin/gymprint-secret set GYMPRINT_AI_KEY_ANTHROPIC_2`), Neustart, in der Administration die KI-Konfiguration auf die neue Referenz umstellen, Verbindungstest, aktiv schalten. Danach den alten Schlüssel beim Anbieter widerrufen und die Datei `secrets/GYMPRINT_AI_KEY_ANTHROPIC` löschen. So läuft der Trainer ohne Unterbrechung weiter.
- **VAPID-Schlüssel:** nur bei Verdacht (docs/03 B9).

## Umstellung einer bestehenden Testumgebung

Für Server, die mit dem Stand von #53 eingerichtet wurden:

1. Neue Dateien aus `deploy/` kopieren, `egress.local.txt` anlegen (Keycloak-Host).
2. Gruppe `gymprint-secrets` (10001) anlegen, `gymprint` hinzufügen. Datenbank-Passwort aus `.env`, beide Client-Geheimnisse und den privaten VAPID-Schlüssel aus `gymprint.env` mit `bin/gymprint-secret set` übernehmen und dort löschen.
3. Caddy-Daten übernehmen, damit keine neuen Zertifikate nötig sind: `docker run --rm -v gymprint_caddy-data:/from -v /opt/gymprint/caddy/data:/to alpine cp -a /from/. /to/`, danach `chown -R 65532:65532 caddy logs`.
4. `bin/gymprint-deploy deploy <laufender Digest>`, danach Smoke-Test und `bin/gymprint-egress-check`. Die alten Volumes `gymprint_caddy-data` und `gymprint_caddy-config` danach löschen.
