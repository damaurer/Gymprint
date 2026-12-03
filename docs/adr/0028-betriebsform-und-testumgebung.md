# ADR 0028: Betriebsform und Testumgebung

- Status: angenommen
- Datum: 26.11.2026
- Aufgabe: #53 (Schritt 30 von 115), Epic #20 Qualität, Betrieb und Start
- Anforderungen: NFA-05 · TNFA-08 · E-08
- Bezug: docs/02 §6 · docs/03 B1 bis B5, B9 · ADR 0003 (Image mit Jib) · ADR 0004 (CI/CD) · ADR 0015 (Realm als Code)
- Teilweise ersetzt durch: ADR 0098 (staging bekommt den Stand von `qs` statt `develop`, Signatur von `ci.yml` auf `refs/heads/qs`)

## Kontext

E-08 legt nur fest: Container auf einem Server in Deutschland, Sicherungen ebenfalls in Deutschland. Offen war die Orchestrierung. Gymprint ist ein Monolith mit einer Instanz, dazu PostgreSQL und ein Reverse Proxy; Keycloak wird zentral betrieben. Vieles lässt sich nur auf echten Geräten prüfen (Installation als PWA, Web Push auf iOS, Kamera, Standort, Mikrofon, Offline im Studio). Dafür braucht es früh eine Testumgebung mit HTTPS, die jeden Stand von `develop` ohne Handarbeit bekommt.

## Entscheidung

### Betriebsform: Docker Compose auf einem Server

- Ein Linux-Server mit Docker in einem Rechenzentrum in Deutschland, Vertrag mit Auftragsverarbeitung. Kein Kubernetes: für eine Instanz brächte es nur Aufwand und weitere Komponenten.
- `deploy/compose.yaml` mit drei Diensten: `postgresql` (eigenes Volume, nur im internen Netz ohne Verbindung nach außen), `gymprint` (Image nur per Digest, zusätzlich auf `127.0.0.1:8080` für die Gesundheitsprüfung) und `caddy` (einziger Dienst auf 80 und 443). Alle Images per Digest.
- **Caddy** als Reverse Proxy: holt und erneuert TLS-Zertifikate selbst über Let's Encrypt, eine Datei `deploy/Caddyfile` ohne Zusatzmodule. Traefik bietet dasselbe, ist aber auf Labels und Docker-Zugriff ausgelegt; Caddy braucht keinen Zugriff auf den Docker-Socket. Einstellungen: keine Kompression am Proxy (die App komprimiert nur statische Dateien, BREACH), keine Pufferung für Server-Sent Events, Lese-Zeitlimit 5 Minuten, Zugriffsprotokoll ohne Abfrageparameter (Koordinaten, docs/03 B8) und ohne Referer, Verwaltungs-API aus. Sicherheitsheader setzt weiter die App (ADR 0006).
- Umgebungen unterscheiden sich nur in `.env` (Domain, Datenbank-Passwort, `X-Robots-Tag`), `gymprint.env` (Keycloak-Realm, Geheimnisse) und `deploy.env` (welche Signatur gilt). Die Produktion (#123) übernimmt die Dateien.

### Testumgebung `staging`

- Eigene Subdomain, eigener Server oder eigenes Verzeichnis `/opt/gymprint` mit eigener Datenbank. Daten, Logs und Sicherungen bleiben auf dem Server in Deutschland.
- **Eigener Realm `gymprint-staging` im zentralen Keycloak**, angewendet aus derselben Datei `keycloak/realm/gymprint.yaml` mit `GYMPRINT_KC_REALM=gymprint-staging` und eigenen Geheimnissen und Adressen. Ein eigener Client im Realm `gymprint` reichte nicht: Testkonten, Rollen und Sitzungen wären mit der Produktion gemischt. `KeycloakRealmIT` prüft, dass beide Realms nebeneinander bestehen und der zweite den ersten nicht ändert. Testkonten nur über Einladungen (keine Selbstregistrierung, keine Konten aus `keycloak/local/`). E-Mails über einen echten SMTP-Dienst; Empfänger sind die eingeladenen Testadressen.
- Suchmaschinen: `X-Robots-Tag: noindex, nofollow` am Proxy für jede Antwort. Ohne Einladung kommt niemand über die Anmeldung hinaus.

### Auslieferung aus der CI

- Nach einem Push auf `develop`, wenn **Backend**, **Frontend**, **Sicherheit** und **End-to-End** grün sind, baut der Job `staging-image` in `ci.yml` das Image mit Jib, überträgt es als `ghcr.io/damaurer/gymprint:develop-<sha>` und signiert den Digest schlüssellos mit cosign. Tests und Trivy laufen nicht noch einmal; sie liefen im selben Lauf für denselben Commit.
- Der Job `staging-deploy` (GitHub-Umgebung `staging`) ruft per SSH `deploy <digest>` auf. Der Schlüssel der CI darf auf dem Server nur `bin/gymprint-deploy` ausführen (`command=…,restrict` in `authorized_keys`). Das Skript nimmt nur `deploy sha256:<64 Hex>`, `rollback`, `status` und `backup` an (`backup` entfällt mit #125, ADR 0098). Danach prüft der Job von außen readiness und `X-Robots-Tag`.
- Beide Jobs laufen nur, wenn die Repository-Variable `STAGING_DEPLOY` auf `true` steht; bis der Server steht, bleibt die CI wie bisher.
- Läufe auf `develop` und `main` brechen sich nicht mehr gegenseitig ab (`cancel-in-progress` nur für Pull Requests), damit kein Ausrollen mittendrin endet.

### Ausrollen und Rücksprung auf dem Server

`deploy/bin/gymprint-deploy`, hält eine Sperre gegen parallele Läufe:

1. Signatur prüfen: `cosign verify` gegen die Identität `…/.github/workflows/ci.yml@refs/heads/develop` und den Aussteller von GitHub Actions (Produktion später `release.yml` auf Tags). Ohne gültige Signatur ändert sich nichts.
2. Image per Digest ziehen, Datenbank sichern (`pg_dump -Fc` nach `backups/`, die letzten 14 bleiben; seit #125 pgBackRest mit Wiederherstellungspunkt, ADR 0098).
3. `state/image.env` schreiben, `docker compose up -d`. Liquibase läuft beim Start der App.
4. Auf `/management/health/readiness` warten (180 Sekunden). Wird die App nicht bereit, startet das Skript das vorherige Image und endet mit Fehler; der CI-Lauf wird rot.
5. `state/current` und `state/previous` merken die Digests, `state/history.log` jeden Lauf.

`rollback` rollt `state/previous` mit denselben Schritten aus. Schemaänderungen bleiben abwärtskompatibel (erweitern, umstellen, aufräumen, ADR 0005), sonst wäre ein Rücksprung nur mit Rücksicherung möglich. Beim Ausrollen ist die App etwa zehn Sekunden nicht erreichbar; für die Testumgebung genügt das, für die Produktion entscheidet #123.

Nächtlich sichert ein systemd-Timer die Datenbank (`deploy/systemd/`). Verschlüsselte Sicherung an einem zweiten Standort in Deutschland, Point-in-Time-Recovery und Aufbewahrungsjobs kommen mit #125.

### Fehler im Image behoben

Bei der Probe startete das Jib-Image nicht: Jib übernimmt anders als das ausführbare JAR auch die optionale Abhängigkeit `spring-boot-docker-compose`, die dann `compose.yaml` sucht. Das Image setzt jetzt `SPRING_DOCKER_COMPOSE_ENABLED=false`. Bisher fiel das nicht auf, weil CI und E2E das JAR starten und Trivy das Image nur prüft.

### Prüfung

- `deploy/test/check.sh` (in der CI im Check **Sicherheit**): Tests des Skripts mit Platzhaltern für docker, cosign und curl (erstes Ausrollen, Sicherung, Rücksprung, automatischer Rücksprung, unsigniertes Image, ungültige Eingaben, Befehle über SSH, Aufbewahrung), shellcheck, `caddy validate` und `docker compose config` (Digests, PostgreSQL nicht veröffentlicht, App nur auf 127.0.0.1).
- Probe am 26.11.2026 in der Sandbox mit echten, mit einem lokalen Schlüssel signierten Images in einer lokalen Registry, Caddy mit lokalem Zertifikat: Ausrollen, zweites Ausrollen mit Sicherung, Rücksprung, defektes Image mit automatischem Rücksprung, unsigniertes Image abgelehnt; HTTPS mit `X-Robots-Tag`, HSTS und CSP; Weiterleitung zur Anmeldung mit `https`-Redirect-URI; Zugriffsprotokoll ohne Abfrageparameter.

## Folgen

- Für den Betrieb nötig, bevor `STAGING_DEPLOY` an geht: Server und Domain, Realm `gymprint-staging` im zentralen Keycloak, SMTP-Zugang, Secrets der Umgebung `staging` in GitHub, Lesezugriff des Servers auf GHCR. Schritte in `docs/betrieb/testumgebung.md`.
- Der Rücksprung auf dem echten Server ist nach dem ersten Ausrollen einmal zu proben, die Gerätetests laufen nach der Checkliste dort.
- cosign-Signaturen landen im öffentlichen Transparenzlog von Sigstore (Repository-Name, Workflow, Branch; ADR 0004).
- Ein Image je Merge auf `develop` liegt in GHCR. Alte Fassungen aufräumen kommt mit #125.

## Alternativen

- **Kubernetes (k3s):** Rollouts und Health-Checks eingebaut, aber weitere Komponenten für eine Instanz. Verworfen.
- **Traefik:** gleichwertig für TLS, braucht für die Erkennung den Docker-Socket. Verworfen zugunsten von Caddy.
- **Ziehen vom Server aus (Watchtower o. ä.):** kein eingehender SSH-Zugang, aber keine Signaturprüfung vor dem Start und kein Ergebnis in der CI. Verworfen.
- **Eigener Keycloak auf dem Testserver:** unabhängig vom zentralen Betrieb, aber ein zweiter Keycloak zum Pflegen und keine Probe der echten Anbindung. Verworfen.
