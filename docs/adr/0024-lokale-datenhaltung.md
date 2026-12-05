# ADR 0024: Lokale Datenhaltung im Browser

- Status: angenommen
- Datum: 26.11.2026
- Aufgabe: #49 (Schritt 26 von 115), Epic #6 Offline-Kern und Synchronisation
- Anforderungen: FA-PWA-03 · FA-WORK-10 · E-04
- Bezug: docs/02 §2, §3.5, §3.6 · ADR 0013 (Service Worker und Updates) · ADR 0017 (Sitzung) · ADR 0023 (Synchronisation auf dem Server)

## Kontext

Die App arbeitet immer zuerst lokal. Jede Änderung muss zusammen mit ihrer Operation für die Warteschlange gespeichert werden, damit nach einem Absturz, Neuladen oder Update nie nur eines von beiden übrig bleibt. Auf einem Gerät können sich mehrere Personen nacheinander anmelden; ihre Daten dürfen sich nie vermischen. LOCALlift hat gezeigt, dass Schemaänderungen und Updates des Service Workers die gefährlichsten Momente sind.

## Entscheidung

### Bibliothek: Dexie

- `dexie` 4.4.7 (Apache-2.0, keine Abhängigkeiten, rund 30 KB gzip im initialen Bundle, das damit bei 128 von 250 KB liegt). Gründe sind Transaktionen über mehrere Tabellen, versionierte Schemata mit Upgrade-Funktionen und `liveQuery`, das Abfragen bei jeder passenden Änderung neu ausführt, auch aus anderen Tabs.
- Ein eigener Wrapper über das rohe IndexedDB-API wäre kleiner, aber Migrationen, Indizes und Live-Abfragen müssten nachgebaut werden. `idb` (kleiner) hat keine Live-Abfragen.
- Tests mit `fake-indexeddb` 6.2.8 (Apache-2.0, nur Entwicklung).

### Eine Datenbank je Person

- Name `gymprint-data-<hash>`: die ersten 128 Bit von SHA-256 über die Profil-ID. Die Profil-ID hängt 1:1 am Keycloak-Subject (ADR 0018); den Subject selbst sieht der Client nicht. Der Hash hält Kennungen aus den Entwicklerwerkzeugen heraus.
- `provideLocalStore()` öffnet die Datenbank, sobald `GET /api/account` die Person liefert. Ein Kontowechsel schließt die alte und öffnet die andere; gelöscht wird dabei nichts.
- Schreiben vor dem Öffnen wartet, bis die Person bekannt ist. Lässt sich IndexedDB nicht öffnen, bekommen wartende Schreibvorgänge den Fehler; `settled()` wartet nur auf Schreibvorgänge mit offener Datenbank, damit Abmelden und Update nie hängen.
- Startet die App ohne Verbindung oder bei gestörtem Server, kennt sie die Person nicht (`AccountService.unverified`). Damit sie trotzdem lokal arbeitet, merkt sich der Speicher in `localStorage` (`gymprint.lastDataDb`) den Namen der zuletzt geöffneten Datenbank, also nur den Hash, und öffnet diese (`openLastUsed`). Kommt die Person später doch, gilt ihre Datenbank. Abmelden über `SignOutService` und das Löschen der lokalen Daten vergessen den Namen, damit auf geteilten Geräten nach dem Abmelden kein Offline-Start die Kopie der vorigen Person öffnet. Ein 401 (ohne Sitzung) schließt die Datenbank, vergisst den Namen aber nicht (ADR 0017).

### Tabellen

| Tabelle | Inhalt |
|---|---|
| `<entity>` | Je Fachobjekt eine Tabelle, Name wie `SyncHandler.entity()`, Schlüssel `id`. Felder flach, dazu `version` (Serverstand) und `fieldClock` (Zeitpunkt je Feld). Kommen mit den Fachmodulen. |
| `outbox` | Operationen wie in ADR 0023 (`idempotencyKey`, `entity`, `id`, `baseVersion`, `op`, `patch`, `fieldClock`, `clientTs`) plus `status` (`pending`, `sending`, `failed`), `attempts`, `lastError`. Reihenfolge über `++seq`, Idempotenzschlüssel eindeutig. |
| `syncState` | Letzte Folge-Nummer und Zeitpunkt des Abgleichs (#50). |
| `readCache` | Fremde und öffentliche Daten mit Ablaufzeit; Abgelaufenes fällt beim Öffnen weg. |
| `meta` | Schemaversion, Zeitpunkt der Anfrage nach dauerhaftem Speicher. |

### Schreiben

- `LocalStore.write({ entity, id, op, patch })` liest den bisherigen Stand, schreibt das Objekt (oder löscht es) und legt die Operation an, alles in einer Dexie-Transaktion über die Fachtabelle und `outbox`. Scheitert ein Schritt, rollt IndexedDB beides zurück.
- Feld-Uhren bekommen nur die Felder des Patches. `baseVersion` ist die Serverversion des bisherigen Stands.
- `id`, `version` und `fieldClock` darf kein Patch setzen; das führt der Speicher selbst.
- Zusammenfassen mehrerer Operationen auf dasselbe Objekt, Senden und Wiederholen kommen mit #50.

### Lesen

- `LocalStore.live(query, initial)` liefert ein Signal über `liveQuery`. Beim Kontowechsel läuft die Abfrage auf der neuen Datenbank weiter.
- Dexie sieht nur eigene Änderungen und solche aus anderen Tabs derselben App. Schreibt etwas am Speicher vorbei in IndexedDB, wird das erst nach dem Neuladen sichtbar.

### Migrationen

- Versionen stehen in `core/offline/local-schema.ts` (`LOCAL_MIGRATIONS`). Bestehende Einträge werden nie geändert; jede Änderung ist eine neue Version mit `stores` (nur die geänderten Tabellen) und bei Bedarf `upgrade` für den Datenumbau.
- Dexie führt fehlende Versionen beim Öffnen in einer Transaktion aus, bevor eine Abfrage durchkommt. So arbeitet die neue App-Version nie auf altem Schema (Lehre aus LOCALlift).
- Ein Test je Version: `MIGRATION_TESTS` in `local-schema.spec.ts`. Fehlt eine Version dort, bricht der Test.
- Vor dem Aktivieren einer neuen Version wartet ein Hook an `PwaUpdateService.beforeActivate`, bis alle angefangenen Schreibvorgänge abgeschlossen sind. Danach lädt die Seite neu, und die neue Version migriert beim Öffnen.
- Läuft in einem anderen Tab schon eine neuere Version und will migrieren (`versionchange`), gibt dieser Tab die Verbindung frei und lädt neu. Sonst bliebe die Migration blockiert, oder der alte Tab schriebe mit altem Schema weiter. Geschriebenes ist zu diesem Zeitpunkt gespeichert.

### Speicher

- Beim ersten Öffnen je Person fragt der Speicher einmal `navigator.storage.persist()` an, außer der Browser hat schon zugesagt. Das Ergebnis steht in `LocalStore.persisted`.
- Die Einstellungen zeigen unter „Speicher auf diesem Gerät“ den belegten Platz (`navigator.storage.estimate()`), ob dauerhafter Speicher aktiv ist und wie viele Änderungen noch nicht übertragen sind.
- Lässt sich IndexedDB nicht öffnen (privater Modus mancher Browser, voller Speicher), setzt der Speicher `unavailable`. Die Anzeige dafür kommt mit dem Sync-Status in #50.

### Abmelden

- `SignOutService.signOut({ deleteLocalData })` prüft vor `AccountService.logout()` die Warteschlange.
- Mit nicht übertragenen Änderungen warnt es mit deren Anzahl und löscht nie. Die Änderungen bleiben auf dem Gerät und gehen nach der nächsten Anmeldung raus.
- Mit leerer Warteschlange und auf Wunsch (Schalter in den Einstellungen) löscht es nach Rückfrage die Datenbank der Person und meldet dann ab.
- Ein 401 löscht weiterhin nie etwas (ADR 0017).

## Folgen

- Fachmodule ergänzen ihre Tabelle als neue Schemaversion mit Test und schreiben nur über `LocalStore.write`.
- Das CSRF-Token liegt weiter in der eigenen kleinen Datenbank `gymprint-session` (#42), weil der Service Worker es ohne Dexie lesen soll.
- Offen für #50: Senden, Wiederholen und Zusammenfassen der Warteschlange, Anwenden der Server-Ergebnisse und der Änderungsfolge, Anzeige von `unavailable`. Offen für den Server: Aufbewahrung von `sync_change` und das Erkennen veralteter `since`-Werte (ADR 0023).
