# ADR 0120: Anmeldung mit Passkey

- Status: angenommen
- Datum: 19.12.2026
- Anforderungen: docs/02 §3.5 (Sicherheitsfunktionen)
- Bezug: ADR 0015 (Realm als Code), ADR 0022 (Anmelde-Theme), #1856

## Kontext

ADR 0015 hat Passkeys als Alternative zu TOTP offen gelassen: Mit zwei alternativen Faktoren war nicht belegt, dass Keycloak die Einrichtung des zweiten Faktors für Administratoren ebenso zuverlässig erzwingt. Seit Keycloak 26.4 sind Passkeys fester Teil der WebAuthn-Passwordless-Policy (`webAuthnPolicyPasswordlessPasskeysEnabled`): Die Anmeldeseite (`keycloak.v2`, von der das Theme `gymprint` erbt) bietet sie im Benutzernamenfeld an (Conditional UI) und zeigt „Anmelden mit Passkey“. Der Standardablauf von Keycloak überspringt nach einem Passkey den zweiten Faktor über die Bedingung „Condition - credential“. Maurer hat am 19.12.2026 Passkeys für Gymprint gewünscht.

## Entscheidung

- **Realm:** Passkeys an, Discoverable Credential (`ResidentKey`) und Benutzerprüfung (`UserVerificationRequirement`) Pflicht, Name im Passkey = Anzeigename des Realms.
- **Einrichtung:** in der Kontoverwaltung von Keycloak (Einstellungen → Konto verwalten, Anmeldung → Passwortlos → Passkey einrichten). Kein eigener Bildschirm in Gymprint, keine Pflicht.
- **Administratoren:** Der Teilablauf `gymprint-admin-second-factor` bekommt die Bedingung `conditional-credential` mit `credentials: webauthn-passwordless`, `included: false`. Nach Anmeldung mit Passkey entfällt TOTP, nach Anmeldung mit Passwort bleibt es Pflicht; ohne eingerichtetes TOTP erzwingt Keycloak weiter `CONFIGURE_TOTP`. Ein Passkey mit Benutzerprüfung ist selbst schon zwei Faktoren (Gerät plus Fingerabdruck, Gesicht oder PIN) und nicht phishbar.
- **Passwort bleibt:** als Rückweg, etwa ohne das eigene Gerät.

## Folgen

- Die Sorge aus ADR 0015 entfällt: TOTP bleibt der einzige zweite Faktor nach einem Passwort und wird wie bisher erzwungen. Ein Passkey ersetzt nicht den zweiten Faktor, sondern die ganze Anmeldung mit Passwort.
- Ein Passkey gehört zur Adresse von Keycloak (RP-ID = Host). Zieht Keycloak auf eine andere Domain, müssen alle ihn neu einrichten.
- Auf dem zentralen Keycloak legt LinuxServerSetup die Realms `gymprint` und `gymprint-qs` aus einer Übertragung dieser Datei an und stellt Passkeys und die Bedingung auch in bestehenden Realms ein.
