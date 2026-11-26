# ADR 0027: Datenauskunft (Export) und Kontolöschung

- Status: angenommen
- Datum: 26.11.2026
- Aufgabe: #52 (Schritt 29 von 115), Epic #5 Konto, Anmeldung und Einwilligung
- Anforderungen: FA-AUTH-08 · FA-SET-06 · FA-SET-12 · FA-PWA-04 · NFA-05 · Abnahmekriterium 7
- Bezug: docs/02 §3.2, §3.5, §3.9 · docs/03 B8 · ADR 0018 (Datenvertrag) · ADR 0021 (Keycloak-Admin-API) · ADR 0024/0025 (Offline)

## Kontext

Jede Person soll alle eigenen Daten als Datei bekommen und ihr Konto samt allen Daten selbst löschen können, auch das Konto in Keycloak. Beides soll mit jedem neuen Modul mitwachsen, ohne die Module einzeln zu kennen: Grundlage ist der Datenvertrag `UserDataContributor` aus #43. Der Export muss auch ohne Verbindung gehen (offline zuerst), das Löschen nur online (FA-PWA-04).

## Entscheidung

### Dateiformat `gymprint-export`

- Aufbau `{ format, schemaVersion, exportedAt, sections: { <abschnitt>: { <typ>: [ … ] } } }`, Abschnitte und Typen aus den Contributors, Abschnitte ohne Datensätze fehlen. Schemaversion 1, als JSON-Schema in `docs/formate/gymprint-export.schema.json`; zugleich Importformat für #94. Ein Test prüft, dass das Schema Format, Version und jeden Abschnitt des Servers beschreibt.
- `GET /api/account/export` streamt die Datei mit dem `JsonGenerator` direkt in die Antwort (`UserDataRegistry.exportTo`), eine Lesetransaktion, ohne alle Daten vorher zu sammeln. Dafür kommen die Datensätze eines Typs zusammenhängend (Vertrag in `UserDataWriter`). Download über `Content-Disposition: attachment; filename="gymprint-export-<Datum>.json"`, Begrenzung `account-export` (30 je Stunde).
- `exclude=<abschnitt>` lässt Abschnitte weg. Der Client spiegelt damit, was er nicht selbst führt.
- Neuer Contributor `invitations`: verschickte Einladungen im Export. Die Einladung, mit der die Person selbst gekommen ist, enthält ihre E-Mail und wird mit dem Konto gelöscht; verschickte Einladungen bleiben für die Administration, der Fremdschlüssel leert `invited_by`.

### Export ohne Verbindung

- Synchronisierte Abschnitte baut der Client aus IndexedDB (`LOCAL_EXPORT_SECTIONS`, zuerst `settings` mit denselben Feldern wie `UserSettingsDataContributor`, leere Felder als `null`).
- Abschnitte, die es lokal nicht gibt (Profil, Einwilligungen, Einladungen), spiegelt der Client in `meta.exportMirror`: bei jedem Export mit Verbindung und beim Öffnen der Einstellungen, wenn der Spiegel älter als eine Stunde ist (`GET /api/account/export?exclude=settings`). Diese Daten lassen sich offline ohnehin nicht ändern.
- Mit Verbindung gleicht der Client vorher die Warteschlange ab und lädt dann die Datei des Servers; antwortet der Server nicht oder mit 5xx (z. B. 502 vom Proxy beim Neustart), entsteht die Datei wie ohne Verbindung. Ohne Verbindung enthält die Datei auch Änderungen, die noch nicht übertragen sind. Ein Unit-Test und ein E2E-Test prüfen, dass beide Wege bis auf `exportedAt` dieselbe Datei ergeben. Fehlt der Spiegel (Gerät war nie online in den Einstellungen), sagt ein Hinweis, dass Profil und Einwilligungen fehlen.
- Neue Module mit lokaler Tabelle ergänzen ihren Abschnitt in `LOCAL_EXPORT_SECTIONS`; alle anderen sind über den Spiegel automatisch dabei.

### Kontolöschung

- `DELETE /api/account` (CSRF, ohne Einwilligung erlaubt wie alles unter `/api/account/**`). `AccountDeletionService`:
  1. In einer Transaktion `UserDataRegistry.deleteAll` (absteigende Reihenfolge, Profil zuletzt; Contributors löschen oder anonymisieren) und ein Eintrag in der Outbox-Tabelle `account_deletion` mit der Keycloak-ID.
  2. Alle Sitzungen der Person in Spring Session löschen (Index des Principal-Namens = `sub`), die eigene Sitzung beenden.
  3. Keycloak-Benutzer über `gymprint-admin-client` löschen (Recht `manage-users` war seit #41 da); bei Erfolg verschwindet der Outbox-Eintrag.
- Ist Keycloak nicht erreichbar, bleibt der Eintrag. `AccountDeletionRetryJob` (jede Minute, ShedLock, `GYMPRINT_ACCOUNT_DELETION_RETRY_CRON`) versucht fällige Einträge mit verdoppeltem Abstand (1 Minute bis 6 Stunden). Der Bereich „Benutzer“ der Administration zählt Einträge mit gescheitertem Versuch als offene Punkte und erklärt sie; das Log meldet jeden Fehlschlag als Warnung, nur mit der ID des Eintrags.
- Solange der Eintrag besteht, lehnt Gymprint die Person ab: Anmeldung mit `account_deleted`, laufende Anfragen mit 401. Eine noch gültige SSO-Sitzung kann so kein neues Profil anlegen.
- Der Eintrag enthält nur die Keycloak-ID, Zähler und Fehlerart; er ist für die Löschung selbst nötig und verschwindet mit ihr.
- Client: Gefahrenbereich am Ende der Einstellungen, Schaltfläche mit `gpOnlineOnly`. Erste Rückfrage nennt die Folgen und nicht übertragene Änderungen, die zweite verlangt das Wort „LÖSCHEN“ bzw. „DELETE“ (`ConfirmService.requireText`). Danach: lokale Datenbank samt Warteschlange löschen (`LocalStore.discardLocalData`), Datenbank `gymprint-session` des Service Workers löschen, alle Caches außer den App-Dateien leeren, neu laden auf `/welcome`.
- `BackStackService.push` legt den Historieneintrag eines Sheets erst an, wenn ein eigenes `history.back()` angekommen ist. Zwei Rückfragen direkt nacheinander gingen sonst beim Schließen eine Seite zu weit zurück (beim E2E-Test bemerkt).

### Prüfung von Abnahmekriterium 7

`AccountDeletionIT` meldet eine echte Keycloak-Person an, legt Daten in jeder Tabelle mit `owner_id` an, löscht das Konto über die App und prüft über `information_schema`, dass keine Tabelle mit `owner_id` noch Zeilen der Person hat, Profil, Sitzungen, eigene Einladung und Outbox-Eintrag weg sind und Keycloak den Benutzer nicht mehr kennt. Kommt eine Tabelle mit `owner_id` dazu, schlägt der Test an, bis er für sie Daten anlegt. `AccountDeletionRetryIT` prüft den Ausfall von Keycloak.

## Folgen

- Kontrahenten-Verbindungen (#122) und Gym-Beiträge (#80 ff.) kommen über ihre Contributors dazu; der Hinweistext nennt die Anonymisierung von Gym-Daten schon.
- Der Import (#94) liest dasselbe Format; `schemaVersion` steigt, wenn ein Abschnitt sich inkompatibel ändert.
- Ein Export durch die Administration im Namen der Person (docs/03 B8) gibt es noch nicht; bis dahin nur über die Person selbst.
