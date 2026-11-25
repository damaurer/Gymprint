# ADR 0005: Domänenbasis sowie Modul- und Liquibase-Konventionen

- Status: angenommen
- Datum: 24.11.2026
- Aufgabe: #30 (Schritt 7 von 115), Epic #3 Fundament
- Anforderungen: TNFA-09 · E-72
- Bezug: ADR 0001 (Paketstruktur), docs/02 §3.1 bis §3.3, §3.6, docs/03 B5

## Kontext

Ohne Codegenerator (E-72) braucht jedes Fachmodul feste Regeln, damit Entitäten, Repositories, Dienste, Endpunkte und Schema gleich aussehen. Offline-Erfassung (docs/02 §3.6) verlangt, dass der Client IDs selbst vergibt und Wiederholungen idempotent sind; gleichzeitige Änderungen von zwei Geräten müssen als Konflikt erkannt werden.

## Entscheidung

### `AbstractEntity`

`app.gymprint.domain.AbstractEntity` (`@MappedSuperclass`) für alle Entitäten:

- **`UUID id` ohne Generator.** Der Client darf sie vorgeben; fehlt sie, erzeugt der Dienst `UUID.randomUUID()`. Wiederholt der Client dieselbe Anlage, trifft sie dieselbe ID.
- **`Persistable<UUID>` mit transientem `isNew`**, auf `false` gesetzt in `@PostLoad` und `@PostPersist`. Spring Data ruft für neue Entitäten `persist` statt `merge` auf: genau ein `INSERT`, kein vorheriges `SELECT` (geprüft mit der Hibernate-Statistik).
- **`@Version long version`**: optimistisches Sperren. Ein veralteter Stand scheitert mit `ObjectOptimisticLockingFailureException`; Dienste vergleichen zusätzlich die vom Client mitgeschickte Version, bevor sie ändern (Muster `changeText` im Beispielmodul). Die Abbildung auf HTTP 409 folgt mit dem Fehlerformat in #31.
- **`createdAt`, `updatedAt` als `Instant`** über JPA-Auditing (`JpaConfiguration`). Die Zeit kommt aus einer zentralen `Clock` (UTC) und wird auf Mikrosekunden gekürzt, weil PostgreSQL nicht genauer speichert; sonst unterschiede sich der Wert vor und nach dem Laden.
- `equals` über Klasse und ID, `hashCode` über die Klasse, damit Entitäten auch vor dem Speichern stabil in Sets liegen.

Gespeichert wird immer in UTC (`hibernate.jdbc.time_zone`, `timestamp with time zone`). Die Zeitzone des Sportlers liegt am Profil (#43) und dient nur für Tagesgrenzen (Streak, Kontingente, Erinnerungen).

### Modulaufbau

Je Fachmodul unter `app.gymprint.<modul>`:

| Paket | Inhalt |
|---|---|
| `domain` | Entitäten, fachliche Methoden statt Settern |
| `repository` | Spring-Data-Schnittstellen auf Basis von `Repository<T, UUID>` mit ausschließlich eigentümergebundenen Methoden |
| `service` | Transaktionen, DTOs als Records, Abbildung von Hand (MapStruct nur, wenn es spürbar Arbeit spart) |
| `web.rest` | fachliche Endpunkte von Hand; fremde IDs ergeben 404; nie generisches CRUD |

Die Vorlage ist das Beispielmodul `app.gymprint.example` im Testbaum (Entität, Repository, Dienst, Endpunkt, Changelog, Builder, Test). Es liegt bewusst nur im Test, damit nichts davon ausgeliefert wird.

### Liquibase

- Querschnitt unter `db/changelog/core/` (Baseline, Erweiterungen `pg_trgm` und `unaccent`), jedes Fachmodul unter `db/changelog/<modul>/`, eingebunden mit `includeAll` in `db.changelog-master.yaml`. Dateien `NNNN-<beschreibung>.yaml`, Changeset-IDs `<modul>-NNNN-<beschreibung>`, Autor `gymprint`.
- Ein Changeset je Änderung; bestehende Changesets werden nie geändert. Ausnahme dieses Mal: Die beiden Changesets aus #25/#28 sind nach `core/` gezogen und umbenannt, weil sie noch in keinem Betrieb liefen. Sie sind wiederholbar (`tagDatabase`, `CREATE EXTENSION IF NOT EXISTS`), lokale Datenbanken laufen also ohne Zurücksetzen weiter.
- Spaltenänderungen über zwei Releases: erweitern (neue Spalte, Code schreibt beide), umstellen (Code liest neu), aufräumen (alte Spalte entfernen). So bleibt ein Rollback auf das vorige Image ohne Datenbanksicherung möglich (docs/03 B5).
- Namen immer angeben: `pk_<tabelle>`, `fk_<tabelle>_<ziel>`, `ux_<tabelle>_<spalten>`, `ix_<tabelle>_<spalten>`; Tabellen und Spalten `snake_case` im Singular.
- `ddl-auto: validate` bleibt: Weicht eine Entität vom Schema ab, startet die Anwendung nicht.
- Entwicklungsdaten nur unter `db/changelog/dev/` im Kontext `dev` (#28). Im Profil `test` kommt `db.changelog-test.yaml` dazu, das zusätzlich die Tabellen der Beispiel- und Testmodule anlegt.

### Testunterstützung

- `AbstractRepositoryIT`: `@SpringBootTest` gegen PostgreSQL aus Testcontainers mit derselben Konfiguration wie die übrigen Integrationstests (ein gemeinsamer Kontext, ein Container). Ohne umschließende Transaktion; Aktionen committen über `TransactionTemplate`, damit Version, Auditing und Konflikte wie im Betrieb wirken. Zugriff auf die Hibernate-Statistik (im Profil `test` eingeschaltet).
- `TestIds` für eigene UUIDs je Test, Builder je Entität (Beispiel `ExampleNoteBuilder`).

## Folgen

- Jedes neue Modul folgt der Vorlage; Abweichungen brauchen einen Grund im PR.
- Die Prüfung, dass Repositories nur eigentümergebundene Methoden anbieten, ist heute eine Regel im Review; ArchUnit-Regeln dazu kommen in #31.
- Nachtrag #43 (ADR 0018): Entitäten mit Eigentümer erben von `OwnedEntity`, ihre Repositories von `OwnedRepository`; ArchUnit prüft beides und jede Methode auf Eigentümerbindung.
