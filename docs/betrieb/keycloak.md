# Keycloak für Gymprint betreiben

Der Realm `gymprint` liegt als Code im Repository (`keycloak/realm/gymprint.yaml`, #41, ADR 0015). Er wird mit [keycloak-config-cli](https://github.com/adorsys/keycloak-config-cli) angewendet, lokal genauso wie auf dem zentralen Keycloak. Niemand klickt Einstellungen in der Konsole: Jede Änderung geht über einen Pull Request an dieser Datei.

## Was angelegt wird

| Bereich | Inhalt |
|---|---|
| Realm | Selbstregistrierung aus, E-Mail-Verifizierung an, Anmeldung auch per E-Mail, Brute-Force-Schutz (5 Fehlversuche, Wartezeit wachsend bis 15 Minuten), Passwortrichtlinie (mindestens 12 Zeichen, nicht gleich Benutzername oder E-Mail), „Angemeldet bleiben“ mit 30 Tagen, Admin-Aktionslinks 7 Tage gültig, Deutsch (Standard) und Englisch, SMTP aus Variablen |
| Rollen | `ROLE_USER` (Standardrolle neuer Konten), `ROLE_ADMIN` |
| Client `gymprint-web` | Vertraulich, Authorization Code mit PKCE S256, kein Direct Access Grant, kein Implicit Flow, Redirect nur auf `<Adresse>/login/oauth2/code/keycloak`, Back-Channel-Logout auf Gymprint, Front-Channel-Logout aus, Mapper `roles` (Realm-Rollen) in ID- und Access-Token |
| Client `gymprint-mobile` | Native Apps (ADR 0127): öffentlich, nur Authorization Code mit PKCE S256, Rückkehr nur auf `<Schema>:/oauth2/callback`, Zugriffstoken 5 Minuten mit Zielgruppe `gymprint-api`, angemeldet bleiben über `offline_access` (30 Tage ohne Nutzung) |
| Refresh-Tokens | Gelten im ganzen Realm nur einmal, eine Wiederholung ist erlaubt, solange das neue Token noch nicht benutzt wurde. Ein überholtes Token beendet die Anmeldung dieses Clients |
| Client `gymprint-admin-client` | Nur Service-Account, keine Anmeldung; Rollen `manage-users`, `view-users`, `query-users` aus `realm-management`, Scope `kc-admin-api` (Keycloak ab 26.8). Damit kann Gymprint Benutzer anlegen, lesen, suchen, Aktions-E-Mails (Einladung) auslösen und löschen, aber keine Realm-Einstellungen oder Clients lesen oder ändern |
| Anmeldeablauf | `gymprint-browser`: Benutzername oder E-Mail und Passwort oder Passkey; für `ROLE_ADMIN` nach einer Anmeldung mit Passwort zusätzlich TOTP. Wer noch keinen zweiten Faktor hat, muss ihn bei der nächsten Anmeldung mit Passwort einrichten |
| Passkeys | WebAuthn ohne Passwort (ADR 0120): Passkeys an, Prüfung der Person am Gerät Pflicht, auffindbarer Schlüssel, ES256 und RS256. RP-ID ist der Hostname des Keycloak: Ein Umzug auf einen anderen Hostnamen macht alle Passkeys ungültig. Einrichten aus der App (Aktion `webauthn-register-passwordless`), Entfernen auf der Kontoseite oder in der Konsole unter Benutzer → Anmeldedaten |
| Externe Anbieter | Google vorbereitet, aber abgeschaltet (FA-AUTH-05) |

Nicht im Realm-Code: Benutzer (sie entstehen über Einladungen, #46) und der erste Administrator (B3 Schritt 9 im Betriebshandbuch).

## Anwenden

keycloak-config-cli läuft als einmaliger Container. Es braucht einen Administrator des Master-Realms oder einen Client mit Rechten zum Anlegen und Ändern von Realms.

```bash
docker run --rm \
  -e KEYCLOAK_URL=https://login.example.org \
  -e KEYCLOAK_USER=… -e KEYCLOAK_PASSWORD=… \
  -e IMPORT_VARSUBSTITUTION_ENABLED=true \
  -e IMPORT_CACHE_ENABLED=false \
  -e IMPORT_FILES_LOCATIONS='file:/config/realm/*.yaml' \
  --env-file gymprint-keycloak.env \
  -v "$PWD/keycloak/realm:/config/realm:ro" \
  adorsys/keycloak-config-cli:6.6.0-26.8.1@sha256:1fafe0823820981c5d33d0e7682a27a817f4a178ab6933387a5c2fca366f92f2
```

- **Ziel:** Nur `keycloak/realm/`, nie `keycloak/local/`, denn dort liegen die Testkonten.
- **Wirkung:** Der Lauf legt den Realm an oder gleicht ihn an. Er löscht den Realm nie. Er entfernt nur Clients, Rollen und Abläufe, die er selbst angelegt hat und die aus der Datei verschwunden sind.
- **Zweiter Lauf:** Ohne Änderung an der Datei bleibt alles unverändert. Das prüft der Test `KeycloakRealmIT`.
- **Abweichungen zurücksetzen:** Wurde in der Konsole etwas verstellt, stellt ein erneuter Lauf den Stand der Datei wieder her. Dafür muss `IMPORT_CACHE_ENABLED=false` gesetzt sein: Sonst merkt sich das Werkzeug eine Prüfsumme der Datei und überspringt sie, solange sie sich nicht geändert hat, auch wenn der Realm inzwischen abweicht.
- **Version:** Das Image gehört zur Keycloak-Version (Kennung nach dem Bindestrich). Beim Update von Keycloak passende Version wählen und per Digest festhalten.
- **Keycloak ab 26.8:** Die Realm-Datei verlangt mindestens Keycloak 26.8. Seit dieser Version nimmt die Admin-API nur Tokens mit dem eingebauten Scope `kc-admin-api` an (sonst 401 bei Einladungen und Kontolöschung); `gymprint-admin-client` hat ihn deshalb als Standard-Scope. Auf einem älteren Keycloak bricht der Lauf ab, weil es den Scope dort nicht gibt: erst Keycloak aktualisieren, dann den Realm anwenden.

## Variablen

Werte stehen in der Datei als `$(env:NAME)` oder mit Vorgabe als `$(env:NAME:-Wert)`. Fehlt eine Variable ohne Vorgabe, bricht der Lauf ab.

| Variable | Pflicht | Bedeutung |
|---|---|---|
| `GYMPRINT_KC_REALM` | nein | Name des Realms; Vorgabe `gymprint`, Testumgebung `gymprint-staging` (#53, [testumgebung.md](testumgebung.md)). Jeder Realm hat eigene Konten, Geheimnisse und Adressen |
| `GYMPRINT_KC_DISPLAY_NAME` | nein | Anzeigename; Vorgabe `Gymprint`, Testumgebung `Gymprint Test` |
| `GYMPRINT_BASE_URL` | ja | Adresse von Gymprint, z. B. `https://gymprint.example.org` |
| `GYMPRINT_DEV_URL` | ja | Zweite erlaubte Adresse; im Betrieb gleich `GYMPRINT_BASE_URL`, lokal `http://localhost:4200` |
| `GYMPRINT_BACKCHANNEL_URL` | nein | Adresse, unter der Keycloak Gymprint intern erreicht; Vorgabe `GYMPRINT_BASE_URL`. Keycloak meldet dort beendete Sitzungen (Back-Channel-Logout, #42, ADR 0017); lokal `http://host.docker.internal:8080` |
| `GYMPRINT_OIDC_CLIENT_SECRET` | ja | Secret von `gymprint-web`; derselbe Wert geht an Gymprint |
| `GYMPRINT_KC_ADMIN_CLIENT_SECRET` | ja | Secret von `gymprint-admin-client`; derselbe Wert geht an Gymprint für Einladungen (#46, ADR 0021) |
| `GYMPRINT_KC_MOBILE_SCHEME` | nein | Schema der Rückkehradresse der Apps, gleich der Kennung der App; Vorgabe `app.gymprint`. Eine eigene App für die Testumgebung braucht ein eigenes Schema |
| `GYMPRINT_SMTP_HOST`, `GYMPRINT_SMTP_FROM` | ja | Mailserver und Absender |
| `GYMPRINT_SMTP_PORT`, `…_AUTH`, `…_USER`, `…_PASSWORD`, `…_SSL`, `…_STARTTLS` | nein | Vorgaben 587, Anmeldung an, STARTTLS an |
| `GYMPRINT_KC_SSL_REQUIRED` | nein | Vorgabe `external` |
| `GYMPRINT_KC_LOGIN_THEME`, `GYMPRINT_KC_EMAIL_THEME` | nein | Vorgabe `gymprint` (#47); `keycloak.v2` bzw. `keycloak` nur zur Fehlersuche |
| `GYMPRINT_IDP_GOOGLE_CLIENT_ID`, `…_SECRET` | nein | Nur, wenn der Anbieter eingeschaltet wird |

Geheimnisse kommen nur aus dem Geheimnisspeicher, z. B. als `--env-file` außerhalb des Repositories. Erzeugen etwa mit `openssl rand -base64 32`.

### Reihenfolge beim Ausrollen der App-Anmeldung

Erst Gymprint mit #3442 ausrollen, dann den Realm anwenden. Der Realm entwertet Refresh-Tokens nach Gebrauch; ein älteres Gymprint würde Personen in der PWA dann bei gleichzeitigen Anfragen abmelden. Beim Rücksprung auf eine ältere Version `revokeRefreshToken` im Realm wieder ausschalten.

### App einer Person abmelden

Ein verlorenes Telefon meldet die Person auf der Kontoseite unter „Anwendungen“ ab (Gymprint App, Zugriff entfernen), die Administration in der Konsole unter Benutzer → Zustimmungen bzw. Sitzungen. Das Zugriffstoken gilt danach noch höchstens 5 Minuten.

### Einladungen

Gymprint lädt über den Service-Account `gymprint-admin-client` ein (ADR 0021). Keycloak verschickt die E-Mail „Deine Einladung zu Gymprint“ mit dem Link zum Passwort setzen über den SMTP-Server des Realms; danach führt der Link auf `GYMPRINT_BASE_URL/welcome`, das deshalb als Redirect-URI von `gymprint-web` eingetragen ist. Kommt eine Einladung nicht an, zuerst den SMTP-Server des Realms prüfen (Realm-Einstellungen, E-Mail, Test senden).

Scheitert das Einladen in Gymprint, nennt die Meldung den Grund, und das Log von Gymprint hat eine Zeile `Keycloak-Admin-API <Schritt>: HTTP <Status> (<Grund>)` (ohne E-Mail-Adresse):

| Meldung (Grund) | Schritt, Status | Prüfen |
|---|---|---|
| „lehnt Gymprint ab“ (`CLIENT_REJECTED`) | `TOKEN`, 400 oder 401 | `secrets/GYMPRINT_KC_ADMIN_CLIENT_SECRET` gleich dem Secret von `gymprint-admin-client` im Realm (Konsole: Clients → gymprint-admin-client → Credentials); nach dem Setzen Gymprint neu starten |
| „lässt keine Konten verwalten“ (`ADMIN_API_DENIED`) | `SEARCH`/`CREATE`, 401, 403 oder 404 | Service-Account-Rollen `manage-users`, `view-users`, `query-users`; Standard-Scope `kc-admin-api` (Keycloak ab 26.8); ob ein Proxy vor dem Keycloak `/admin/` sperrt. Dann `GYMPRINT_KC_ADMIN_URL` auf die interne Adresse setzen (z. B. `https://sso.intern.example.org`, Host auch in `egress.local.txt`); der Token kommt weiter vom Issuer |
| „kennt die Rücksprungadresse nicht“ (`REDIRECT_REJECTED`) | `ACTIONS_EMAIL`, 400 | `GYMPRINT_BASE_URL` beim Anwenden des Realms gleich der Adresse der Umgebung, damit `…/welcome` als Redirect-URI von `gymprint-web` eingetragen ist |
| „konnte die E-Mail nicht senden“ (`EMAIL_FAILED`) | `ACTIONS_EMAIL`, 500 | SMTP des Realms (`GYMPRINT_SMTP_*` beim Anwenden; Konsole: Realm-Einstellungen → E-Mail → Test senden) |
| „gerade nicht erreichbar“ (`UNREACHABLE`) | beliebig, ohne Status oder 5xx | Host des Issuers in `egress.local.txt`, `bin/gymprint-egress-check`, Keycloak selbst |

### Theme „gymprint“

Anmeldeseiten und E-Mails kommen im Gymprint-Design (#47, ADR 0022). Das Theme muss im Keycloak installiert sein, bevor keycloak-config-cli es im Realm einträgt:

1. JAR aus dem Release nehmen (`gymprint-<version>-keycloak-theme.jar`) oder bauen: `./mvnw package -DskipTests -Dskip.frontend`, Ergebnis `target/gymprint-<version>-keycloak-theme.jar`.
2. Nach `/opt/keycloak/providers/` kopieren und Keycloak neu bauen und starten (`kc.sh build`, bei Images mit eigenem Dockerfile `COPY` in diesen Ordner).
3. Realm anwenden; `loginTheme` und `emailTheme` stehen auf `gymprint`.

Das Theme ändert nur Stil und Texte, alle Seiten kommen aus `keycloak.v2` bzw. `base`. Nach einem Keycloak-Update deshalb nur kurz Anmeldung, Passwort setzen, zweiten Faktor und Passkey einrichten ansehen; Seiten und ihre Logik muss niemand nachziehen. Schriften und Bilder liefert Keycloak selbst aus, das Theme lädt nichts von fremden Servern.

### Absprung aus der Administration

Gymprint verwaltet keine Benutzer selbst (FA-ADM-06). Die Seite „Benutzer“ unter `/admin/users` verlinkt die Keycloak-Konsole; die Adresse kommt aus `GYMPRINT_KEYCLOAK_CONSOLE_URL` (Gymprint, nicht keycloak-config-cli), z. B. `https://sso.intern.example.org/admin/gymprint/console/`. Lokal ist `http://localhost:9080/admin/gymprint/console/` vorgegeben. Die Konsole soll nur aus dem internen Netz oder über VPN erreichbar sein (docs/03 B9).

## Lokal

`docker compose up -d` startet Keycloak mit dem Theme aus `keycloak/theme/` (als Verzeichnis eingebunden; Änderungen an CSS und Texten zeigt Keycloak ohne Neustart) und danach den Dienst `keycloak-config`, der `keycloak/realm/` und `keycloak/local/` (Testkonten) anwendet. Lokal gilt keine Passwortrichtlinie, weil die Testpasswörter den Benutzernamen entsprechen. `admin` muss bei der ersten Anmeldung TOTP einrichten, z. B. mit einer Authenticator-App. Nach `docker compose down -v` beginnt das von vorn.
