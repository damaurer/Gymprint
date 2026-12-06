import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import {
  DOCUMENT,
  DestroyRef,
  Injectable,
  InjectionToken,
  Injector,
  computed,
  effect,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { Dexie, type Table } from 'dexie';
import { firstValueFrom } from 'rxjs';

import { AccountService } from '../auth/account.service';
import { ConnectivityService } from './connectivity.service';
import {
  type ConflictEntry,
  ENTITY_DEPENDENCIES,
  type LocalDb,
  type LocalRecord,
  NESTED_ENTITIES,
  type OutboxEntry,
  RETRY_LATER_ERRORS,
  VERSION_CHECKED_ENTITIES,
  applyCounters,
  applyNested,
} from './local-db';
import { COMMUNITY_RULES, SYNC_FOLLOW_UPS } from './sync-hooks';
import { LOCAL_NOW, LocalStore } from './local-store.service';
import { DEVICE_ID } from '../settings/device-id';
import { setServerHint } from '../preferences/preferences.service';
import {
  RESEND_ACTIVE_ENTITY,
  RESEND_ENTITY,
  SYNC_EPOCH_KEY,
  epochChanged,
  resendActiveOperations,
  resendOperations,
} from './sync-epoch';

/** Höchstens so viele Operationen je `POST /api/sync/push` (Grenze des Servers, ADR 0023). */
export const PUSH_BATCH_SIZE = 200;
/** Änderungen je Seite von `GET /api/sync/changes`. */
export const CHANGES_PAGE_SIZE = 500;
/** Lokale Änderungen werden gebündelt: Abgleich so lange nach der letzten. */
export const SYNC_DEBOUNCE_MS = 2_000;
/** Regelmäßiger Abgleich, solange die App im Vordergrund ist. */
export const SYNC_INTERVAL_MS = 5 * 60_000;
/** Wartezeit nach dem ersten Fehler; sie verdoppelt sich bis `RETRY_MAX_MS`. */
export const RETRY_BASE_MS = 2_000;
export const RETRY_MAX_MS = 5 * 60_000;
/** Tag für Background Sync im Service Worker (sw.ts). */
export const SYNC_TAG = 'gymprint-sync';

/** Zufall für den Anteil an der Wartezeit; in Tests fest. */
export const SYNC_RANDOM = new InjectionToken<() => number>('SYNC_RANDOM', {
  factory: () => Math.random,
});

/** Ergebnis je Operation von `POST /api/sync/push` (`SyncResult`, ADR 0023). */
export interface PushResult {
  idempotencyKey: string;
  status: 'APPLIED' | 'CONFLICT' | 'DISCARDED' | 'REJECTED' | 'FAILED';
  entity: string;
  id: string;
  version?: number;
  server?: Record<string, unknown>;
  discardedFields?: string[];
  type?: string;
  errorKey?: string;
}

/** Antwort von `POST /api/sync/push` (`PushResponse`): ein Ergebnis je Operation, in derselben Reihenfolge. */
interface PushResponse {
  results: PushResult[];
}

interface ServerChange {
  seq: number;
  entity: string;
  id: string;
  kind: 'CREATED' | 'UPDATED' | 'DELETED';
  version: number;
  data?: Record<string, unknown> | null;
}

interface ChangesPage {
  changes: ServerChange[];
  next: number;
  more: boolean;
  /** Änderungen gemeinsamer Daten im Spiegelungsumfang (Gyms, ADR 0053); nur mit `scopeSince`. */
  scopeChanges?: ServerChange[];
  scopeNext?: number | null;
  /** Sync-Epoche des Servers: ID der letzten Wiederherstellung (#125). */
  epoch?: string;
}

interface Snapshot {
  seq: number;
  /** Folge-Nummer der Bereichsänderungen (gemeinsame Daten), ab der `scopeSince` weiterläuft. */
  scopeSeq?: number;
  /** Sync-Epoche des Servers (#125). */
  epoch?: string;
  entities: Record<string, Record<string, unknown>[]>;
}

/** Stand beider Änderungsfolgen: eigene Daten (`since`) und gemeinsame Daten im Spiegelungsumfang (`scopeSince`). */
interface FeedPosition {
  since: number;
  scopeSince: number;
}

/** Wahl im Konflikt-Sheet. */
export type ConflictChoice = 'local' | 'server';

/** Der Server hat mindestens eine Operation nicht verarbeiten können (`FAILED`); später erneut. */
class RetryLater extends Error {}

/** Der Server wurde wiederhergestellt oder der Stand des Geräts ist zu alt (#125): erneut senden und neu laden. */
class RestartFeed extends Error {}

export const SYNC_STATE_KEY = 'changes';
/**
 * Cookie „lokale Kopie vollständig“ (`RoutePreloads.LOCAL_COPY_COOKIE`, #280): Fehlt er, holt der nächste Abgleich die
 * Erstbefüllung (und die Startseite `GET /api/dashboard`); dann lädt der Server beides schon mit der Seite vor.
 */
export const LOCAL_COPY_COOKIE = 'gymprint-local';
/**
 * Stand der Bereichsänderungen (#82). Fehlt er (Gerät von vor #82), holt der nächste Abgleich die Erstbefüllung
 * erneut: Erst damit kommen festes Gym, Favoriten und die gespiegelten Gyms auf das Gerät.
 */
export const SCOPE_STATE_KEY = 'scope';
/** Abhängige Operation hinter einer fehlgeschlagenen: beim nächsten Mal erneut, nicht als Ablehnung zeigen. */
const DEPENDENCY_FAILED = 'error.sync.dependencyFailed';
/** Felder, die der Speicher führt und die nie aus Serverdaten übernommen werden. */
const LOCAL_ONLY = new Set(['fieldClock']);

/**
 * Abgleich mit dem Server (#50, docs/02 §3.6, ADR 0025): einmal ein vollständiger Stand, danach nur noch Änderungen
 * seit der letzten Folge-Nummer; eigene Änderungen gehen in Reihenfolge und stapelweise aus der Warteschlange.
 * Eingehende Daten überschreiben nie Felder, die auf diesem Gerät noch auf Übertragung warten.
 */
@Injectable({ providedIn: 'root' })
export class SyncService {
  private readonly http = inject(HttpClient);
  private readonly store = inject(LocalStore);
  private readonly connectivity = inject(ConnectivityService);
  private readonly account = inject(AccountService);
  private readonly now = inject(LOCAL_NOW);
  private readonly random = inject(SYNC_RANDOM);
  private readonly document = inject(DOCUMENT);
  private readonly destroyRef = inject(DestroyRef);
  private readonly injector = inject(Injector);
  private readonly communityRules = inject(COMMUNITY_RULES);
  private readonly followUps = inject(SYNC_FOLLOW_UPS);
  private readonly deviceId = inject(DEVICE_ID);

  private readonly syncingState = signal(false);
  private readonly lastSyncState = signal<Date | null>(null);
  private readonly failedState = signal(false);
  private readonly retryState = signal<number | null>(null);
  private running: Promise<void> | null = null;
  private again = false;
  private failures = 0;
  private retryTimer?: ReturnType<typeof setTimeout>;
  private debounceTimer?: ReturnType<typeof setTimeout>;
  private started = false;

  /** Ein Abgleich läuft. */
  readonly syncing = this.syncingState.asReadonly();
  /** Zeitpunkt des letzten vollständigen Abgleichs. */
  readonly lastSync = this.lastSyncState.asReadonly();
  /** Der letzte Versuch ist gescheitert; der nächste kommt mit wachsendem Abstand. */
  readonly failed = this.failedState.asReadonly();
  /** Wartezeit bis zum nächsten Versuch nach einem Fehler in Millisekunden; `null` ohne geplanten Versuch. */
  readonly retryIn = this.retryState.asReadonly();
  /** Konflikte, Verworfenes und Ablehnungen, älteste zuerst. */
  readonly conflicts = this.store.live(
    // `id` ist der zufällige Idempotenzschlüssel; die Reihenfolge ergibt der Zeitpunkt.
    async (db) => (await db.conflicts.toArray()).sort((a, b) => a.at.localeCompare(b.at)),
    [],
  );
  readonly conflictCount = computed(() => this.conflicts().length);

  /**
   * Startet die Auslöser: Öffnen der Datenbank und Wiederverbindung, 2 s nach der letzten lokalen Änderung, Rückkehr
   * in den Vordergrund, alle 5 Minuten im Vordergrund und Nachrichten des Service Workers (Background Sync).
   */
  start(): void {
    if (this.started) return;
    this.started = true;
    const view = this.document.defaultView;

    effect(
      () => {
        if (
          this.store.ready() &&
          this.connectivity.deviceOnline() &&
          !this.account.sessionExpired()
        )
          untracked(() => void this.sync());
      },
      { injector: this.injector },
    );

    const unsubscribe = this.store.onWrite(() => {
      clearTimeout(this.debounceTimer);
      this.debounceTimer = setTimeout(() => void this.sync(), SYNC_DEBOUNCE_MS);
      void this.registerBackgroundSync();
    });

    const onVisible = () => {
      if (this.document.visibilityState === 'visible') void this.sync();
    };
    this.document.addEventListener('visibilitychange', onVisible);
    const interval = setInterval(() => {
      if (this.document.visibilityState === 'visible') void this.sync();
    }, SYNC_INTERVAL_MS);
    const onMessage = (event: MessageEvent) => {
      if ((event.data as { type?: string } | null)?.type === 'SYNC') void this.sync();
    };
    view?.navigator.serviceWorker?.addEventListener('message', onMessage);

    this.destroyRef.onDestroy(() => {
      unsubscribe();
      clearTimeout(this.debounceTimer);
      clearTimeout(this.retryTimer);
      clearInterval(interval);
      this.document.removeEventListener('visibilitychange', onVisible);
      view?.navigator.serviceWorker?.removeEventListener('message', onMessage);
    });
  }

  /**
   * Gleicht jetzt ab. Läuft schon einer, folgt direkt danach ein weiterer (Änderungen während des Laufs gehen
   * nicht verloren). Fehler landen nicht beim Aufrufer, sondern in `failed` und im nächsten Versuch.
   */
  sync(): Promise<void> {
    if (this.running) {
      this.again = true;
      return this.running;
    }
    this.running = this.run().finally(() => {
      this.running = null;
      if (this.again) {
        this.again = false;
        void this.sync();
      }
    });
    return this.running;
  }

  private async run(): Promise<void> {
    // Nicht `offline()`: War nur der Server zuletzt unerreichbar, hebt erst ein erneuter Versuch das wieder auf.
    if (!this.connectivity.deviceOnline() || this.account.sessionExpired() || !this.store.ready())
      return;
    const db = await this.store.database();
    clearTimeout(this.retryTimer);
    this.syncingState.set(true);
    try {
      const state = await db.syncState.get(SYNC_STATE_KEY);
      const scope = await db.syncState.get(SCOPE_STATE_KEY);
      setServerHint(this.document, LOCAL_COPY_COOKIE, state && scope ? '1' : null);
      const position =
        state && scope
          ? { since: state.seq, scopeSince: scope.seq }
          : await this.loadSnapshot(db, state !== undefined || scope !== undefined);
      setServerHint(this.document, LOCAL_COPY_COOKIE, '1');
      await this.push(db);
      try {
        await this.pull(db, position);
      } catch (error) {
        if (!(error instanceof RestartFeed) && !isExpired(error)) throw error;
        await this.restart(db);
      }
      for (const followUp of this.followUps) await followUp.afterSync(db);
      this.connectivity.markReachable();
      this.failures = 0;
      this.failedState.set(false);
      this.retryState.set(null);
      this.lastSyncState.set(this.now());
    } catch (error) {
      this.onError(error);
    } finally {
      this.syncingState.set(false);
    }
  }

  /**
   * Erstbefüllung: vollständiger Stand und die Folge-Nummer, ab der danach nur noch Änderungen kommen. `prune` löscht,
   * was lokal liegt, aber nicht mehr auf dem Server ist; nur auf einem Gerät mit früherem Stand. Beim ersten Mal liegt
   * lokal nur, was Seiten schon online gelesen haben (z. B. Geräte oder Verlauf eines Gyms außerhalb des Spiegels), und
   * das bleibt (#278: die Seite ist oft vor dem Snapshot fertig).
   */
  private async loadSnapshot(db: LocalDb, prune: boolean): Promise<FeedPosition> {
    const snapshot = await firstValueFrom(this.http.get<Snapshot>('/api/sync/snapshot'));
    const tables = Object.keys(snapshot.entities)
      .filter((entity) => hasTable(db, entity))
      .map((entity) => db.records(entity));
    await db.transaction('rw', [...tables, db.outbox, db.syncState], async () => {
      for (const table of tables) {
        const records = snapshot.entities[table.name];
        const ids = new Set(records.map((record) => String(record['id'])));
        for (const record of records) await this.applyServer(db, table.name, record);
        // Was lokal liegt, aber weder auf dem Server noch in der Warteschlange ist, ist woanders gelöscht.
        if (!prune) continue;
        for (const local of await table.toArray()) {
          if (!ids.has(local.id) && (await pendingFor(db, table.name, local.id)).length === 0)
            await table.delete(local.id);
        }
      }
      const at = this.now().toISOString();
      await db.syncState.put({ key: SYNC_STATE_KEY, seq: snapshot.seq, at });
      await db.syncState.put({ key: SCOPE_STATE_KEY, seq: snapshot.scopeSeq ?? 0, at });
    });
    if (snapshot.epoch !== undefined)
      await db.meta.put({ key: SYNC_EPOCH_KEY, value: snapshot.epoch });
    return { since: snapshot.seq, scopeSince: snapshot.scopeSeq ?? 0 };
  }

  /**
   * Nach einer Wiederherstellung des Servers oder mit zu altem Stand (#125, `sync-epoch.ts`): Warteschlange senden,
   * Einheiten der letzten 24 Stunden und das laufende Training dieses Geräts erneut senden, dann neu laden.
   */
  private async restart(db: LocalDb): Promise<void> {
    await this.push(db);
    const newKey = () => crypto.randomUUID();
    const operations = [
      ...resendOperations(await db.records(RESEND_ENTITY).toArray(), this.now(), newKey),
      ...(hasTable(db, RESEND_ACTIVE_ENTITY)
        ? resendActiveOperations(
            await db.records(RESEND_ACTIVE_ENTITY).toArray(),
            this.deviceId,
            this.now(),
            newKey,
          )
        : []),
    ];
    for (let start = 0; start < operations.length; start += PUSH_BATCH_SIZE) {
      await firstValueFrom(
        this.http.post<PushResponse>('/api/sync/push', {
          operations: operations.slice(start, start + PUSH_BATCH_SIZE),
        }),
      );
    }
    await this.pull(db, await this.loadSnapshot(db, true));
  }

  /** Überträgt die Warteschlange in Reihenfolge, je Stapel höchstens 200 Operationen. */
  private async push(db: LocalDb): Promise<void> {
    for (;;) {
      const { entries, held } = sendable(await db.outbox.orderBy('seq').toArray(), this.now());
      const chosen = entries.slice(0, PUSH_BATCH_SIZE);
      if (chosen.length === 0) return;
      // Nur Status und Versuche setzen und danach neu lesen: Eine lokale Änderung, die seit dem Lesen in eine noch
      // nicht gesendete Operation zusammengefasst wurde, geht so mit hinaus, statt überschrieben zu werden; ab
      // „sending“ legt jede weitere Änderung eine eigene Operation an.
      for (const entry of chosen)
        await db.outbox.update(entry.seq!, { status: 'sending', attempts: entry.attempts + 1 });
      const batch = (await db.outbox.bulkGet(chosen.map((entry) => entry.seq!))).filter(
        (entry): entry is OutboxEntry => entry !== undefined,
      );
      if (batch.length === 0) return;
      const response = await firstValueFrom(
        this.http.post<PushResponse>('/api/sync/push', { operations: batch.map(toOperation) }),
      );
      const retry = await this.applyResults(db, batch, response?.results ?? []);
      if (retry) throw new RetryLater();
      // Zurückgehaltene Änderungen versionsgeprüfter Objekte gehen im nächsten Stapel, auf der neuen Basis
      if (batch.length < PUSH_BATCH_SIZE && !held) return;
    }
  }

  /** Verarbeitet die Antworten in einer Transaktion; `true`, wenn etwas später erneut gesendet werden muss. */
  private async applyResults(
    db: LocalDb,
    batch: OutboxEntry[],
    results: PushResult[],
  ): Promise<boolean> {
    const tables = [...new Set(batch.map((entry) => entry.entity))]
      .filter((entity) => hasTable(db, entity))
      .map((entity) => db.records(entity));
    let retry = false;
    await db.transaction('rw', [...tables, db.outbox, db.conflicts], async () => {
      const at = this.now().toISOString();
      for (const [index, entry] of batch.entries()) {
        const result = results[index];
        if (!result || result.idempotencyKey !== entry.idempotencyKey) {
          // Antwort passt nicht zur Anfrage: nichts verwerfen, später erneut.
          await db.outbox.update(entry.seq!, { status: 'pending' });
          retry = true;
          continue;
        }
        const conflict = (fields: Partial<ConflictEntry>): Promise<string> =>
          db.conflicts.put({
            id: entry.idempotencyKey,
            entity: entry.entity,
            objectId: entry.id,
            op: entry.op,
            at,
            kind: 'conflict',
            ...fields,
          });
        switch (result.status) {
          case 'APPLIED':
            await db.outbox.delete(entry.seq!);
            if (VERSION_CHECKED_ENTITIES.has(entry.entity)) await rebase(db, entry, result);
            if (result.server) await this.applyServer(db, entry.entity, result.server);
            if (result.discardedFields?.length)
              await conflict({
                kind: 'discarded',
                discardedFields: result.discardedFields,
                local: pick(entry.patch, result.discardedFields),
                server: result.server,
              });
            break;
          case 'CONFLICT': {
            if (entry.op === 'COMMUNITY') {
              // Dublette eines offline angelegten Gyms: Die Operation bleibt stehen (abhängige warten), bis die Person
              // wählt: vorhandenes übernehmen oder trotzdem anlegen (`resolve`).
              await db.outbox.update(entry.seq!, {
                status: 'failed',
                lastError: result.errorKey ?? 'error.sync.conflict',
              });
              if (result.server) await this.applyServer(db, entry.entity, result.server);
              await conflict({ kind: 'conflict', local: entry.patch, server: result.server });
              break;
            }
            await db.outbox.delete(entry.seq!);
            // Spätere, nie gesendete Änderungen am selben Objekt gehören zur eigenen Fassung im Konflikt-Sheet
            const later = VERSION_CHECKED_ENTITIES.has(entry.entity)
              ? (await pendingFor(db, entry.entity, entry.id)).filter(
                  (item) =>
                    item.attempts === 0 && item.status === 'pending' && item.op === 'UPDATE',
                )
              : [];
            const local = later.reduce((patch, item) => ({ ...patch, ...item.patch }), {
              ...entry.patch,
            });
            await db.outbox.bulkDelete(later.map((item) => item.seq!));
            if (result.server) await this.applyServer(db, entry.entity, result.server);
            await conflict({ kind: 'conflict', local, server: result.server });
            break;
          }
          case 'DISCARDED':
            // Löschen gewinnt: Das Objekt ist auf dem Server gelöscht.
            await db.outbox.delete(entry.seq!);
            if (hasTable(db, entry.entity)) await db.records(entry.entity).delete(entry.id);
            await conflict({ kind: 'discarded', local: entry.patch, errorKey: result.errorKey });
            break;
          case 'REJECTED': {
            const later = result.errorKey ? RETRY_LATER_ERRORS[result.errorKey] : undefined;
            if (result.errorKey === DEPENDENCY_FAILED) {
              await db.outbox.update(entry.seq!, { status: 'pending' });
            } else if (later) {
              // Behalten und später mit neuem Schlüssel senden; unter dem alten bliebe es abgelehnt (#82)
              await db.outbox.update(entry.seq!, {
                status: 'pending',
                idempotencyKey: crypto.randomUUID(),
                notBefore: later(this.now()).toISOString(),
                lastError: result.errorKey,
              });
            } else {
              await db.outbox.update(entry.seq!, { status: 'failed', lastError: result.errorKey });
              await conflict({ kind: 'rejected', local: entry.patch, errorKey: result.errorKey });
            }
            break;
          }
          default:
            // FAILED: nicht gespeichert, die Operation bleibt und geht beim nächsten Versuch erneut raus.
            await db.outbox.update(entry.seq!, { status: 'pending' });
            retry = true;
        }
      }
    });
    return retry;
  }

  /**
   * Holt alle Änderungen seit `since` (eigene Daten) und `scopeSince` (gemeinsame Daten im Spiegelungsumfang)
   * seitenweise und merkt sich nach jeder Seite beide Folge-Nummern.
   */
  private async pull(db: LocalDb, position: FeedPosition): Promise<void> {
    let { since: seq, scopeSince } = position;
    for (;;) {
      const params = new HttpParams()
        .set('since', seq)
        .set('scopeSince', scopeSince)
        .set('limit', CHANGES_PAGE_SIZE);
      const page = await firstValueFrom(
        this.http.get<ChangesPage>('/api/sync/changes', { params }),
      );
      const known = (await db.meta.get(SYNC_EPOCH_KEY))?.value;
      if (epochChanged(known, page.epoch)) throw new RestartFeed();
      if (known === undefined && page.epoch !== undefined)
        await db.meta.put({ key: SYNC_EPOCH_KEY, value: page.epoch });
      const changes = [...page.changes, ...(page.scopeChanges ?? [])];
      const tables = [...new Set(changes.map((change) => change.entity))]
        .filter((entity) => hasTable(db, entity))
        .map((entity) => db.records(entity));
      const scopeNext = page.scopeNext ?? scopeSince;
      await db.transaction('rw', [...tables, db.outbox, db.syncState], async () => {
        for (const change of changes) {
          if (!hasTable(db, change.entity)) continue;
          if (change.kind === 'DELETED' || !change.data) {
            // Löschen gewinnt, auch gegen eigene ausstehende Änderungen; der Server meldet die als verworfen.
            await db.records(change.entity).delete(change.id);
          } else {
            await this.applyServer(db, change.entity, change.data);
          }
        }
        const at = this.now().toISOString();
        await db.syncState.put({ key: SYNC_STATE_KEY, seq: page.next, at });
        await db.syncState.put({ key: SCOPE_STATE_KEY, seq: scopeNext, at });
      });
      seq = page.next;
      scopeSince = scopeNext;
      if (!page.more) return;
    }
  }

  /**
   * Übernimmt den Stand des Servers für ein Objekt. Felder, die hier noch in der Warteschlange stehen, behalten
   * ihren lokalen Wert und ihre Feld-Uhr; ein lokal gelöschtes Objekt bleibt gelöscht.
   */
  private async applyServer(
    db: LocalDb,
    entity: string,
    data: Record<string, unknown>,
  ): Promise<void> {
    if (!hasTable(db, entity)) return;
    const table: Table<LocalRecord, string> = db.records(entity);
    const id = String(data['id']);
    const pending = await pendingFor(db, entity, id);
    if (pending.some((entry) => entry.op === 'DELETE')) return;
    const local = await table.get(id);
    const record: LocalRecord = { id, fieldClock: {} };
    for (const [field, value] of Object.entries(data)) {
      if (!LOCAL_ONLY.has(field)) record[field] = value;
    }
    for (const field of new Set(pending.flatMap((entry) => Object.keys(entry.patch ?? {})))) {
      if (local && field in local) record[field] = local[field];
      const clock = local?.fieldClock[field];
      if (clock) record.fieldClock[field] = clock;
    }
    // Zähler: Serverwert plus die noch nicht bestätigten Differenzen dieses Geräts (#93)
    for (const entry of pending) {
      if (entry.status !== 'failed' && entry.patch)
        applyCounters(entity, record, record, entry.patch);
    }
    await table.put(await withNestedPending(db, entity, record));
  }

  /** Nach einem Fehler: offline merken, bei 401 auf die Anmeldung warten, sonst mit wachsendem Abstand erneut. */
  private onError(error: unknown): void {
    if (error instanceof HttpErrorResponse) {
      if (error.status === 0) this.connectivity.markUnreachable();
      else this.connectivity.markReachable();
      // 401 setzt der Interceptor als „Sitzung abgelaufen“; nach erneuter Anmeldung geht es weiter (#42).
      // 403 consent-required führt der Interceptor zur Abfrage (#45).
      if (error.status === 401 || error.status === 403) return;
    }
    this.failedState.set(true);
    const delay = Math.min(RETRY_MAX_MS, RETRY_BASE_MS * 2 ** this.failures);
    this.failures++;
    // Zufallsanteil, damit nicht alle Geräte nach einem Ausfall gleichzeitig wiederkommen.
    const wait = Math.round(delay * (0.5 + this.random() / 2));
    this.retryState.set(wait);
    clearTimeout(this.retryTimer);
    this.retryTimer = setTimeout(() => void this.sync(), wait);
  }

  /**
   * Löst einen Konflikt: `local` schreibt die eigene Fassung erneut (auf Basis des Serverstands), `server` behält
   * den Stand des Servers. Verworfenes und Ablehnungen werden nur quittiert; eine abgelehnte Operation verlässt
   * dabei die Warteschlange, damit spätere Änderungen am selben Objekt wieder durchgehen.
   */
  async resolve(conflictId: string, choice: ConflictChoice = 'server'): Promise<void> {
    const db = await this.store.database();
    const conflict = await db.conflicts.get(conflictId);
    if (!conflict) return;
    if (conflict.op === 'COMMUNITY') return this.resolveCommunity(db, conflict, choice);
    if (choice === 'local' && conflict.local && Object.keys(conflict.local).length > 0) {
      const exists = hasTable(db, conflict.entity)
        ? await db.records(conflict.entity).get(conflict.objectId)
        : undefined;
      await this.store.write({
        entity: conflict.entity,
        id: conflict.objectId,
        op: exists ? 'UPDATE' : 'CREATE',
        patch: conflict.local,
      });
    }
    await db.transaction('rw', db.conflicts, db.outbox, async () => {
      await db.conflicts.delete(conflictId);
      await db.outbox.where('idempotencyKey').equals(conflictId).delete();
    });
  }

  /**
   * Gemeinschaftsoperation (offline angelegtes Gym, #82): `local` sendet sie erneut mit den Feldern der Regel (z. B.
   * „trotzdem anlegen“) und neuem Schlüssel, an ihrer alten Stelle in der Warteschlange. `server` übernimmt das
   * vorhandene Objekt: lokale Verweise zeigen danach darauf, das lokale verschwindet. Nach einer Ablehnung
   * verschwindet es ebenso, mit allen Verweisen.
   */
  private async resolveCommunity(
    db: LocalDb,
    conflict: ConflictEntry,
    choice: ConflictChoice,
  ): Promise<void> {
    const rule = this.communityRules.find((item) => item.entity === conflict.entity);
    const tables = [...(rule?.tables ?? []), conflict.entity]
      .filter((entity) => hasTable(db, entity))
      .map((entity) => db.records(entity));
    await db.transaction('rw', [...tables, db.conflicts, db.outbox], async () => {
      const entry = await db.outbox.where('idempotencyKey').equals(conflict.id).first();
      await db.conflicts.delete(conflict.id);
      if (choice === 'local' && conflict.kind === 'conflict' && entry) {
        await db.outbox.update(entry.seq!, {
          status: 'pending',
          idempotencyKey: crypto.randomUUID(),
          patch: { ...entry.patch, ...rule?.insist },
          attempts: 0,
          lastError: undefined,
        });
        return;
      }
      if (entry) await db.outbox.delete(entry.seq!);
      const serverId =
        conflict.kind === 'conflict' && conflict.server?.['id'] !== undefined
          ? String(conflict.server['id'])
          : null;
      if (serverId === conflict.objectId) return;
      // Abgelehnte Änderung an einem Objekt, das der Server kennt (z. B. Meldung an einem Gym-Gerät, #84): Das Objekt
      // bleibt; den Stand des Servers bringt der nächste Abgleich bzw. das nächste Laden.
      const existing = hasTable(db, conflict.entity)
        ? await db.records(conflict.entity).get(conflict.objectId)
        : undefined;
      if (existing?.version !== undefined) return;
      await rule?.adopt(db, conflict.objectId, serverId);
      if (existing) await db.records(conflict.entity).delete(conflict.objectId);
    });
    if (choice === 'local') void this.sync();
  }

  private async registerBackgroundSync(): Promise<void> {
    try {
      const registration =
        await this.document.defaultView?.navigator.serviceWorker?.getRegistration();
      const sync = (registration as { sync?: { register(tag: string): Promise<void> } } | undefined)
        ?.sync;
      await sync?.register(SYNC_TAG);
    } catch {
      // Ohne Background Sync (Safari, Firefox): beim nächsten Öffnen der App.
    }
  }
}

function hasTable(db: LocalDb, entity: string): boolean {
  return db.tables.some((table) => table.name === entity);
}

/**
 * Eingebettete Objekte (#75) mit noch nicht bestätigten Änderungen behalten im Serverstand ihres Datensatzes den
 * lokalen Stand (z. B. ein korrigierter Satz, während die Einheit neu ankommt). Abgelehnte Änderungen nicht.
 */
async function withNestedPending(
  db: LocalDb,
  entity: string,
  record: LocalRecord,
): Promise<LocalRecord> {
  let result = record;
  for (const [child, nested] of Object.entries(NESTED_ENTITIES)) {
    if (nested.parent !== entity) continue;
    const entries = await db.outbox
      .where('[entity+id]')
      .between([child, Dexie.minKey], [child, Dexie.maxKey])
      .filter((entry) => entry.parentId === record.id && entry.status !== 'failed')
      .sortBy('seq');
    for (const entry of entries) result = applyNested(nested, result, entry) ?? result;
  }
  return result;
}

function pendingFor(db: LocalDb, entity: string, id: string): Promise<OutboxEntry[]> {
  return db.outbox.where('[entity+id]').equals([entity, id]).toArray();
}

/**
 * In Reihenfolge, aber nichts hinter einer abgelehnten oder auf später verschobenen Operation am selben Objekt. Bei
 * versionsgeprüften Objekten geht je Stapel nur die erste Operation; die nächste wartet auf deren Quittung und neue
 * Basis (`held`). Abhängige Entitäten (`ENTITY_DEPENDENCIES`) warten auf alle früheren Operationen der genannten:
 * im selben Stapel auf den nächsten (`held`), sonst bis jene durch sind.
 */
export function sendable(
  entries: OutboxEntry[],
  now: Date,
): { entries: OutboxEntry[]; held: boolean } {
  const blocked = new Set<string>();
  const sent = new Set<string>();
  const result: OutboxEntry[] = [];
  const chosen = new Set<OutboxEntry>();
  let held = false;
  for (const [index, entry] of entries.entries()) {
    const object = `${entry.entity}/${entry.id}`;
    if (entry.status === 'failed') blocked.add(object);
    if (entry.notBefore && Date.parse(entry.notBefore) > now.getTime()) blocked.add(object);
    if (blocked.has(object)) continue;
    const dependencies = ENTITY_DEPENDENCIES[entry.entity];
    if (dependencies) {
      const earlier = entries.slice(0, index).filter((item) => dependencies.includes(item.entity));
      if (earlier.length > 0) {
        if (earlier.some((item) => chosen.has(item))) held = true;
        continue;
      }
    }
    if (VERSION_CHECKED_ENTITIES.has(entry.entity)) {
      if (sent.has(object)) {
        held = true;
        continue;
      }
      sent.add(object);
    }
    result.push(entry);
    chosen.add(entry);
  }
  return { entries: result, held };
}

/**
 * Nach der Quittung einer versionsgeprüften Änderung: Hat der Server sie ohne fremde Änderungen dazwischen
 * angewendet (neue Version = Basis + 1, beim Anlegen 0), beruhen die folgenden Änderungen dieses Geräts genau auf
 * der neuen Version. Sonst behalten sie ihre Basis und der Server führt drei Wege zusammen.
 */
async function rebase(db: LocalDb, entry: OutboxEntry, result: PushResult): Promise<void> {
  if (result.version === undefined || result.version !== (entry.baseVersion ?? -1) + 1) return;
  const following = (await pendingFor(db, entry.entity, entry.id)).filter(
    (item) => item.status === 'pending' && item.baseVersion === entry.baseVersion,
  );
  for (const item of following) await db.outbox.update(item.seq!, { baseVersion: result.version });
}

/** 410 `sync-changes-expired`: Der Stand des Geräts liegt vor der aufbewahrten Änderungsfolge (#125). */
function isExpired(error: unknown): boolean {
  return error instanceof HttpErrorResponse && error.status === 410;
}

function toOperation(entry: OutboxEntry) {
  return {
    idempotencyKey: entry.idempotencyKey,
    entity: entry.entity,
    id: entry.id,
    baseVersion: entry.baseVersion,
    op: entry.op,
    patch: entry.patch,
    fieldClock: entry.fieldClock,
    clientTs: entry.clientTs,
  };
}

function pick(
  patch: Record<string, unknown> | undefined,
  fields: string[],
): Record<string, unknown> {
  return Object.fromEntries(
    Object.entries(patch ?? {}).filter(([field]) => fields.includes(field)),
  );
}
