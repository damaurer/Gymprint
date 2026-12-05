# ADR 0023: Synchronisation auf dem Server

- Status: angenommen
- Datum: 25.11.2026
- Aufgabe: #48 (Schritt 25 von 115), Epic #6 Offline-Kern und Synchronisation
- Anforderungen: FA-PWA-03 · FA-PWA-05 · FA-WORK-10 · NFA-04 · E-04 · E-45
- Bezug: docs/02 §3.3, §3.4, §3.6 · ADR 0005 (Schema) · ADR 0018 (Eigentümer) · ADR 0021 (geplante Aufgaben)

## Kontext

Der Client arbeitet lokal und sendet Änderungen über eine Warteschlange. Der Server muss jede Operation genau einmal anwenden, Konflikte nach festen Regeln lösen und jedem Gerät lückenlos liefern, was sich seit seinem letzten Stand geändert hat. Die Offline-Logik soll es nur einmal geben; Fachmodule hängen sich mit einem Handler ein.

## Entscheidung

### Endpunkte

| Endpunkt | Inhalt |
|---|---|
| `POST /api/sync/push` | Stapel von 1 bis 200 Operationen. Antwort: ein Ergebnis je Operation in derselben Reihenfolge. |
| `GET /api/sync/changes?since=&limit=` | Änderungen mit Folge-Nummer größer `since`, aufsteigend, mit dem aktuellen Stand des Objekts (`data`, bei Löschen leer). Vorgabe 500, höchstens 1000; `next` und `more` für die nächste Seite. |
| `GET /api/sync/snapshot` | `{"seq": n, "entities": {"<entity>": [ … ]}}`, gestreamt. Folge-Nummer und Daten stammen aus demselben Schnappschuss der Datenbank (`REPEATABLE READ`); danach holt das Gerät nur noch `changes` ab `seq`. Geschrieben wird im Anfrage-Thread direkt in den Ausgabestrom, nicht über `StreamingResponseBody`: asynchron speicherte Spring Session eine neue Sitzung aus zwei Threads und scheiterte am doppelten Schlüssel. |

- Alle drei verlangen Anmeldung und Einwilligung (ADR 0020). Der Eigentümer kommt aus der Anmeldung.
- Grenzen: `sync-push` 120 je Minute, `sync-snapshot` 10 je Stunde.

### Operation und Ergebnis

Operation: `idempotencyKey`, `entity`, `id`, `baseVersion`, `op` (`CREATE`, `UPDATE`, `DELETE`, `COMMUNITY`), `patch` (nur geänderte Felder), `fieldClock` (Zeitpunkt je Feld), `clientTs`.

| Status | Bedeutung |
|---|---|
| `APPLIED` | angewendet; `version` und `server` zeigen den neuen Stand, `discardedFields` Felder, bei denen der Server jünger war |
| `CONFLICT` | Versionsprüfung fehlgeschlagen; `server` zeigt den Serverstand, die App lässt wählen (FA-PWA-05) |
| `DISCARDED` | „Löschen gewinnt“: Das Objekt ist inzwischen gelöscht, `error.sync.deleted` |
| `REJECTED` | abgelehnt mit `type` und `errorKey`, z. B. `error.notFound`, `error.validation`, `error.sync.unknownEntity`, `error.sync.dependencyFailed` |
| `FAILED` | unerwarteter Fehler; nichts gespeichert, der Client sendet später erneut |

### Genau einmal

- Jede Operation läuft in Reihenfolge und in einer eigenen Transaktion.
- Zuerst wird der Schlüssel in `idempotency_key` beansprucht (`insert … on conflict do nothing`), am Ende das Ergebnis als JSON-Text gespeichert. Text statt `jsonb`, damit die Antwort beim zweiten Mal Zeichen für Zeichen gleich ist.
- Gibt es den Schlüssel schon, kommt das gespeicherte Ergebnis zurück. Läuft dieselbe Operation gerade parallel, wartet die Datenbank am eindeutigen Schlüssel auf deren Ende.
- Lehnt ein Handler ab, wird alles aus der Transaktion zurückgerollt und die Ablehnung in einer neuen Transaktion gespeichert. Savepoints würden den Zustand von Hibernate nicht zurücksetzen.
- Der Schlüssel gilt je Person; die Aufbewahrung beträgt 30 Tage (`IdempotencyCleanupJob`, täglich, ShedLock). Seit #125 Aufbewahrungsregel `idempotency-keys` im gemeinsamen Lauf (ADR 0098); die Änderungsfolge selbst gilt seitdem 90 Tage, ältere Stände erhalten 410.
- Scheitert eine Operation (`REJECTED`, `FAILED`), bekommen spätere Operationen auf dasselbe Objekt `error.sync.dependencyFailed`; alle anderen laufen weiter.

### Lückenlose Änderungsfolge

- `sync_change` (Folge-Nummer, Eigentümer, Entität, ID, Art, Version, Zeitpunkt) wird in derselben Transaktion wie die Änderung geschrieben, über `SyncChangeRecorder.record`. Das gilt auch für Änderungen, die nicht aus der Warteschlange kommen (Agent, nächtliche Berechnung, Import).
- Falle: Bei parallelen Transaktionen kann eine kleinere Folge-Nummer später sichtbar werden als eine größere. Ein Gerät, das schon die größere gesehen hat, würde die kleinere sonst dauerhaft überspringen.
- Lösung: Der Recorder vergibt die Nummern erst unmittelbar vor dem Commit (`beforeCommit`), unter `pg_advisory_xact_lock` je Person. Die Sperre hält bis zum Commit. Eine zweite Transaktion derselben Person vergibt ihre Nummern also erst, wenn die erste sichtbar ist; damit erscheinen Nummern in Commit-Reihenfolge.
- Betrifft eine Transaktion mehrere Personen, sperrt sie in fester Reihenfolge. Die Sperre gilt nur für den kurzen Schritt vor dem Commit.
- Eine innere Transaktion (`REQUIRES_NEW`) meldet ihre Änderungen mit ihrem eigenen Commit: Der Recorder löst seine Liste beim Aussetzen der äußeren Transaktion und bindet sie danach wieder.
- Verworfen: Filter über `pg_snapshot_xmin` und eine `xid8`-Spalte. Die Transaktions-ID entsteht beim ersten Schreiben, nicht beim Vergeben der Nummer, und lässt deshalb Lücken zu, wenn die Reihenfolge beider abweicht.
- `SyncIT` prüft das mit einer absichtlich verzögerten Transaktion. Ohne die Sperre schlägt der Test fehl.

### Handler und Konfliktregeln

- Je Entität ein `SyncHandler`-Bean. Doppelte Namen verhindern den Start.
- Vorlage `EntitySyncHandler<E extends OwnedEntity>` für Entitäten mit Eigentümer: Das Modul liefert Laden, Speichern, Löschen und Felder. Die Vorlage setzt die Regel aus docs/02 §3.6 um:

  | `ConflictRule` | Verhalten |
  |---|---|
  | `FIELD_LATEST_WINS` | Feld für Feld gewinnt der jüngere Zeitpunkt. Die Zeitpunkte stehen je Feld in `FieldClocks`. Zeitpunkte aus der Zukunft gelten höchstens 5 Minuten nach der Serverzeit (`gymprint.sync.max-clock-skew`). |
  | `VERSION_CHECK` | Bei abweichender `baseVersion` entscheidet `mergeOnConflict`, z. B. für getrennte Übungen eines Plans. Ohne Zusammenführung entsteht ein Konflikt mit dem Serverstand. |
  | `APPEND_ONLY` | Nur Anlegen. Ein wiederholtes Anlegen liefert den vorhandenen Stand. |
  | `COMMUNITY` | Jede Änderung in Eingangsreihenfolge, ohne Prüfung (Gym-Daten). |

- Löschen gewinnt: Ändern eines gelöschten eigenen Objekts ergibt `DISCARDED`, ein zweites Löschen `APPLIED`. Erkannt wird das an einer `DELETED`-Zeile in `sync_change`.
- Fremde und unbekannte IDs ergeben beide `error.notFound`. Das gilt auch beim Anlegen mit einer fremden ID, damit deren Existenz nicht nach außen dringt.
- Vorlage im Test: `ExampleNoteSyncHandler` (Beispielmodul). Der erste echte Handler kommt mit den Einstellungen in #51.

### Speicherung

- `sync_change` und `idempotency_key` sind technische Protokolle ohne Lebenszyklus. Der Zugriff läuft über JDBC (`SyncChangeStore`, `IdempotencyStore`), alle Abfragen sind eigentümergebunden.
- Beide hängen mit Fremdschlüssel am Profil. Mit dem Konto löscht sie `SyncDataContributor` (`UserDataOrder.SYNC`).
- Exportiert werden sie nicht, weil sie keine Inhalte enthalten.
- `idempotency_key` hat den Primärschlüssel `(owner_id, idempotency_key)`. Er deckt den Zugriff über `owner_id` ab, ein eigener `ix_idempotency_key_owner_id` entfällt.

### Metriken und Logs

- Metriken:
  - `gymprint.sync.push.batch.size` (Stapelgröße)
  - `gymprint.sync.push.duration` (Dauer je Stapel)
  - `gymprint.sync.operations` mit den Tags `entity` und `result`; unbekannte Entitäten zählen als `unknown`
- Logs enthalten nur Schlüssel, Entitätsnamen und Fehlerklassen, nie Inhalte (TNFA-05).

## Konsequenzen

- Jede synchronisierte Entität braucht einen Handler und meldet jede Änderung über `SyncChangeRecorder`. Das gilt auch für Änderungen ohne Warteschlange; sonst sehen andere Geräte sie nicht.
- Für `FIELD_LATEST_WINS` braucht die Tabelle eine Spalte `field_clock` (Text).
- Geteilte Daten (Gyms) brauchen später einen Sichtbarkeitsbereich neben `owner_id` in `sync_change`. Die Sperre und die Abfrage richten sich dann nach diesem Bereich.
- `sync_change` wächst mit jeder Änderung. Eine Aufbewahrungsregel samt Erkennen zu alter Folge-Nummern (Client macht dann eine Erstbefüllung) folgt mit dem Client in #49.
