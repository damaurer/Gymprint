import {
  DOCUMENT,
  Injectable,
  InjectionToken,
  Injector,
  Signal,
  computed,
  inject,
  signal,
} from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { liveQuery } from 'dexie';
import { from, of, switchMap } from 'rxjs';

import { storeDataDbName } from '../auth/csrf-store';
import { PAGE_RELOAD, PwaUpdateService } from '../pwa/pwa-update.service';
import {
  type IndexedDbDependencies,
  LocalDb,
  type LocalRecord,
  type OutboxEntry,
  type OutboxOp,
  COALESCED_ENTITIES,
  COUNTER_FIELDS,
  NESTED_ENTITIES,
  applyCounters,
  applyNested,
  localDbName,
} from './local-db';
import { LOCAL_MIGRATIONS, LOCAL_SCHEMA_VERSION, type LocalMigration } from './local-schema';

/** IndexedDB des Browsers; `null`, wo es keine gibt (z. B. Vorab-Rendern). Tests setzen `fake-indexeddb`. */
export const INDEXED_DB = new InjectionToken<IndexedDbDependencies | null>('INDEXED_DB', {
  factory: () =>
    typeof indexedDB === 'undefined' ? null : { indexedDB, IDBKeyRange: globalThis.IDBKeyRange },
});

/** Schemaversionen; nur Tests ersetzen sie, um Migrationen zu prüfen. */
export const LOCAL_SCHEMA = new InjectionToken<readonly LocalMigration[]>('LOCAL_SCHEMA', {
  factory: () => LOCAL_MIGRATIONS,
});

/** Speicherverwaltung des Browsers (`navigator.storage`), falls vorhanden. */
export const STORAGE_MANAGER = new InjectionToken<StorageManager | null>('STORAGE_MANAGER', {
  factory: () => inject(DOCUMENT).defaultView?.navigator.storage ?? null,
});

/**
 * Merkt sich auf dem Gerät, wessen Datenbank zuletzt offen war (nur der Name, also der Hash). Startet die App
 * offline oder bei gestörtem Server, kennt sie die Person nicht und öffnet darüber die zuletzt genutzte Kopie.
 */
export const LAST_DB_STORAGE = new InjectionToken<Storage | null>('LAST_DB_STORAGE', {
  factory: () => {
    try {
      return inject(DOCUMENT).defaultView?.localStorage ?? null;
    } catch {
      return null;
    }
  },
});

/** Schlüssel in `LAST_DB_STORAGE`. */
export const LAST_DB_KEY = 'gymprint.lastDataDb';

/** Uhr für Feld-Uhren und `clientTs`; in Tests fest. */
export const LOCAL_NOW = new InjectionToken<() => Date>('LOCAL_NOW', {
  factory: () => () => new Date(),
});

/** Eine Änderung an einem Fachobjekt; `patch` enthält nur die geänderten Felder. */
export interface LocalChange {
  readonly entity: string;
  readonly id: string;
  readonly op: OutboxOp;
  readonly patch?: Readonly<Record<string, unknown>>;
  /**
   * Nur bei Gemeinschaftsoperationen, deren Patch eine Aktion beschreibt (Gym-Geräte, #84): Felder, die lokal statt
   * `patch` in den Datensatz kommen (z. B. die Angaben des Gerätedatensatzes beim Übernehmen). An den Server geht
   * weiterhin nur `patch`; seine Antwort ersetzt den Datensatz.
   */
  readonly record?: Readonly<Record<string, unknown>>;
  /** Bei eingebetteten Objekten (`NESTED_ENTITIES`, z. B. `logged-set`): ID des umgebenden Datensatzes. */
  readonly parentId?: string;
}

/** Fehler einer lokalen Änderung (Programmierfehler im Aufrufer, keine Nutzereingabe). */
export class LocalChangeError extends Error {
  constructor(
    readonly reason: 'exists' | 'missing' | 'reservedField',
    change: LocalChange,
  ) {
    super(`${reason}: ${change.op} ${change.entity}`);
    this.name = 'LocalChangeError';
  }
}

export interface StorageEstimate {
  /** Belegte Bytes aller Daten dieser Herkunft (IndexedDB, Cache des Service Workers). */
  readonly usage: number | null;
  readonly quota: number | null;
  /** Der Browser räumt den Speicher nicht von selbst auf. */
  readonly persisted: boolean;
}

/** Felder, die der Speicher selbst führt und die kein Patch setzen darf. */
/** Schlüssel in `meta`: Profil-ID der Person dieser Datenbank. */
const PROFILE_ID_KEY = 'profileId';

const RESERVED_FIELDS = new Set(['id', 'version', 'fieldClock']);

/**
 * Lokale Datenhaltung (#49, docs/02 §3.6, ADR 0024). Die App schreibt immer zuerst hierhin: jede Änderung und ihre
 * Operation für die Warteschlange entstehen in einer IndexedDB-Transaktion, also entweder beide oder keine.
 * Je Person gibt es eine eigene Datenbank; beim Kontowechsel wird nur umgeschaltet, nichts gelöscht.
 */
@Injectable({ providedIn: 'root' })
export class LocalStore {
  private readonly dependencies = inject(INDEXED_DB);
  private readonly migrations = inject(LOCAL_SCHEMA);
  private readonly storage = inject(STORAGE_MANAGER);
  private readonly now = inject(LOCAL_NOW);
  private readonly reload = inject(PAGE_RELOAD);
  private readonly lastDb = inject(LAST_DB_STORAGE);
  private readonly injector = inject(Injector);

  private readonly current = signal<LocalDb | null>(null);
  private readonly persistedState = signal(false);
  private readonly unavailableState = signal(false);
  private waiters: { resolve: (db: LocalDb) => void; reject: (error: unknown) => void }[] = [];
  private openRequest = 0;
  private readonly running = new Set<Promise<unknown>>();
  private readonly writeListeners = new Set<() => void>();

  /** Die Datenbank der angemeldeten Person ist offen. */
  readonly ready = computed(() => this.current() !== null);
  /** IndexedDB ließ sich nicht öffnen (z. B. privater Modus mancher Browser, Speicher voll). */
  readonly unavailable = this.unavailableState.asReadonly();
  /** Der Browser hat dauerhaften Speicher zugesagt. */
  readonly persisted = this.persistedState.asReadonly();
  /** Anzahl der Operationen in der Warteschlange, live. */
  readonly pendingChanges = this.live((db) => db.outbox.count(), 0, this.injector);

  constructor() {
    // Vor einem Update erst alle laufenden Schreibvorgänge abschließen; die neue Version migriert beim Öffnen.
    inject(PwaUpdateService).beforeActivate(() => this.settled());
  }

  /**
   * Öffnet die Datenbank der Person (Profil-ID) und führt dabei offene Migrationen aus; `null` schließt nur.
   * Ein zweiter Aufruf für dieselbe Person ändert nichts.
   */
  async open(profileId: string | null): Promise<LocalDb | null> {
    const request = ++this.openRequest;
    if (!this.dependencies) return null;
    const name = profileId === null ? null : await localDbName(profileId);
    const db = await this.openNamed(name, request);
    if (db && request === this.openRequest) {
      this.remember(db.name);
      // Offline geöffnet (openLastUsed) fehlt das Konto; Einstellungen brauchen die Profil-ID trotzdem (#51).
      await db.meta.put({ key: PROFILE_ID_KEY, value: profileId });
    }
    return db;
  }

  /**
   * Profil-ID der Person, deren Datenbank offen ist, auch wenn sie offline über `openLastUsed` geöffnet wurde und
   * das Konto nicht geladen werden konnte; `null` ohne offene Datenbank oder vor der ersten Anmeldung mit #51.
   */
  async profileId(): Promise<string | null> {
    const db = this.current();
    if (!db) return null;
    const entry = await db.meta.get(PROFILE_ID_KEY);
    return typeof entry?.value === 'string' ? entry.value : null;
  }

  /**
   * Öffnet die Datenbank der zuletzt angemeldeten Person, wenn die App sie nicht laden kann (offline, Server
   * gestört). Ohne gemerkte Person oder nach dem Abmelden bleibt alles zu.
   */
  async openLastUsed(): Promise<LocalDb | null> {
    if (!this.dependencies) return null;
    const name = this.remembered();
    if (name === null) return this.current();
    return this.openNamed(name, ++this.openRequest);
  }

  /** Vergisst die zuletzt genutzte Datenbank (beim Abmelden); die Daten bleiben. */
  forgetLastUsed(): void {
    this.remember(null);
  }

  private async openNamed(name: string | null, request: number): Promise<LocalDb | null> {
    if (!this.dependencies) return null;
    const previous = this.current();
    if (previous && previous.name === name) return previous;
    if (previous) {
      this.current.set(null);
      previous.close();
    }
    if (name === null) {
      this.rememberForServiceWorker(null);
      return null;
    }

    const db = new LocalDb(name, this.dependencies, this.migrations);
    // Eine neuere App-Version in einem anderen Tab will migrieren: Verbindung freigeben und neu laden, damit
    // dieser Tab nicht mit altem Schema weiterschreibt. Geschriebenes ist zu diesem Zeitpunkt gespeichert.
    db.on('versionchange', () => {
      db.close();
      this.reload();
      return false;
    });
    try {
      await db.open();
      await db.meta.put({ key: 'schemaVersion', value: LOCAL_SCHEMA_VERSION });
      await db.readCache.where('expiresAt').below(this.now().getTime()).delete();
    } catch (error) {
      db.close();
      if (request === this.openRequest) {
        this.unavailableState.set(true);
        // Wer auf die Datenbank wartet, bekommt den Fehler, statt ewig zu warten (sonst hinge z. B. das Abmelden).
        const waiting = this.waiters;
        this.waiters = [];
        for (const { reject } of waiting) reject(error);
      }
      throw error;
    }
    if (request !== this.openRequest) {
      // In der Zwischenzeit wurde eine andere Person geöffnet oder geschlossen.
      db.close();
      return this.current();
    }
    this.unavailableState.set(false);
    this.current.set(db);
    this.rememberForServiceWorker(db.name);
    const waiting = this.waiters;
    this.waiters = [];
    for (const { resolve } of waiting) resolve(db);
    await this.requestPersistence(db);
    return db;
  }

  /** Die offene Datenbank; wartet, bis die Person bekannt ist. */
  database(): Promise<LocalDb> {
    const db = this.current();
    if (db) return Promise.resolve(db);
    return new Promise((resolve, reject) => this.waiters.push({ resolve, reject }));
  }

  /**
   * Schreibt eine Änderung lokal und legt die Operation für die Warteschlange an, beides in einer Transaktion.
   * Feld-Uhren bekommen nur die geänderten Felder. Liefert den neuen Stand, beim Löschen `null`.
   */
  write(change: LocalChange): Promise<LocalRecord | null> {
    const run = (db: LocalDb) =>
      this.track(
        this.writeIn(db, change).then((record) => {
          for (const listener of this.writeListeners) listener();
          return record;
        }),
      );
    // Erst ab der offenen Datenbank zählt der Vorgang als laufend; vorher ist nichts geschrieben, und `settled()`
    // (Abmelden, Update) darf nicht auf eine Person warten, die vielleicht nie kommt.
    const db = this.current();
    if (db) return run(db);
    return this.database().then(run);
  }

  /**
   * Mehrere Änderungen in einer Transaktion: alle oder keine (z. B. Import eines Plans mit neuen eigenen Übungen,
   * #63). Die Operationen stehen in dieser Reihenfolge in der Warteschlange.
   */
  writeAll(changes: readonly LocalChange[]): Promise<(LocalRecord | null)[]> {
    const run = (db: LocalDb) => {
      const tables = [
        ...new Set(
          changes.map((change) => NESTED_ENTITIES[change.entity]?.parent ?? change.entity),
        ),
      ].map((entity) => db.records(entity));
      return this.track(
        db
          .transaction('rw', [...tables, db.outbox], async () => {
            const records: (LocalRecord | null)[] = [];
            for (const change of changes) records.push(await this.writeIn(db, change));
            return records;
          })
          .then((records) => {
            for (const listener of this.writeListeners) listener();
            return records;
          }),
      );
    };
    const db = this.current();
    if (db) return run(db);
    return this.database().then(run);
  }

  /**
   * Liest ein Objekt neu, das außerhalb dieser Seite geändert wurde (der Service Worker schreibt einen Satz aus der
   * Pausen-Benachrichtigung direkt in IndexedDB, #66), und meldet es den Abfragen von `live`. Dexie sieht fremde
   * Schreibvorgänge sonst nicht. Schreibt nichts in die Warteschlange.
   */
  async refresh(entity: string, id: string): Promise<void> {
    const db = this.current();
    if (!db) return;
    const table = db.records(entity);
    await this.track(
      db.transaction('rw', table, async () => {
        const record = await table.get(id);
        if (record) await table.put(record);
      }),
    );
  }

  /** Meldet sich für jede erfolgreiche lokale Änderung an (Abgleich gebündelt danach, #50); Rückgabe meldet ab. */
  onWrite(listener: () => void): () => void {
    this.writeListeners.add(listener);
    return () => this.writeListeners.delete(listener);
  }

  private writeIn(db: LocalDb, change: LocalChange): Promise<LocalRecord | null> {
    const patch = { ...change.patch };
    if (Object.keys(patch).some((field) => RESERVED_FIELDS.has(field)))
      return Promise.reject(new LocalChangeError('reservedField', change));
    if (NESTED_ENTITIES[change.entity]) return this.writeNested(db, change, patch);
    const table = db.records(change.entity);
    return db.transaction('rw', table, db.outbox, async () => {
      const at = this.now().toISOString();
      const existing = await table.get(change.id);
      if (change.op === 'CREATE' && existing) throw new LocalChangeError('exists', change);
      // Gemeinschaftsoperationen (Gyms) legen an oder ändern; der Server entscheidet
      if ((change.op === 'UPDATE' || change.op === 'DELETE') && !existing)
        throw new LocalChangeError('missing', change);

      const clocks = Object.fromEntries(Object.keys(patch).map((field) => [field, at]));
      let record: LocalRecord | null = null;
      if (change.op === 'DELETE') {
        await table.delete(change.id);
      } else {
        const counters = COUNTER_FIELDS[change.entity] ?? {};
        record = {
          ...existing,
          ...(change.op === 'COMMUNITY' && change.record ? change.record : patch),
          id: change.id,
          fieldClock: {
            ...existing?.fieldClock,
            ...Object.fromEntries(Object.entries(clocks).filter(([field]) => !(field in counters))),
          },
        };
        // Zähler: lokal der neue Wert, an den Server nur die Differenz (#93)
        applyCounters(change.entity, record, existing, patch);
        await table.put(record);
      }
      if (change.op === 'UPDATE' && COALESCED_ENTITIES.has(change.entity)) {
        // Noch nie gesendete Änderung am selben Objekt: zusammenfassen statt eine zweite auf derselben Basis
        const waiting = (
          await db.outbox.where('[entity+id]').equals([change.entity, change.id]).toArray()
        )
          .filter(
            (item) => item.status === 'pending' && item.attempts === 0 && item.op !== 'DELETE',
          )
          .at(-1);
        if (waiting) {
          await db.outbox.update(waiting.seq!, {
            patch: { ...waiting.patch, ...patch },
            fieldClock: { ...waiting.fieldClock, ...clocks },
            clientTs: at,
          });
          return record;
        }
      }
      const entry: OutboxEntry = {
        idempotencyKey: crypto.randomUUID(),
        entity: change.entity,
        id: change.id,
        op: change.op,
        clientTs: at,
        status: 'pending',
        attempts: 0,
      };
      if (existing?.version !== undefined) entry.baseVersion = existing.version;
      if (change.op !== 'DELETE') {
        entry.patch = patch;
        entry.fieldClock = clocks;
      }
      await db.outbox.add(entry);
      return record;
    });
  }

  /**
   * Eingebettetes Objekt (#75): Die Änderung landet im umgebenden Datensatz, ohne dessen Feld-Uhren zu ändern, die
   * Operation geht als eigene Entität an den Server. Liefert den neuen Stand des umgebenden Datensatzes.
   */
  private writeNested(
    db: LocalDb,
    change: LocalChange,
    patch: Record<string, unknown>,
  ): Promise<LocalRecord | null> {
    const nested = NESTED_ENTITIES[change.entity]!;
    const table = db.records(nested.parent);
    return db.transaction('rw', table, db.outbox, async () => {
      const at = this.now().toISOString();
      const parent = change.parentId === undefined ? undefined : await table.get(change.parentId);
      if (!parent) throw new LocalChangeError('missing', change);
      const op = { id: change.id, op: change.op, patch };
      const record = applyNested(nested, parent, op);
      if (!record)
        throw new LocalChangeError(change.op === 'CREATE' ? 'exists' : 'missing', change);
      await table.put(record);
      const entry: OutboxEntry = {
        idempotencyKey: crypto.randomUUID(),
        entity: change.entity,
        id: change.id,
        op: change.op,
        clientTs: at,
        status: 'pending',
        attempts: 0,
        parentId: parent.id,
      };
      if (change.op !== 'DELETE') {
        entry.patch = patch;
        entry.fieldClock = Object.fromEntries(Object.keys(patch).map((field) => [field, at]));
      }
      await db.outbox.add(entry);
      return record;
    });
  }

  /**
   * Abfrage als Signal, das sich bei jeder passenden Änderung neu berechnet (Dexie `liveQuery`), auch bei
   * Änderungen aus anderen Tabs. Beim Kontowechsel läuft sie auf der neuen Datenbank weiter.
   */
  live<T>(query: (db: LocalDb) => Promise<T> | T, initial: T, injector?: Injector): Signal<T> {
    const context = injector ?? inject(Injector);
    return toSignal(
      toObservable(this.current, { injector: context }).pipe(
        switchMap((db) => (db ? from(liveQuery(() => query(db))) : of(initial))),
      ),
      { initialValue: initial, injector: context },
    );
  }

  /** Anzahl nicht übertragener Operationen; ohne offene Datenbank 0. */
  async pendingCount(): Promise<number> {
    const db = this.current();
    return db ? db.outbox.count() : 0;
  }

  /**
   * Löscht die lokale Kopie der angemeldeten Person (beim Abmelden auf Wunsch). Nur mit leerer Warteschlange;
   * sonst `false` und nichts passiert.
   */
  async deleteLocalData(): Promise<boolean> {
    await this.settled();
    const db = this.current();
    if (!db) return true;
    if ((await db.outbox.count()) > 0) return false;
    this.current.set(null);
    this.openRequest++;
    this.remember(null);
    this.rememberForServiceWorker(null);
    await db.delete();
    return true;
  }

  /**
   * Löscht die lokale Kopie samt Warteschlange, ohne Rückfrage (#52): nur nach einer Kontolöschung, wenn es auf dem
   * Server ohnehin nichts mehr gibt, wohin die Änderungen gehen könnten.
   */
  async discardLocalData(): Promise<void> {
    await this.settled();
    const db = this.current();
    if (!db) return;
    this.current.set(null);
    this.openRequest++;
    this.remember(null);
    this.rememberForServiceWorker(null);
    await db.delete();
  }

  /** Wert aus dem Lese-Cache, solange er nicht abgelaufen ist. */
  async cached<T>(key: string): Promise<T | undefined> {
    const entry = await (await this.database()).readCache.get(key);
    if (!entry || entry.expiresAt <= this.now().getTime()) return undefined;
    return entry.value as T;
  }

  /** Legt gelesene Daten für `ttlMs` Millisekunden ab. */
  async cache(key: string, value: unknown, ttlMs: number): Promise<void> {
    const db = await this.database();
    await db.readCache.put({ key, value, expiresAt: this.now().getTime() + ttlMs });
  }

  /** Entfernt Einträge aus dem Lese-Cache (z. B. Verlauf einer beendeten Verbindung). */
  async uncache(keys: readonly string[]): Promise<void> {
    if (keys.length === 0) return;
    await (await this.database()).readCache.bulkDelete([...keys]);
  }

  /** Speicherstand für die Einstellungen; `null`, wo der Browser ihn nicht kennt. */
  async estimate(): Promise<StorageEstimate | null> {
    if (!this.storage?.estimate) return null;
    const { usage, quota } = await this.storage.estimate();
    const persisted = (await this.storage.persisted?.()) ?? false;
    this.persistedState.set(persisted);
    return { usage: usage ?? null, quota: quota ?? null, persisted };
  }

  /** Dauerhaften Speicher auf Wunsch anfordern (Einstellungen → Geräte, #91); `true`, wenn der Browser zusagt. */
  async requestPersistent(): Promise<boolean> {
    try {
      const persisted = (await this.storage?.persist?.()) ?? false;
      this.persistedState.set(persisted);
      return persisted;
    } catch {
      return false;
    }
  }

  /** Wartet, bis alle angefangenen Schreibvorgänge abgeschlossen sind (erfolgreich oder nicht). */
  async settled(): Promise<void> {
    while (this.running.size > 0) await Promise.allSettled([...this.running]);
  }

  /** Nur im echten Browser; in Tests mit fake-indexeddb gibt es die globale IndexedDB nicht. */
  private rememberForServiceWorker(name: string | null): void {
    if (typeof indexedDB !== 'undefined') void storeDataDbName(name).catch(() => undefined);
  }

  private remembered(): string | null {
    try {
      return this.lastDb?.getItem(LAST_DB_KEY) ?? null;
    } catch {
      return null;
    }
  }

  private remember(name: string | null): void {
    try {
      if (name === null) this.lastDb?.removeItem(LAST_DB_KEY);
      else this.lastDb?.setItem(LAST_DB_KEY, name);
    } catch {
      // Ohne Merken öffnet die App die Kopie erst, wenn die Person wieder geladen ist.
    }
  }

  private track<T>(work: Promise<T>): Promise<T> {
    this.running.add(work);
    const done = () => this.running.delete(work);
    work.then(done, done);
    return work;
  }

  /**
   * Dauerhaften Speicher einmal je Person anfordern (wie in LOCALlift). Ohne ihn darf der Browser IndexedDB bei
   * Platzmangel leeren, samt nicht übertragener Änderungen.
   */
  private async requestPersistence(db: LocalDb): Promise<void> {
    const storage = this.storage;
    if (!storage?.persist) return;
    try {
      let persisted = (await storage.persisted?.()) ?? false;
      if (!persisted && !(await db.meta.get('persistenceRequested'))) {
        persisted = await storage.persist();
        await db.meta.put({ key: 'persistenceRequested', value: this.now().toISOString() });
      }
      this.persistedState.set(persisted);
    } catch {
      // Ohne Zusage läuft die App weiter; die Einstellungen zeigen den Stand.
    }
  }
}
