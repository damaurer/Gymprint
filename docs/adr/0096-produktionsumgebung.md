# ADR 0096: Produktionsumgebung – Härtung, ausgehende Freigabeliste und Auslieferung

- Status: angenommen
- Datum: 28.11.2026
- Teilweise abgelöst durch: ADR 0115 (Photon entfällt: Netz `internal` nur noch PostgreSQL und Gymprint, `http.nonProxyHosts` ohne Photon, `OutboundHttp.internal()` entfernt)
- Aufgabe: #123 (Schritt 100 von 115), Epic #20 Qualität, Betrieb und Start
- Anforderungen: NFA-04, NFA-05 · TNFA-04, TNFA-08 · E-08
- Bezug: docs/01 §7 · docs/02 §1, §5, §6 · docs/03 B1 bis B5, B9 · ADR 0006 (Sicherheitsheader, Logging) · ADR 0028 (Betriebsform, Testumgebung)

## Kontext

Die Testumgebung (#53, ADR 0028) läuft mit Docker Compose, Caddy, signierten Images und einem Skript für Ausrollen und Rücksprung. Für die Produktion fehlten: ein Weg ins Internet nur über freigegebene Ziele, die Härtung der Container, Geheimnisse außerhalb von Umgebungsdateien, Protokolle ohne volle IP-Adressen und mit Frist, eine Freigabe vor dem Ausrollen und eine Prüfung von außen danach. Die ausgehenden Clients wurden bisher an mehreren Stellen einzeln gebaut, Photon ausdrücklich ohne Proxy, die anderen mit oder ohne Angabe.

## Entscheidung

### Eine Datei für beide Umgebungen

`deploy/compose.yaml` bleibt die einzige Beschreibung; staging und Produktion unterscheiden sich nur in Dateien auf dem Server (`.env`, `gymprint.env`, `deploy.env`, `egress.local.txt`, `secrets/`). Die Härtung gilt damit auch für staging, das so prüft, was die Produktion bekommt. Einrichtung: `docs/betrieb/produktion.md`.

### Netze und ausgehender Proxy

- Drei Netze: `internal` (PostgreSQL, Gymprint, Photon; ohne Verbindung nach außen), `app` (Gymprint, Caddy, egress; ebenfalls ohne Verbindung nach außen) und `public` (nur Caddy und egress). Gymprint hat damit keinen direkten Weg ins Internet; auch ein Client, der den Proxy übergeht, scheitert.
- **egress** ist Squid (Image `ubuntu/squid` von Canonical, per Digest), als Benutzer `proxy`, schreibgeschützt, ohne Cache und Dateien. Er lässt nur `CONNECT` auf Port 443 zu Domains aus zwei Listen durch: `deploy/egress/allowlist.txt` im Repository (Push-Dienste, LLM-Anbieter) und `egress.local.txt` auf dem Server (zentraler Keycloak, Suchdienst, in Ausbaustufe 2 Herstellerquellen). Unverschlüsseltes HTTP, andere Ports und alles andere: 403. Das Protokoll enthält nur Methode, Domain, Port und Ergebnis, nie Pfade oder Abfragen. Squid statt eines HTTP-Proxys in Caddy: Caddy hat kein Forward-Proxy-Modul ohne eigenen Build, und Squids `dstdomain` ist die übliche, geprüfte Form für Domain-Listen.
- Java bekommt den Proxy über `JDK_JAVA_OPTIONS` (`https.proxyHost=egress`, `http.nonProxyHosts` für PostgreSQL und Photon).
- **Alle HTTP-Clients über `app.gymprint.net.OutboundHttp`:** `external()` für Ziele im Internet (über den Proxy aus den Systemeigenschaften), `internal()` für Dienste im internen Netz (nie über den Proxy). Der JDK-`HttpClient` nimmt den Proxy aus `https.proxyHost` zwar auch ohne Angabe (Vorgabe ist `ProxySelector.getDefault()`, in der Prüfung am 28.11. nachgemessen); `OutboundHttp` macht die Wahl aber an einer Stelle sichtbar und verhindert, dass ein Client für ein externes Ziel `NO_PROXY` oder einen eigenen Selector setzt oder ein internes Ziel versehentlich über den Proxy geht. Web Push (`PushSender`), die Keycloak-Admin-API (`KeycloakAdminClient`) und die Token-Abfragen von Anmeldung und Erneuerung (`OidcClientConfiguration`, sonst baut Spring Security einen eigenen `RestClient`) nutzen jetzt `OutboundHttp.external()`; Schlüssel und Benutzerinfo holt Spring Security über `RestTemplate` (`HttpURLConnection`), das den Proxy ebenfalls aus den Systemeigenschaften nimmt. Die ArchUnit-Regel `OUTBOUND_HTTP_ONLY_THROUGH_OUTBOUND_HTTP` verbietet `HttpClient.newBuilder()`, `newHttpClient()`, `new JdkClientHttpRequestFactory()`, `RestClient.create()` und `new RestTemplate()` außerhalb von `app.gymprint.net`.
- Prüfungen: `OutboundProxyTest` (Platzhalter-Proxy sieht `CONNECT` für externe Clients und Token-Abfragen, keinen für interne), `EgressAllowlistTest` (jeder Host aus `gymprint.push.allowed-hosts` und `gymprint.ai.regions` steht in der Liste), `deploy/test/proxy.test.sh` (abgelehnt, durchgelassen, Platzhalter, Port, HTTP, Protokoll) und auf dem Server `bin/gymprint-egress-check` (ohne Proxy kein Weg hinaus, nicht freigegeben 403, jede Freigabe erreichbar).

### Härtung der Container

- Kein Container als root: PostgreSQL als 999 (Volume gehört ihm schon), Gymprint als 65532 (Image), Squid als 13, Caddy als 65532. Caddy bindet 80 und 443 über `net.ipv4.ip_unprivileged_port_start=0`; `NET_BIND_SERVICE` bleibt nur in der Begrenzungsmenge, weil das Programm im Image die Datei-Capability trägt und der Kernel es sonst nicht startet.
- Alle Container `read_only`, beschreibbar nur Volumes, Bind-Mounts und `tmpfs`; `cap_drop: ALL`, `no-new-privileges`, Grenzen für Speicher, CPU und Prozesse nach B2; kein Docker-Socket; Docker-Logs mit Treiber `local` und Größenbegrenzung.
- Caddy-Daten liegen in `caddy/data` und `caddy/config` (Bind-Mounts, Besitzer 65532) statt in benannten Volumes, deren Wurzel root gehört.
- `deploy/test/check.sh` prüft die aufgelöste Compose-Konfiguration: Digest, `read_only`, Capabilities, `no-new-privileges`, Grenzen, kein Socket, kein root, Gymprint und PostgreSQL ohne Netz nach außen, veröffentlichte Ports nur bei Caddy (8080 nur auf 127.0.0.1), Proxy gesetzt, keine Geheimnisse als Umgebungsvariablen.

### Geheimnisse

- Eine Datei je Wert in `secrets/` (Dateiname = Variable, z. B. `GYMPRINT_OIDC_CLIENT_SECRET`), Gruppe 10001, Rechte 0440; Gymprint liest sie über `SPRING_CONFIG_IMPORT=configtree:/run/secrets/gymprint/` unter demselben Namen, PostgreSQL über `POSTGRES_PASSWORD_FILE`. So stehen sie weder im Repository noch im Image noch in `docker inspect`. Docker Secrets im engeren Sinn (Swarm) brächten dasselbe nur mit Swarm; Compose hängt `secrets:` ohnehin als Datei ein, ohne Rechte setzen zu können.
- `bin/gymprint-secret set NAME` liest den Wert ohne Echo, schreibt ihn mit den richtigen Rechten und gibt ihn nie aus; `list` zeigt nur Namen, `check` die Pflichtwerte. `bin/gymprint-deploy` rollt ohne Datenbank-Passwort und ohne `egress.local.txt` nicht aus.
- API-Schlüssel der KI (`GYMPRINT_AI_KEY_*`, ADR 0069) liegen ebenso in `secrets/`; der Tausch ist im Runbook beschrieben (neuen Schlüssel unter neuem Namen ablegen, neu starten, Konfiguration umstellen und testen, alten löschen).

### Reverse Proxy und Protokolle

- Sicherheitsheader setzt weiter die App (ADR 0006, CSP mit Nonce ohne Inline-Skripte). Caddy ergänzt HSTS, `X-Content-Type-Options`, `Referrer-Policy` und eine sperrende CSP nur, wo die Antwort keine hat (z. B. 502 beim Start), und entfernt `Server`. Keine Kompression, keine Pufferung, Lese-Zeitlimit 6 Minuten (Ereignisströme dauern höchstens 5 Minuten, Herzschlag alle 15 Sekunden).
- Zugriffsprotokoll als Datei `logs/caddy/access.log`: ohne Abfrageparameter, Referer und Location, IP-Adressen auf /24 bzw. /48 gekürzt, nach `GYMPRINT_ACCESS_LOG_KEEP` (Vorgabe 7 Tage) gelöscht. Cookie, Set-Cookie und Authorization schwärzt Caddy selbst.
- Die Gesundheitsprüfung von `bin/gymprint-deploy` läuft über Caddy auf `127.0.0.1:8080` (nur `/management/health/*`), weil Gymprint selbst keinen veröffentlichten Port mehr hat.
- `deploy/test/proxy.test.sh` startet Caddy mit dieser Caddyfile vor einem Platzhalter: Header, keine Kompression, Protokoll ohne Koordinaten, Tokens, Codes, Referer, Location und Anmeldedaten, gekürzte IP, Ereignisstrom ohne Pufferung bis zum Ende (`GYMPRINT_SSE_SECONDS=300` für die Abnahme über 5 Minuten).

### CSP-Verstöße in Playwright

Das automatische Fixture `checkCspViolations` in `frontend/e2e/fixtures.ts` meldet jeden Verstoß gegen die CSP auf Seiten der App (Ereignis `securitypolicyviolation` und Meldungen der Browser); jeder E2E-Test bricht damit ab.

### Auslieferung in die Produktion

- `release.yml` (Tag `v*` auf `main`, ADR 0111) baut, prüft, signiert und gibt den Digest weiter. Der Job **Auslieferung Produktion** läuft in der GitHub-Umgebung `production` mit Pflicht-Freigabe (Required reviewers, nur Tags `v*`) und nur, wenn die Repository-Variable `PRODUCTION_DEPLOY` auf `true` steht. Er ruft per SSH `deploy <digest>` auf (Schlüssel auf das Skript beschränkt) und danach `bin/gymprint-smoke` von außen.
- Der Server prüft die Signatur mit `GYMPRINT_COSIGN_IDENTITY_REGEXP` gegen `release.yml` auf `refs/tags/vX.Y.Z`; Images von `qs` (vor ADR 0111 `develop`) oder aus einem anderen Workflow lehnt er ab. Danach wie in ADR 0028: sichern, starten, Liquibase beim Start, readiness, sonst automatischer Rücksprung.
- `bin/gymprint-smoke` (auch für staging): readiness, HSTS ≥ 1 Jahr, `nosniff`, `Referrer-Policy`, `Permissions-Policy` nur `self` für Kamera, Mikrofon, Standort, CSP mit `frame-ancestors 'none'` und ohne `unsafe-inline`, `X-Robots-Tag`, kein `Server`, HTTP leitet um, TLS 1.1 abgelehnt, Betriebsendpunkte geschützt.
- Ausfall beim Ausrollen etwa 15 Sekunden (Neustart einer Instanz). Für NFA-04 genügt das mit angekündigten Wartungsfenstern; das aktive Training läuft offline weiter. Kein Blue-Green: Es bräuchte zwei Instanzen gegen dieselbe Datenbank und damit Migrationen, die zwei Fassungen gleichzeitig vertragen, ohne dass das für eine Instanz nötig wäre.

### Probe

Am 28.11.2026 in der Sandbox mit dem echten Image (Jib), lokaler Registry und mit einem lokalen Schlüssel signierten Images: Stapel gehärtet gestartet (alle Container ohne root und schreibgeschützt, Passwort aus `secrets/`), Smoke-Test bestanden, `gymprint-egress-check` (direkt kein Weg hinaus, nicht freigegeben 403; die Sandbox hat für Squid keinen Weg ins Internet, die Erreichbarkeit der Freigaben prüft das Skript erst auf dem Server), Ausrollen mit Sicherung, Rücksprung, nicht startendes Image mit automatischem Rücksprung, unsigniertes Image abgelehnt. Ereignisstrom über 5 Minuten durch Caddy ohne Abbruch, erstes Ereignis nach unter einer Sekunde, Abstand gleich dem Herzschlag.

## Folgen

- Vor dem ersten Ausrollen: Server und Domain, Realm `gymprint` im zentralen Keycloak, Secrets und Variablen der Umgebung `production` in GitHub, `PRODUCTION_DEPLOY`. Schritte und Abnahme (SSL Labs, Header-Prüfung, Ereignisstrom, Freigaben, Rücksprung, Standort) in `docs/betrieb/produktion.md`.
- Bestehende Testumgebungen ziehen um: Geheimnisse aus `.env`/`gymprint.env` nach `secrets/`, Caddy-Volumes nach `caddy/` (Runbook, Abschnitt „Umstellung“).
- Neue externe Ziele brauchen einen Eintrag in der Freigabeliste; feste Ziele im Repository (Test bricht sonst), umgebungsabhängige in `egress.local.txt`.
- Monitoring mit Dashboards und Alarmen (#124), Sicherung an einem zweiten Standort und Point-in-Time-Recovery (#125) bauen hierauf auf.

## Alternativen

- **Ausgehende Sperre nur mit Firewall-Regeln (iptables nach Domain):** Domains lösen sich in wechselnde Adressen auf (FCM, Apple); Regeln müssten ständig nachgezogen werden. Verworfen.
- **Geheimnisse weiter in `gymprint.env`:** einfach, aber in `docker inspect` und in Prozessumgebungen sichtbar. Verworfen.
- **Health-Port der App weiter veröffentlichen:** ginge nur mit einem Netz nach außen für Gymprint. Verworfen zugunsten des Wegs über Caddy.
