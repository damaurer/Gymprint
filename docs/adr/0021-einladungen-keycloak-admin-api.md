# ADR 0021: Einladungen über die Keycloak-Admin-API

- Status: angenommen
- Datum: 25.11.2026
- Aufgabe: #46 (Schritt 23 von 115), Epic #5 Konto, Anmeldung und Einwilligung
- Anforderungen: FA-AUTH-02 · FA-AUTH-09 · FA-AUTH-10 · E-05 · E-42 · Abnahmekriterium 1 (Teil)
- Bezug: docs/02 §3.4, §3.5 · docs/03 B4 · ADR 0015 (Realm als Code) · ADR 0019 (Administration)

## Kontext

Registrierung gibt es nur auf Einladung. Administratoren laden per E-Mail ein; Keycloak verschickt einen Link zum Passwort setzen, der 7 Tage gilt und nur einmal funktioniert. Der Status jeder Einladung ist sichtbar (offen, angenommen, abgelaufen, widerrufen), und abgelaufene Einladungen hinterlassen kein Konto. Optional laden auch Mitglieder ein, im Rahmen eines Kontingents (Standard 0).

docs/02 §3.5 sah bisher einen **deaktivierten** Benutzer vor, der mit der ersten Anmeldung aktiv wird. Das wurde gegen Keycloak 26.7 geprüft.

## Entscheidung

### Aktiver Benutzer ohne Zugangsdaten statt deaktiviertem Benutzer

- Geprüft: `PUT /admin/realms/gymprint/users/{id}/execute-actions-email` antwortet bei einem deaktivierten Benutzer mit 400 „User is disabled“. Ein deaktivierter Benutzer bekommt also keinen Link.
- Gymprint legt deshalb einen **aktiven** Benutzer an: Benutzername und E-Mail gleich der Adresse, `emailVerified: false`, keine Zugangsdaten, erforderliche Aktionen `UPDATE_PASSWORD` und `VERIFY_EMAIL`.
- Ohne Passwort ist keine Anmeldung möglich; der Test prüft das. Der einzige Weg ins Konto ist der Link aus der E-Mail.
- Der Link führt über eine Hinweisseite zu „Passwort setzen“, danach fragt Keycloak Vor- und Nachname ab (Benutzerprofil des Realms). Am Ende verweist Keycloak auf `<GYMPRINT_BASE_URL>/welcome`; diese Adresse steht deshalb als Redirect-URI im Client `gymprint-web`.
- Ein zweiter Aufruf desselben Links zeigt „Die Aktion ist nicht mehr gültig“: Der Link ist einmal verwendbar. Die Gültigkeit setzt Gymprint mit `lifespan` je Aufruf (Vorgabe 7 Tage, wie `actionTokenGeneratedByAdminLifespan` im Realm).

### Ablauf und Status

| Ereignis | Wirkung |
|---|---|
| Einladen | Prüft offene Einladung (409 `error.invitation.pending`) und bestehendes Konto (409 `error.invitation.accountExists`), legt den Benutzer an, löst die E-Mail aus, speichert die Einladung als „offen“. Scheitert ein Schritt, wird der Benutzer wieder gelöscht. |
| Erste Anmeldung | `UserProfileService` veröffentlicht `ProfileSignedInEvent`; offene Einladungen mit dieser Keycloak-ID werden „angenommen“. |
| Frist verstrichen | Die Liste zeigt sofort „abgelaufen“. Der tägliche Lauf löscht den Benutzer und speichert „abgelaufen“. Wer den Link eingelöst, sich aber noch nicht in Gymprint angemeldet hat, behält sein Konto; die Einladung gilt dann als angenommen. Dieselbe Prüfung läuft, wenn vor dem täglichen Lauf erneut eingeladen (409 `error.invitation.accountExists`) oder erneut gesendet wird (409 `error.invitation.closed`): Ein eingerichtetes Konto wird nie gelöscht oder erneut angeschrieben. |
| Widerrufen | Löscht den Benutzer sofort; der Link führt danach ins Leere. |
| Erneut senden | Neuer Link, neue Frist ab jetzt; nach Ablauf wird der Benutzer neu angelegt. Angenommene und widerrufene Einladungen sind abgeschlossen (409 `error.invitation.closed`). Gibt es zur Adresse inzwischen eine neuere offene Einladung, meldet erneut Senden der alten 409 `error.invitation.pending`. |

- E-Mail-Adressen werden kleingeschrieben gespeichert. Höchstens eine offene Einladung je Adresse sichert zusätzlich der Teilindex `ux_invitation_email_open`.
- In Logs stehen nur IDs, nie Adressen (TNFA-05).

### Anbindung an Keycloak ohne `keycloak-admin-client`

- Gymprint spricht die Admin-REST-API mit dem `RestClient` von Spring an (`KeycloakAdminClient`): Benutzer suchen, anlegen, Aktions-E-Mail auslösen, lesen, löschen. Den Token holt es per Client Credentials und verwendet ihn bis kurz vor Ablauf weiter.
- Der Java-Client `keycloak-admin-client` bringt RESTEasy und Jackson 2 mit, neben Jackson 3 aus Spring Boot 4. Für fünf Aufrufe lohnt die zusätzliche Abhängigkeit nicht. Im Test bleibt er über Testcontainers verfügbar.
- Die Adresse der Admin-API ergibt sich aus `gymprint.oidc.issuer-uri` (`…/realms/gymprint` → `…/admin/realms/gymprint`). Das Geheimnis kommt aus `GYMPRINT_KC_ADMIN_CLIENT_SECRET`.
- Ist Keycloak nicht erreichbar oder lehnt den Service-Account ab, antwortet Gymprint mit 503 `error.invitation.keycloakUnavailable`.

### Geplante Aufgaben mit ShedLock

- Der Aufräumlauf ist die erste geplante Aufgabe. Damit er bei mehreren Instanzen nur einmal läuft, sperrt ShedLock über die Tabelle `shedlock` mit der Uhr der Datenbank (`SchedulingConfiguration`). Spätere Läufe (Erinnerungen, Programme, Aufbewahrung) nutzen dieselbe Sperre.
- Neue Abhängigkeit `net.javacrumbs.shedlock:shedlock-spring` und `shedlock-provider-jdbc-template` 7.11.0:
  - Lizenz Apache 2.0;
  - aktiv gepflegt, regelmäßige Releases, unterstützt Spring Framework 7;
  - klein (drei JARs, keine weiteren Abhängigkeiten außer Spring).
- Zeitplan über `gymprint.invitations.cleanup-cron` (Vorgabe täglich 03:15 UTC); `-` schaltet ihn ab, z. B. in Tests, die den Lauf mit verstellter Uhr selbst aufrufen.

### Kontingent für Mitglieder

- Der Standard kommt aus `gymprint.invitations.member-quota` (docs/03 B4, Vorgabe 0). Die Administration ändert ihn auf der Seite „Einladungen“; der Wert liegt dann in `invitation_policy` (eine Zeile).
- Auf das Kontingent zählen offene und angenommene Einladungen eines Mitglieds. Widerrufene und abgelaufene geben es frei.
- Mitglieder sehen und ändern nur ihre eigenen Einladungen (`/api/invitations`, fremde IDs 404). Die Karte in den Einstellungen erscheint nur bei einem Kontingent größer 0.

### Endpunkte und Oberfläche

- Administration unter `/api/admin/invitations`, nur ROLE_ADMIN: Liste, einladen, `…/{id}/resend`, `…/{id}/revoke`, `…/policy` (lesen, ändern).
- Mitglieder unter `/api/invitations`: Liste mit Kontingent, einladen, erneut senden, widerrufen. Verlangt die Einwilligung (ADR 0020).
- Einladen und erneut senden sind begrenzt (`gymprint.rate-limits.invitations` 30 je Stunde, `member-invitations` 5 je Tag), weil jede E-Mail über den zentralen Keycloak geht.
- Admin-Seite „Einladungen“ (`AdminArea` `invitations`): Liste mit Statusfilter, Erfassungsmaske als Sheet, Widerrufen mit Rückfrage, Kontingent. Einladen geht nur online.

## Konsequenzen

- docs/02 §3.5 beschreibt jetzt den aktiven Benutzer ohne Zugangsdaten.
- Einladungen gehören keiner Person im Sinne von ADR 0018: Die Tabelle hat keine `owner_id`, `invited_by` wird beim Löschen des Profils leer (`ON DELETE SET NULL`). Die eingeladene Adresse bleibt als Nachweis der Einladung stehen. Ob sie bei der Kontolöschung der eingeladenen Person entfernt wird, entscheidet #52.
- Keycloak muss E-Mails versenden können (SMTP des Realms, docs/betrieb/keycloak.md). Ohne funktionierenden Versand scheitert das Einladen mit 503, und es bleibt kein Benutzer zurück.
- Der Realm braucht die Redirect-URI `/welcome` für `gymprint-web`; keycloak-config-cli trägt sie ein.
