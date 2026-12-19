# ADR 0120: Anmelden mit Passkey (Fingerabdruck, Face ID)

- Status: angenommen
- Datum: 19.12.2026
- Anforderungen: FA-AUTH-12, FA-AUTH-01, FA-AUTH-11
- Bezug: ADR 0015 (Realm als Code, Passkeys bewusst offen), ADR 0017 (Anmeldung und Sitzung), ADR 0022 (Anmelde-Theme)

## Kontext

Maurer hat am 19.12.2026 die Anmeldung per Passkey mit Fingerabdruck und Face ID gewünscht. ADR 0015 hatte Passkeys zurückgestellt, weil nicht belegt war, dass Keycloak bei zwei alternativen Faktoren die Einrichtung von TOTP für Administratoren ebenso zuverlässig erzwingt. Seit Keycloak 26.4 sind Passkeys fester Teil der Standardformulare: Das Formular „Benutzername und Passwort“ bietet gespeicherte Passkeys im Feld für den Benutzernamen an (Conditional UI, `autocomplete="username webauthn"`) und hat eine Schaltfläche „Mit Passkey anmelden“ (Modal UI). Ein Passkey mit Prüfung der Person am Gerät (Biometrie oder PIN) ist selbst zweifaktorig: Besitz des Geräts und Fingerabdruck, Gesicht oder PIN. Gymprint nutzt Keycloak 26.8; die Sitzung bleibt im Backend-for-Frontend (ADR 0017), der Browser spricht WebAuthn nur mit Keycloak.

## Entscheidung

- **Realm (`keycloak/realm/gymprint.yaml`):** WebAuthn-Passwordless-Richtlinie mit `webAuthnPolicyPasswordlessPasskeysEnabled: true`, Anzeigename „Gymprint“, Prüfung der Person `required`, auffindbarer Schlüssel `Yes`, Algorithmen ES256 und RS256 (Windows Hello), dasselbe Gerät nicht doppelt. Keine RP-ID: Sie ist der Hostname des Keycloak, je Umgebung gelten eigene Passkeys. Anhänge (`platform` oder `cross-platform`) sind offen, damit auch Passwortmanager, ein Smartphone neben dem Rechner (Hybrid) oder ein Sicherheitsschlüssel gehen.
- **Anmeldeablauf:** `gymprint-browser` bleibt; das Formular „Benutzername und Passwort“ bietet Passkeys von selbst an. Im Teilablauf `gymprint-admin-second-factor` steht zwischen „Rolle `ROLE_ADMIN`“ und TOTP die Bedingung `conditional-credential` (Konfiguration `gymprint-admin-not-passkey`: `credentials = webauthn-passwordless`, `included = false`). TOTP verlangt Keycloak damit nur nach einer Anmeldung mit Passwort. Wer als Administrator noch keinen zweiten Faktor hat und sich mit Passwort anmeldet, muss TOTP wie bisher einrichten (`CONFIGURE_TOTP`); einen Passkey kann man erst nach einer Anmeldung anlegen. Damit ist die Sorge aus ADR 0015 ausgeräumt.
- **Einrichten aus der App:** Einstellungen → Konto → Karte „Mit Fingerabdruck oder Face ID anmelden“ (`gp-passkey-settings`) mit „Passkey einrichten“ (nur online, `gpOnlineOnly`; ohne WebAuthn im Browser ein Hinweis statt der Schaltfläche). Die Schaltfläche führt über `AccountService.setUpPasskey` zu `/oauth2/authorization/keycloak?kc_action=webauthn-register-passwordless` (Application Initiated Action). `KeycloakActions.requestResolver` reicht `kc_action` nur aus der Freigabeliste `ALLOWED` an Keycloak weiter; alles andere ist eine gewöhnliche Anmeldung. Keycloak fragt nach einem Namen für den Passkey, das Betriebssystem nach Fingerabdruck, Face ID oder Displaysperre und kehrt mit `kc_action_status` zurück. `KeycloakActions.successHandler` leitet dann auf `/settings?passkey=success|cancelled|error`, die Karte zeigt das Ergebnis. Liegt die letzte Anmeldung länger als fünf Minuten zurück, fragt Keycloak vorher erneut nach Passwort oder Passkey.
- **Verwalten:** Umbenennen und Entfernen auf der Kontoseite von Keycloak („Konto bei der Anmeldung verwalten“). Gymprint liest und speichert keine Passkeys.
- **Texte:** Das Theme `gymprint` setzt die Passkey-Texte von Keycloak in Du-Form (de) bzw. in der Sprache der App (en), z. B. „Mit Passkey anmelden“ und „Passkey einrichten“.

## Folgen

- Mitglieder können sich ohne Passwort anmelden; das Passwort bleibt als Rückfall (Einladung und „Passwort vergessen“ unverändert).
- Administratoren mit Passkey brauchen kein TOTP mehr bei jeder Anmeldung. Soll TOTP immer gelten, wird die Bedingung im Realm auf `DISABLED` gestellt.
- Ein Passkey gilt nur für den Keycloak, bei dem er angelegt wurde. Zieht der zentrale Keycloak auf einen anderen Hostnamen um, müssen alle Passkeys neu eingerichtet werden.
- Tests: `KeycloakRealmIT` (Richtlinie, Anmeldeseite mit Conditional UI und Schaltfläche, Admin-Ablauf, Idempotenz), `KeycloakLoginIT` (Einrichtung startet in Keycloak, Abbrechen führt mit Ergebnis zu den Einstellungen, fremde Aktionen gehen nicht durch), `passkey.spec.ts` (Karte), `e2e/passkey.e2e.ts` (Einrichten und Anmelden mit virtuellem Authenticator in Chromium).
