# ADR 0018: Benutzerprofil, Eigentümerprinzip und Datenvertrag der Module

- Status: angenommen
- Datum: 25.11.2026
- Aufgabe: #43 (Schritt 20 von 115), Epic #5 Konto, Anmeldung und Einwilligung
- Anforderungen: FA-AUTH-04 · FR-09
- Bezug: docs/02 §3.1, §3.2, §3.3, §3.5 · ADR 0005 (Domänenbasis) · ADR 0017 (Sitzung)

## Kontext

Jede benutzerbezogene Ressource soll technisch erzwungen genau einer Person gehören. Bisher war das nur eine Regel im Review: Das Beispielmodul nahm das Keycloak-`sub` direkt als Eigentümer. Datenauskunft und Kontolöschung (#52), die Zählung in den Einstellungen (#51) und der Import (#94) sollen alle Module vollständig erfassen, ohne jedes einzeln zu kennen.

## Entscheidung

### Modul `account` und `UserProfile`

- Neues Fachmodul `app.gymprint.account` (in docs/02 §3.1 ergänzt). Alle Fachmodule dürfen davon abhängen, `account` hängt von keinem Fachmodul ab. `GET /api/account` liegt jetzt dort.
- `UserProfile` (Tabelle `user_profile`): eigene UUID als Profil-ID, `keycloak_subject` eindeutig (`ux_user_profile_keycloak_subject`), Anzeigename, E-Mail, Sprache, Zeitzone, `createdAt`.
  - Die Profil-ID ist der Eigentümer aller Fachdaten (`owner_id`).
  - Das Subject bleibt intern und erscheint weder in Antworten noch im Export. So bleibt ein späterer Umzug auf einen anderen Identitätsdienst eine Änderung an einer Spalte.
- **Abgleich bei jeder Anmeldung.** `ProfileSyncOidcUserService` umschließt den `OidcUserService` von Spring Security und ruft `UserProfileService.syncFromIdToken` auf.
  - Übernommen werden Name, E-Mail und Sprache (`locale`) aus dem ID-Token (FA-AUTH-04).
  - Ohne Änderung wird nichts geschrieben.
  - Ins Log kommt nur die Profil-ID.
  - Ein Name über 255 Zeichen (Keycloak erlaubt je 255 für Vor- und Nachname) wird gekürzt, eine unlesbare oder zu lange Sprache gilt als nicht gewählt, damit die Anmeldung nicht an der Spaltenlänge scheitert.
- **Anlegen ohne Wettlauf.** `insertIfAbsent` (`insert … on conflict (keycloak_subject) do nothing`) verhindert, dass gleichzeitige erste Anfragen am eindeutigen Index scheitern.
- **Sitzungen von vor dem Profil.** Für sie legt `CurrentUserService` das Profil beim ersten API-Aufruf an.
- **Zeitzone.** Sie kommt vom Gerät: Der Client setzt sie mit `PUT /api/account/time-zone`, solange das Profil keine hat. Später ist sie über denselben Endpunkt änderbar. Unbekannte Zonen ergeben 400 mit `error.account.invalidTimeZone`.

### Eigentümer aus dem Sicherheitskontext

- `CurrentUserService.ownerId()` ist der einzige Weg zur `ownerId`. Der Wert stammt aus dem `OidcUser` der Anmeldung und wird einmal je Anfrage nachgeschlagen (Request-Attribut). Pfad, Abfrageparameter und Inhalt spielen keine Rolle.
- `OwnedEntity` (`@MappedSuperclass`, erbt von `AbstractEntity`) trägt `ownerId`. Der Wert wird beim Anlegen gesetzt und ist danach unveränderlich.
  - In Liquibase bekommt die Tabelle `owner_id` mit `fk_<tabelle>_user_profile` (ohne `ON DELETE CASCADE`) und `ix_<tabelle>_owner_id`.
- `OwnedRepository<T>` (`@NoRepositoryBean`, auf `Repository<T, UUID>`) bietet nur `save`, `saveAndFlush`, `findByIdAndOwnerId`, `existsByIdAndOwnerId`, `findAllByOwnerId`, `countByOwnerId`, `deleteByIdAndOwnerId`, `deleteAllByOwnerId` und `requireOwned(id, ownerId)`. `requireOwned` wirft bei fremden oder unbekannten IDs `NotFoundException` (404).
- **Ausnahme `existsById`.** Der Import (#94) muss erkennen, dass eine UUID schon einer anderen Person gehört, und sie dann ersetzen. Die Methode liefert nur einen Wahrheitswert, und ihr Ergebnis darf nie nach außen dringen.

### ArchUnit-Regeln (`ArchitectureRules`)

- `OWNED_ENTITY_REPOSITORIES_EXTEND_OWNED_REPOSITORY`: Ein Repository, dessen Domänentyp eine `OwnedEntity` ist, erweitert `OwnedRepository`.
- `OWNED_REPOSITORY_METHODS_ARE_OWNER_BOUND`: Jede abstrakte Methode eines solchen Repositorys ist eigentümergebunden. Das heißt:
  - Abgeleitete Namen haben vor einem `OrderBy` eine mit `And` verknüpfte Bedingung, die genau Gleichheit auf `OwnerId` verlangt (`OwnerId`, `OwnerIdIs`, `OwnerIdEquals`), und kein `Or…`. `OwnerIdNot`, `OwnerIdIn`, `OwnerIdIsNotNull` oder `OwnerId` nur in der Sortierung gelten als ungebunden (Review 26.11.2026).
  - `@Query`-Methoden haben einen Parameter `@Param("ownerId")`.
  - Erlaubt sind außerdem nur die Speichermethoden und `existsById`.
  - `default`-Methoden rufen nur die übrigen, selbst geprüften Methoden auf.
- `OWNED_ENTITIES_EXTEND_OWNED_ENTITY`: Keine Entität deklariert `ownerId` selbst.
- Die Gegenprobe läuft über Fixtures in `archfixture` (`ArchitectureRulesDetectViolationsTest`).

### Datenvertrag `UserDataContributor`

- Jedes Modul stellt eine Bean bereit mit `section()`, `entities()`, `export(ownerId, writer)`, `importData(ownerId, reader, mode)`, `deleteAll(ownerId)` und `count(ownerId)`.
  - `ImportMode` ist `PREVIEW` (schreibt nichts) oder `APPLY`.
  - `ImportResult` zählt neu übernommene, schon vorhandene und Konflikte.
- **Feste Reihenfolge über `Ordered`.** Die Werte stehen zentral in `UserDataOrder`, damit Abhängigkeiten an einer Stelle sichtbar sind. Export und Import laufen aufsteigend (Profil zuerst), das Löschen absteigend (Profil zuletzt). Ohne Kaskade erzwingt der Fremdschlüssel diese Reihenfolge.
- **`UserDataRegistry`** sammelt alle Beiträge. Sie lehnt doppelte Abschnitte, Reihenfolgen und Entitäten ab und führt jeden Ablauf in einer Transaktion aus.
- **`UserDataDocument`** hält die Daten als JSON-Baum (Abschnitt, dann Typ, dann Datensätze). Erst #52 legt darauf das Dateiformat mit Schemaversion fest und streamt große Exporte.
- Der erste Beitrag ist `UserProfileDataContributor` für das Profil selbst. Beim Import übernimmt er nichts, weil Name, E-Mail und Sprache aus Keycloak kommen.
- Die Vorlage für Module ist `ExampleNoteDataContributor`. Er gleicht über UUIDs ab und ersetzt fremde IDs.

### Tests

- `AbstractRepositoryIT` stellt drei Hilfen bereit:
  - `newUser()`: Person mit Profil und `login()` für MockMvc.
  - `newOwner()`: `ownerId` mit Profil, wegen des Fremdschlüssels.
  - `expectNotFoundForOtherUser(request)`: Eine zweite Person erhält 404. Das ist eine Zeile je Ressource und Pflicht laut Definition of Done.
- `UserDataRegistryIT` prüft über das JPA-Metamodell, dass jede Entität mit `ownerId` (und `UserProfile`) von einem Beitrag abgedeckt ist. Eine neue Entität ohne Beitrag bricht den Build.
- `KeycloakLoginIT` prüft gegen einen echten Keycloak, dass beim ersten Login ein Profil entsteht und Änderungen an Name, E-Mail und Sprache beim nächsten Login übernommen werden.

## Folgen

- Neue Entitäten mit Personenbezug erben von `OwnedEntity`, ihre Repositories von `OwnedRepository`, und das Modul bringt einen `UserDataContributor` mit einer Reihenfolge aus `UserDataOrder` mit.
- Dienste nehmen die `ownerId` als Parameter und bekommen sie vom Controller aus `CurrentUserService`. So bleiben Dienste ohne Sicherheitskontext testbar und auch für Jobs und den Agenten nutzbar.
- Daten, die anderen dienen (Gym-Daten, für alle freigegebene Übungen), anonymisiert ihr Beitrag in `deleteAll`, statt sie zu löschen (#52).
