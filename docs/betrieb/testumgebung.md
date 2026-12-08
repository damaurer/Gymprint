# Testumgebung `staging` einrichten und betreiben

Die Testumgebung bekommt jeden geprüften Stand von `qs` automatisch (#53, ADR 0028, ADR 0111). Sie läuft mit denselben Dateien wie die Produktion: `deploy/compose.yaml` (PostgreSQL, Gymprint, Caddy, ausgehender Proxy), `deploy/Caddyfile`, `deploy/egress/` und die Skripte unter `deploy/bin/`. Härtung, Freigabeliste und Geheimnisse wie in der Produktion (ADR 0096, [produktion.md](produktion.md)). Kurzfassung im Betriebshandbuch: docs/03 B3a.

## Einmal einrichten

### 1. Server

- Linux-Server in einem Rechenzentrum in Deutschland (Vertrag mit Auftragsverarbeitung), mindestens 2 vCPU, 4 GB RAM, 40 GB SSD für Gymprint und PostgreSQL zusammen.
- Docker Engine mit Compose-Plugin (ab 2.24), `curl`, `flock` (util-linux) und cosign ab 2.4 (Paket der Distribution oder als Container, siehe `deploy.env.example`).
- Firewall: eingehend nur 22 (SSH), 80 und 443 (TCP und UDP).
- DNS: `A`/`AAAA` der Subdomain, z. B. `staging.gymprint.<domain>`, auf den Server.

### 2. Dateien

```bash
sudo groupadd --gid 10001 gymprint-secrets
sudo useradd --system --create-home --home-dir /opt/gymprint --groups docker,gymprint-secrets gymprint
sudo -u gymprint git -C /tmp clone --depth 1 --branch qs https://github.com/damaurer/Gymprint.git gymprint-src
sudo -u gymprint cp -r /tmp/gymprint-src/deploy/. /opt/gymprint/
cd /opt/gymprint
sudo -u gymprint cp .env.example .env
sudo -u gymprint cp gymprint.env.example gymprint.env
sudo -u gymprint cp deploy.env.example deploy.env
sudo -u gymprint cp egress.local.txt.example egress.local.txt
sudo chmod 600 .env gymprint.env
sudo install -d -o 65532 -g 65532 -m 700 caddy/data caddy/config logs/caddy
openssl rand -base64 32 | sudo -u gymprint bin/gymprint-secret set GYMPRINT_DB_PASSWORD
sudo -u gymprint bin/gymprint-secret set GYMPRINT_OIDC_CLIENT_SECRET
sudo -u gymprint bin/gymprint-secret set GYMPRINT_KC_ADMIN_CLIENT_SECRET
sudo -u gymprint bin/gymprint-secret set GYMPRINT_AI_KEY_ANTHROPIC   # API-Schlüssel aus der Claude Console (nie ein Abo-Zugang, ADR 0108)
```

Der KI-Schlüssel wird nur beim Start von Gymprint gelesen. Wird er später gesetzt oder ersetzt, danach `bin/gymprint-deploy deploy <laufender Digest>` (Neustart). In der Administration (KI-Anbieter) muss die Schlüssel-Referenz der Konfiguration genau so heißen wie die Datei in `secrets/`; der Hinweis „Im Geheimnisspeicher vorhanden“ zeigt das vor dem Verbindungstest. Fehlt der Wert, scheitert der Verbindungstest gleich im ersten Schritt „Erreichbarkeit“ (0 ms) mit „Der Schlüssel fehlt im Geheimnisspeicher“.

- `.env`: Domain, Kontaktadresse für Let's Encrypt. `GYMPRINT_ROBOTS` bleibt `noindex, nofollow`.
- `gymprint.env`: Issuer des Realms `gymprint-staging`, Adresse der Keycloak-Konsole. Geheimnisse nur über `bin/gymprint-secret` in `secrets/`, nie in diesen Dateien.
- `egress.local.txt`: Host des zentralen Keycloak (ausgehende Freigabeliste).
- `deploy.env`: bleibt für die Testumgebung wie in der Vorlage (Signatur von `ci.yml` auf `qs`).
- Ändern sich `compose.yaml`, `Caddyfile` oder das Skript im Repository, die Dateien auf dem Server von Hand nachziehen und `bin/gymprint-deploy deploy <laufender Digest>` aufrufen. Eine geänderte `Caddyfile` erkennt Compose dabei nicht (eingehängte Datei, Verwaltungs-API aus): danach zusätzlich `docker compose --env-file .env --env-file state/image.env restart caddy`. Die CI überträgt nur Images, keine Dateien. Nach Änderungen an `egress/` oder `egress.local.txt`: `restart egress` und `bin/gymprint-egress-check`. Eine Testumgebung vom Stand #53 zieht nach [produktion.md, „Umstellung“](produktion.md#umstellung-einer-bestehenden-testumgebung) um.

### 3. Zugriff auf die Registry

Das Repository ist privat, also auch das Image. Auf dem Server als Benutzer `gymprint` einmal anmelden, mit einem Personal Access Token (classic) nur mit `read:packages`:

```bash
sudo -u gymprint docker login ghcr.io -u damaurer
```

### 4. Realm `gymprint-staging` im zentralen Keycloak

Der Betrieb des zentralen Keycloak wendet `keycloak/realm/gymprint.yaml` wie in [keycloak.md](keycloak.md) an, mit eigenen Werten:

| Variable | Wert für staging |
|---|---|
| `GYMPRINT_KC_REALM` | `gymprint-staging` |
| `GYMPRINT_KC_DISPLAY_NAME` | `Gymprint Test` |
| `GYMPRINT_BASE_URL`, `GYMPRINT_DEV_URL` | `https://staging.gymprint.<domain>` |
| `GYMPRINT_OIDC_CLIENT_SECRET`, `GYMPRINT_KC_ADMIN_CLIENT_SECRET` | neue Geheimnisse, nur für staging; dieselben Werte in `gymprint.env` |
| `GYMPRINT_SMTP_*` | echter SMTP-Dienst |

Nur `keycloak/realm/`, nie `keycloak/local/`. Danach den ersten Administrator im Realm `gymprint-staging` anlegen (docs/03 B3 Schritt 9); alle Testkonten kommen über Einladungen an die Testadressen.

### 5. Schlüssel für die CI

```bash
ssh-keygen -t ed25519 -N '' -C ci-staging -f ci-staging
# Öffentlichen Schlüssel auf das Skript beschränken:
echo "command=\"/opt/gymprint/bin/gymprint-deploy\",restrict $(cat ci-staging.pub)" | sudo -u gymprint tee -a /opt/gymprint/.ssh/authorized_keys
ssh-keyscan -t ed25519 staging.gymprint.<domain>   # Ausgabe für STAGING_SSH_KNOWN_HOSTS
```

`/opt/gymprint/.ssh` vorher mit Rechten 700 anlegen. Den privaten Schlüssel nur in GitHub hinterlegen und lokal löschen.

### 6. GitHub

- Unter Settings → Environments die Umgebung `staging` anlegen, Deployment-Branch nur `qs`.
  - Secrets: `STAGING_SSH_HOST`, `STAGING_SSH_USER` (`gymprint`), `STAGING_SSH_KEY` (privater Schlüssel), `STAGING_SSH_KNOWN_HOSTS`.
  - Variable: `STAGING_URL` (`https://staging.gymprint.<domain>`, ohne Schrägstrich am Ende).
- Unter Settings → Secrets and variables → Actions → Variables die Repository-Variable `STAGING_DEPLOY` = `true`. Ohne sie laufen die Jobs **Image für staging** und **Auslieferung staging** nicht.
- Läuft die Testumgebung auf dem Server der Plattform [LinuxServerSetup](https://github.com/damaurer/LinuxServerSetup) (dort `docs/gymprint.md`), statt `STAGING_DEPLOY` nur `STAGING_IMAGE` = `true` setzen: Die CI baut und signiert dann nur das Image `:qs`, der Server holt es selbst ab, prüft die Signatur von `ci.yml` auf `qs` und rollt aus. Die Umgebung `staging` und ihre SSH-Secrets braucht es dann nicht. Für die Produktion dort ebenso: `PRODUCTION_DEPLOY` nicht setzen, der Server holt `:latest` nach jedem Release.

### 7. Sicherung (pgBackRest, #125, ADR 0098)

Die Datenbank läuft im Image `gymprint-postgres` mit pgBackRest (`GYMPRINT_DB_IMAGE` in `.env`, Digest aus dem CI-Job **Datenbank-Image** bzw. `ops/backup/postgres/build.sh --push`). Einmal einrichten:

```bash
# Schlüssel der Datensicherung (landen in secrets-backup/, nur PostgreSQL sieht sie); Werte auch in den Geheimnisspeicher
openssl rand -base64 48 | sudo -u gymprint bin/gymprint-secret set GYMPRINT_BACKUP_CIPHER_PASS
openssl rand -base64 48 | sudo -u gymprint bin/gymprint-secret set GYMPRINT_BACKUP_REPO2_CIPHER_PASS
sudo -u gymprint bin/gymprint-secret set GYMPRINT_BACKUP_S3_KEY
sudo -u gymprint bin/gymprint-secret set GYMPRINT_BACKUP_S3_KEY_SECRET
# .env: GYMPRINT_DB_IMAGE, GYMPRINT_BACKUP_S3_BUCKET, _ENDPOINT, _REGION, _REPO2_QUOTA_BYTES (Vorlage .env.example)

# Firewall: aus dem Netz backup nur der S3-Endpunkt (Adresse und Port des Anbieters einsetzen)
sudo iptables -I DOCKER-USER -s 172.30.125.0/24 -j DROP
sudo iptables -I DOCKER-USER -s 172.30.125.0/24 -d <S3-Adresse> -p tcp --dport 443 -j ACCEPT
sudo iptables -I DOCKER-USER -s 172.30.125.0/24 -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
sudo netfilter-persistent save

# Nach dem ersten Ausrollen mit dem neuen Image: Stanza und erste Vollsicherung
sudo -u gymprint bin/gymprint-backup stanza
sudo -u gymprint bin/gymprint-backup full

sudo cp /opt/gymprint/systemd/gymprint-backup@.service /opt/gymprint/systemd/gymprint-backup-*.timer \
  /opt/gymprint/systemd/gymprint-realm-drift.* /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now gymprint-backup-full.timer gymprint-backup-verify.timer gymprint-backup-probe.timer \
  gymprint-backup-metrics.timer gymprint-realm-drift.timer
```

- Realm-Abgleich: `/opt/gymprint/keycloak-export.env` (Rechte 600, Inhalt wie `gymprint-keycloak.env` für keycloak-config-cli: `KEYCLOAK_URL` und Zugang) und `/opt/gymprint/keycloak/gymprint.yaml` (aus `keycloak/realm/`, mit jedem Release kopieren).
- node_exporter liest die Kennzahlen aus `/opt/gymprint/state/metrics/` (ueberwachung.md).
- Umstieg von `pg_dump`: alter Timer `gymprint-backup.timer` abschalten und löschen (`systemctl disable --now gymprint-backup.timer`), Dumps unter `backups/` nach 30 Tagen löschen. Das neue Image übernimmt das bestehende Volume `postgresql-data` unverändert.
- Wiederherstellung: [`ops/backup/RESTORE.md`](../../ops/backup/RESTORE.md); vierteljährliche Probe auf dieser Umgebung, Protokoll in [`wiederherstellungsproben.md`](wiederherstellungsproben.md).

### 8. Erstes Ausrollen und Rücksprung proben

1. `develop` nach `qs` mergen (oder den CI-Lauf auf `qs` neu starten). Der Job **Auslieferung staging** zeigt die Ausgabe des Skripts.
2. Im Browser `https://staging.gymprint.<domain>` öffnen, mit dem Administrator anmelden.
3. Nach dem zweiten Ausrollen den Rücksprung einmal proben:

```bash
sudo -u gymprint /opt/gymprint/bin/gymprint-deploy status
sudo -u gymprint /opt/gymprint/bin/gymprint-deploy rollback
sudo -u gymprint /opt/gymprint/bin/gymprint-deploy status   # laufend und vorherig getauscht
```

Danach wieder vorwärts: `deploy <Digest aus status>` oder der nächste Merge.

## Im Betrieb

| Aufgabe | Befehl (als `gymprint` in `/opt/gymprint`) |
|---|---|
| Laufendes und vorheriges Image, letzte Läufe | `bin/gymprint-deploy status` |
| Zurück auf das vorherige Image | `bin/gymprint-deploy rollback` |
| Bestimmtes signiertes Image ausrollen | `bin/gymprint-deploy deploy sha256:<digest>` |
| Sicherung jetzt | `bin/gymprint-deploy backup` |
| Logs der App | `docker compose --env-file .env --env-file state/image.env logs -f gymprint` |
| Sicherung zurückspielen | App stoppen (`… stop gymprint`), `… exec -T postgresql pg_restore -U gymprint -d gymprint --clean --if-exists < backups/<datei>.dump`, danach `bin/gymprint-deploy deploy <Digest passend zur Sicherung>` |

- Startet ein neues Image nicht innerhalb von 180 Sekunden, kehrt das Skript selbst zum vorherigen zurück, und der CI-Lauf wird rot. Ursache in den Logs der App suchen.
- Ein Image ohne gültige Signatur von `ci.yml` auf `qs` lehnt das Skript ab, ohne etwas zu ändern.
- Testumgebung zurücksetzen: `… down -v` löscht Datenbank und Zertifikate; danach `bin/gymprint-deploy deploy <Digest>`. Konten bleiben in Keycloak.

## Gerätetests

Nach jedem Ausrollen, das Anmeldung, PWA, Offline-Verhalten oder Geräte-Funktionen ändert, und vor jedem Release. Ergebnis als Kommentar im Pull Request oder Issue (Gerät, Betriebssystem, Browser, Datum, Befund).

| Gerät | Mindestens |
|---|---|
| Android | aktuelles Chrome, als installierte App |
| iOS / iPadOS | ab 16.4, Safari, über „Zum Home-Bildschirm“ installiert |
| Desktop | Chrome oder Edge (installiert), Firefox, Safari auf macOS |

Prüfpunkte:

- [ ] Adresse lädt mit gültigem Zertifikat, `http://` leitet auf `https://` um.
- [ ] Einladung kommt an (Absender, Gymprint-Design), Passwort setzen führt auf `/welcome`.
- [ ] Anmeldung mit „Angemeldet bleiben“; nach Neustart des Geräts noch angemeldet.
- [ ] Datenschutzhinweise bestätigen, danach Dashboard.
- [ ] Installation als App (Android: Installieren, iOS: Teilen → Zum Home-Bildschirm, Desktop: Symbol in der Adressleiste); App startet ohne Browserleiste mit Gymprint-Icon.
- [ ] Offline (Flugmodus): App startet, eine Einstellung ändern, Statuszeile zeigt ausstehende Änderung; wieder online wird sie übertragen und ist auf einem zweiten Gerät sichtbar.
- [ ] Update: nach dem nächsten Ausrollen erscheint der Hinweis auf eine neue Version, nach Bestätigung läuft sie.
- [ ] Datenexport lädt eine Datei, auch offline.
- [ ] Abmelden mit leerer Warteschlange, erneut anmelden.
- [ ] Web Push (#91): VAPID-Schlüssel in `gymprint.env` gesetzt. Je Gerät (Android Chrome, iOS ab 16.4 als installierte App, Desktop) unter Einstellungen → Geräte „Benachrichtigungen aktivieren“, dann App schließen und von einem anderen Gerät „Test senden“: Die Benachrichtigung kommt bei geschlossener App an, Antippen öffnet Einstellungen → Geräte. Ein Gerät in der Liste entfernen: Es erhält danach keinen Test mehr. Abmelden: Das Gerät erhält nichts mehr. Erlaubnis im Browser blockieren: Die App zeigt die Schritte zur Freigabe; iOS in Safari ohne Installation zeigt den Installationshinweis.
- [ ] Mit den späteren Aufgaben ergänzen: Mikrofon und Spracherkennung (#73), Standort (#86), Erinnerungen per Web Push (#92), Kamera und QR-Code (#117).
