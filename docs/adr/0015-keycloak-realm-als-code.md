# ADR 0015: Keycloak-Realm als Code mit keycloak-config-cli

- Status: angenommen
- Datum: 24.11.2026
- Aufgabe: #41 (Schritt 18 von 115), Epic #5 Konto und Anmeldung
- Anforderungen: FA-AUTH-01, FA-AUTH-02, FA-AUTH-05, FA-AUTH-09, FA-AUTH-11 · E-05, E-42
- Bezug: ADR 0001 (lokaler Realm-Import, jetzt abgelöst), docs/02 §3.5, docs/03 B3, B4, B9, Betriebsanleitung `docs/betrieb/keycloak.md`

## Entscheidung

### Ein Realm für alle Umgebungen

- `keycloak/realm/gymprint.yaml` beschreibt den Realm vollständig. Er gilt lokal, in Tests und auf dem zentralen Keycloak.
- `keycloak/local/testkonten.yaml` ergänzt nur lokal und in Tests die Konten `sportler1`, `sportler2` und `admin`. Lokal gilt keine Passwortrichtlinie, weil die Testpasswörter den Benutzernamen entsprechen.
- Der bisherige Import `src/main/docker/keycloak/gymprint-realm.json` (ADR 0001, #28) entfällt.
- Angewendet wird mit `adorsys/keycloak-config-cli` 6.5.1 (Apache 2.0) als Container, gepinnt per Digest. Das Werkzeug ist idempotent: Ein zweiter Lauf ändert nichts. Es löscht nie den Realm, sondern nur Objekte, die es selbst angelegt hat (Remote State).
- Angewendet wird immer vollständig (`IMPORT_CACHE_ENABLED=false`). Mit dem Cache des Werkzeugs würde eine unveränderte Datei übersprungen, und eine Änderung in der Konsole bliebe nach einem erneuten Lauf bestehen.
- Geheimnisse und Adressen kommen als Umgebungsvariablen in die Datei. Fehlt eine Pflichtvariable, bricht der Lauf ab. So kann kein Client versehentlich ohne Secret oder mit fremder Redirect-Adresse entstehen.
- Die Version des Images richtet sich nach Keycloak. Für 26.7 gab es kein eigenes Build. 6.5.1 für 26.5 nutzt nur die Admin-API und lief im Test gegen 26.7.4 fehlerfrei. Seit Dezember 2026: 6.6.0-26.8.1 gegen Keycloak 26.8.2; der Service-Account braucht dort den Scope `kc-admin-api` (siehe `docs/betrieb/keycloak.md`).

### Inhalt

| Bereich | Festlegung |
|---|---|
| Realm | Selbstregistrierung aus, E-Mail-Verifizierung an, Anmeldung per E-Mail, Brute-Force-Schutz, Passwortrichtlinie `length(12)`, `notUsername`, `notEmail`, „Angemeldet bleiben“ 30 Tage, Admin-Aktionslinks 7 Tage, Deutsch (Standard) und Englisch, Themes als Variable (Platzhalter für #47) |
| Rollen | `ROLE_USER` über die Standardrolle `default-roles-gymprint` für jedes neue Konto, `ROLE_ADMIN` |
| `gymprint-web` | Vertraulich, PKCE S256, nur Standard Flow, Redirect genau `/login/oauth2/code/keycloak` der eigenen Adresse (vorher `/*`), Back-Channel-Logout auf `/logout/connect/back-channel/keycloak` (Gymprint verarbeitet ihn ab #42), Front-Channel aus, Mapper `roles` in ID- und Access-Token |
| `gymprint-admin-client` | Nur Service-Account mit `manage-users`, `view-users`, `query-users` |
| Zweiter Faktor | Eigener Browser-Ablauf `gymprint-browser`. Ein bedingter Teilablauf verlangt für `ROLE_ADMIN` TOTP. Ohne eingerichteten Faktor erzwingt Keycloak die Einrichtung (`CONFIGURE_TOTP`). Das gilt auch für jeden später ernannten Administrator, ohne Zutun. |
| Externe Anbieter | Google vorbereitet, abgeschaltet |

Passkeys als Alternative zu TOTP sind bewusst noch nicht drin. Mit zwei alternativen Faktoren ist nicht belegt, dass Keycloak die Einrichtung ebenso zuverlässig erzwingt; das prüfen wir mit dem Anmelde-Theme (#47), wenn die Einrichtung dort geführt werden kann. Bis dahin ist TOTP Pflicht. Nachtrag 19.12.2026: Passkeys sind mit ADR 0120 drin, als Anmeldung statt Passwort; nach einem Passwort bleibt TOTP für Administratoren Pflicht.

### Lokal und Tests

- In `compose.yaml` wendet der einmalige Dienst `keycloak-config` den Realm an, sobald Keycloak bereit ist. Gymprint fragt Keycloak erst bei der ersten Anmeldung, deshalb ist der Abstand von wenigen Sekunden unkritisch.
- `KeycloakTestcontainer` startet Keycloak ohne Import und wendet den Realm über `KeycloakRealmConfig` an, genau wie lokal und im Betrieb.
- `KeycloakRealmIT` prüft gegen einen leeren Keycloak:
  - Realm-Einstellungen ohne Testkonten
  - Idempotenz: Ein zweiter Lauf ergibt einen identischen Export
  - Eine Änderung in der Konsole (Registrierung eingeschaltet) setzt ein erneuter Lauf zurück
  - Neue Konten erhalten `ROLE_USER` über die Standardrolle, Token von `admin` enthalten `ROLE_ADMIN`
  - Registrierung nicht erreichbar (400), kein Link auf der Anmeldeseite
  - `ROLE_USER` im Claim `roles` von ID- und Access-Token für `sportler1`, über einen echten Code-Flow mit PKCE
  - TOTP-Pflicht für `admin`
  - kein Password-Grant und kein Implicit Flow
  - Rechte des Admin-Clients: Anlegen, Lesen, Suchen, Aktions-E-Mail (über Mailpit) und Löschen gehen; Realm ändern und Clients lesen ergeben 403

## Folgen

- Änderungen am Realm gehen nur über Pull Requests an `keycloak/realm/`. Der Betrieb wendet sie mit derselben Datei an (`docs/betrieb/keycloak.md`).
- Lokal muss `admin` bei der ersten Anmeldung TOTP einrichten. Die E2E-Tests nutzen `sportler1`.
- Gymprint braucht ab #46 das Secret des Admin-Clients (`GYMPRINT_KC_ADMIN_CLIENT_SECRET`) und ab #42 die Verarbeitung des Back-Channel-Logouts.
