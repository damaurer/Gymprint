import { Dexie, type Table } from 'dexie';

import { LOCAL_MIGRATIONS, type LocalMigration } from './local-schema';

/**
 * Art der Operation wie im Sync-Protokoll (`SyncOperationType`, #48). `COMMUNITY` ist eine Gemeinschaftsoperation auf
 * gemeinsamen Daten (Gyms, ADR 0053): angelegt wird mit der ID vom Gerät, der Server wendet sie in Eingangsreihenfolge an.
 */
export type OutboxOp = 'CREATE' | 'UPDATE' | 'DELETE' | 'COMMUNITY';

/**
 * `pending`: wartet auf Übertragung · `sending`: liegt beim Server, Antwort offen ·
 * `failed`: vom Server abgelehnt, wartet auf Klärung (#50).
 */
export type OutboxStatus = 'pending' | 'sending' | 'failed';

/** Eine Operation der Warteschlange; die Felder ab `idempotencyKey` gehen unverändert an `POST /api/sync/push`. */
export interface OutboxEntry {
  /** Reihenfolge; vergibt IndexedDB. */
  seq?: number;
  idempotencyKey: string;
  entity: string;
  id: string;
  baseVersion?: number;
  op: OutboxOp;
  patch?: Record<string, unknown>;
  fieldClock?: Record<string, string>;
  clientTs: string;
  status: OutboxStatus;
  attempts: number;
  /** Fehlerschlüssel der letzten Ablehnung (`errorKey`), nie Inhalte. */
  lastError?: string;
  /**
   * Nur lokal, geht nicht an den Server: Datensatz, in dem ein eingebettetes Objekt steckt (`NESTED_ENTITIES`, z. B.
   * die Einheit eines Satzes).
   */
  parentId?: string;
  /**
   * Nur lokal: frühestens dann erneut senden (ISO 8601). Gesetzt nach einer Ablehnung aus `RETRY_LATER_ERRORS`; bis
   * dahin warten auch spätere Operationen am selben Objekt und abhängige (`ENTITY_DEPENDENCIES`).
   */
  notBefore?: string;
}

/**
 * Ablehnungen, nach denen eine Operation nicht verworfen, sondern später mit neuem Idempotenzschlüssel erneut
 * gesendet wird (#82): Der Server speichert das Ergebnis unter dem Schlüssel, derselbe Schlüssel bliebe abgelehnt.
 * Wert: Zeitpunkt des nächsten Versuchs. Tageslimit der Gym-Pflege bis Mitternacht UTC (wie `Retry-After`),
 * Ausschluss nach einem Tag (er kann ablaufen), Reaktionen über der Grenze je Stunde nach zehn Minuten.
 */
export const RETRY_LATER_ERRORS: Readonly<Record<string, (now: Date) => Date>> = {
  'error.gym.dailyLimit': (now) =>
    new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() + 1)),
  'error.gym.banned': (now) => new Date(now.getTime() + 24 * 60 * 60_000),
  // Reaktionen je Stunde (#119): in zehn Minuten erneut, die Grenze ist ein gleitendes Fenster
  'error.rival.reactionLimit': (now) => new Date(now.getTime() + 10 * 60_000),
};

/**
 * Operationen dieser Entitäten warten, solange eine frühere Operation einer genannten Entität noch nicht quittiert ist
 * oder an ihr ein Konflikt offen ist (#82): Festes Gym und Favoriten können auf ein offline angelegtes Gym zeigen, das
 * der Server erst kennt, wenn dessen Anlegen durch ist; sonst lehnte er den Verweis ab. Ebenso Gerätedatensätze und
 * Gym-Geräte (#84).
 */
export const ENTITY_DEPENDENCIES: Readonly<Record<string, readonly string[]>> = {
  'gym-preference': ['gym'],
  // Gerätedatensätze können offline angelegte eigene Übungen nennen, Gym-Geräte offline angelegte Gyms und
  // Datensätze (#84, ADR 0057)
  'equipment-model': ['exercise'],
  'gym-equipment': ['gym', 'equipment-model'],
  // Anpassungen je Gym nennen Gym, Gerät und vielleicht eine offline angelegte eigene Übung (#85, ADR 0058)
  'gym-exercise-override': ['gym', 'gym-equipment', 'exercise'],
  // Rückgängig gilt in Eingangsreihenfolge nach den Änderungen davor (#88, ADR 0061)
  'gym-change': ['gym', 'gym-equipment', 'gym-exercise-override'],
  // Links auf ein offline angelegtes Homegym (#89, ADR 0062)
  'gym-share': ['gym'],
};

/**
 * Objekt, das lokal keine eigene Tabelle hat, sondern in einem Feld eines anderen Datensatzes steckt (#75): Sätze
 * einer abgeschlossenen Einheit stehen in `workout-session.exercises[].sets[]`, auf dem Server sind sie eigene
 * Objekte (`logged-set`) mit „neuester gewinnt“ je Feld.
 */
export interface NestedEntity {
  /** Tabelle des umgebenden Datensatzes. */
  readonly parent: string;
  /** Feld des Datensatzes mit den Gruppen (z. B. `exercises`), darin `children` mit den Objekten (z. B. `sets`). */
  readonly groups: string;
  readonly children: string;
  /** Feld der Operation, das beim Anlegen die Gruppe nennt (z. B. `sessionExerciseId`); wird nicht gespeichert. */
  readonly groupKey: string;
  /**
   * Feld mit der Reihenfolge in der Gruppe (z. B. `position`). Beim Anlegen ohne dieses Feld vergibt der Server die
   * Stelle nach dem letzten; lokal kommt das Objekt ebenso ans Ende, sobald die Gruppe Positionen trägt.
   */
  readonly order?: string;
  /**
   * Vom Server berechnete Felder des Datensatzes, die eine lokale Änderung veraltet; sie fallen weg, bis der Server
   * neu gerechnet hat (z. B. Kennzahlen und Bestleistungen der Einheit).
   */
  readonly derived: readonly string[];
}

export const NESTED_ENTITIES: Readonly<Record<string, NestedEntity>> = {
  'logged-set': {
    parent: 'workout-session',
    groups: 'exercises',
    children: 'sets',
    groupKey: 'sessionExerciseId',
    order: 'position',
    derived: [
      'durationSeconds',
      'activeSeconds',
      'pauseSeconds',
      'setCount',
      'volumeKg',
      'workSeconds',
      'distanceMeters',
      'planFulfillmentPercent',
      'personalRecordCount',
      'personalRecords',
    ],
  },
};

type Group = Record<string, unknown> & { id?: unknown };

/** Gruppe des eingebetteten Objekts `childId` bzw. beim Anlegen die genannte Gruppe; `null`, wenn es sie nicht gibt. */
export function nestedGroup(
  nested: NestedEntity,
  record: LocalRecord,
  childId: string,
  groupId?: unknown,
): Group | null {
  const groups = record[nested.groups];
  if (!Array.isArray(groups)) return null;
  for (const group of groups as Group[]) {
    if (groupId !== undefined) {
      if (group.id === groupId) return group;
      continue;
    }
    const children = group[nested.children];
    if (Array.isArray(children) && children.some((child: Group) => child.id === childId))
      return group;
  }
  return null;
}

/**
 * Wendet eine Operation auf ein eingebettetes Objekt an: Anlegen hängt es an die genannte Gruppe an (ohne
 * `groupKey`), Ändern übernimmt die Felder, Löschen entfernt es. Abgeleitete Felder fallen weg. Liefert `null`, wenn
 * die Gruppe bzw. das Objekt fehlt (beim Anlegen: schon da).
 */
export function applyNested(
  nested: NestedEntity,
  record: LocalRecord,
  entry: Pick<OutboxEntry, 'id' | 'op' | 'patch'>,
): LocalRecord | null {
  const patch = { ...entry.patch };
  const create = entry.op === 'CREATE';
  if (create && nestedGroup(nested, record, entry.id)) return null;
  const target = create
    ? nestedGroup(nested, record, entry.id, patch[nested.groupKey])
    : nestedGroup(nested, record, entry.id);
  if (!target) return null;
  delete patch[nested.groupKey];
  const groups = (record[nested.groups] as Group[]).map((group) => {
    if (group !== target) return group;
    const children = (
      Array.isArray(group[nested.children]) ? group[nested.children] : []
    ) as Group[];
    const changed =
      entry.op === 'CREATE'
        ? [...children, { ...patch, ...appended(nested, children, patch), id: entry.id }]
        : entry.op === 'DELETE'
          ? children.filter((child) => child.id !== entry.id)
          : children.map((child) => (child.id === entry.id ? { ...child, ...patch } : child));
    return { ...group, [nested.children]: changed };
  });
  const result: LocalRecord = { ...record, [nested.groups]: groups };
  for (const field of nested.derived) delete result[field];
  return result;
}

/** Lokale Stelle eines neuen Objekts ohne eigene Reihenfolge: nach dem letzten der Gruppe (wie der Server). */
function appended(
  nested: NestedEntity,
  children: readonly Group[],
  patch: Record<string, unknown>,
): Record<string, number> {
  const order = nested.order;
  if (!order || typeof patch[order] === 'number') return {};
  const positions = children
    .map((child) => child[order])
    .filter((value): value is number => typeof value === 'number' && Number.isFinite(value));
  return positions.length === 0 ? {} : { [order]: Math.max(...positions) + 1 };
}

/**
 * Entitäten mit Versionsprüfung auf dem Server (`ConflictRule.VERSION_CHECK`, Pläne #58, später Programme). Ihre
 * Änderungen beruhen auf einer `baseVersion`; damit ein Gerät nicht mit sich selbst in Konflikt gerät, fasst
 * `LocalStore` noch nicht gesendete Änderungen am selben Objekt zusammen und `SyncService` sendet je Objekt nur eine
 * Operation pro Stapel und setzt die Basis der nächsten nach der Quittung nach (ADR 0033).
 */
export const VERSION_CHECKED_ENTITIES: ReadonlySet<string> = new Set(['plan']);

/**
 * Entitäten, deren noch nie gesendete Änderungen `LocalStore` zu einer Operation zusammenfasst: alle mit
 * Versionsprüfung und das aktive Training (#65), das bei jedem Tippen seinen ganzen Stand schreibt. Für „neuester
 * gewinnt“ je Feld ist das gleichwertig (spätere Feld-Uhren gewinnen ohnehin), hält die Warteschlange aber kurz.
 */
export const COALESCED_ENTITIES: ReadonlySet<string> = new Set([
  ...VERSION_CHECKED_ENTITIES,
  'active-workout',
]);

/**
 * Zähler (#93, `ConflictRule.COUNTER`, ADR 0066): Je Entität Patch-Feld mit einer Differenz → Feld im Datensatz. An den
 * Server geht nur die Differenz, er addiert; lokal steht der Wert. Übernimmt das Gerät einen Serverstand, rechnet es
 * die noch nicht bestätigten Differenzen dazu (`SyncService.applyServer`). So gehen gleichzeitige Einträge auf zwei Geräten
 * nicht verloren (Wasser).
 */
export const COUNTER_FIELDS: Readonly<Record<string, Readonly<Record<string, string>>>> = {
  'nutrition-day': { waterDeltaMl: 'waterMl' },
};

/** Wendet die Differenzen eines Patches auf `record` an und entfernt die Differenzfelder daraus. */
export function applyCounters(
  entity: string,
  record: Record<string, unknown>,
  base: Readonly<Record<string, unknown>> | undefined,
  patch: Readonly<Record<string, unknown>>,
): void {
  const counters = COUNTER_FIELDS[entity];
  if (!counters) return;
  for (const [delta, target] of Object.entries(counters)) {
    if (!(delta in patch)) continue;
    delete record[delta];
    const before = typeof base?.[target] === 'number' ? (base[target] as number) : 0;
    const change = typeof patch[delta] === 'number' ? (patch[delta] as number) : 0;
    record[target] = Math.max(0, before + change);
  }
}

/** Ein Fachobjekt in seiner Tabelle: Felder flach, dazu Version und Feld-Uhren für die Konfliktregeln. */
export interface LocalRecord {
  id: string;
  /** Serverversion, auf der der lokale Stand beruht; fehlt, solange das Objekt nur lokal existiert. */
  version?: number;
  /** Änderungszeitpunkt je Feld auf diesem Gerät (ISO 8601). */
  fieldClock: Record<string, string>;
  [field: string]: unknown;
}

/** Stand der Änderungsfolge (`GET /api/sync/changes`). */
export interface SyncStateEntry {
  key: string;
  seq: number;
  at: string;
}

/** Gelesene fremde oder öffentliche Daten mit Ablauf (z. B. Übungskatalog, Profil eines Kontrahenten). */
export interface ReadCacheEntry {
  key: string;
  value: unknown;
  /** Millisekunden seit 1970. */
  expiresAt: number;
}

/**
 * Was der Abgleich der Person zeigen muss (#50): `conflict` (Versionsprüfung, zwei Fassungen zur Wahl),
 * `discarded` (Objekt auf dem Server gelöscht oder Felder älter als dort) und `rejected` (abgelehnt).
 */
export type ConflictKind = 'conflict' | 'discarded' | 'rejected';

export interface ConflictEntry {
  /** Idempotenzschlüssel der betroffenen Operation. */
  id: string;
  kind: ConflictKind;
  entity: string;
  objectId: string;
  op: OutboxOp;
  /** Geänderte Felder dieses Geräts. */
  local?: Record<string, unknown>;
  /** Stand auf dem Server (bei Konflikt); fehlt, wenn das Objekt gelöscht ist. */
  server?: Record<string, unknown>;
  /** Felder, die der Server wegen eines jüngeren Stands nicht übernommen hat. */
  discardedFields?: string[];
  errorKey?: string;
  at: string;
}

export interface MetaEntry {
  key: string;
  value: unknown;
}

/** Zugang zu IndexedDB; in Tests `fake-indexeddb`. */
export interface IndexedDbDependencies {
  indexedDB: IDBFactory;
  IDBKeyRange: typeof IDBKeyRange;
}

/** Lokale Datenbank einer Person (#49). */
export class LocalDb extends Dexie {
  declare outbox: Table<OutboxEntry, number>;
  declare syncState: Table<SyncStateEntry, string>;
  declare readCache: Table<ReadCacheEntry, string>;
  declare meta: Table<MetaEntry, string>;
  declare conflicts: Table<ConflictEntry, string>;

  constructor(
    name: string,
    dependencies: IndexedDbDependencies,
    migrations: readonly LocalMigration[] = LOCAL_MIGRATIONS,
  ) {
    // Kein automatisches Öffnen bei erstem Zugriff außerhalb von open(): Fehler sollen an einer Stelle auflaufen.
    super(name, { ...dependencies, autoOpen: false });
    for (const migration of declaredVersions(migrations)) {
      const version = this.version(migration.version).stores(migration.stores);
      if (migration.upgrade) version.upgrade(migration.upgrade);
    }
  }

  /** Tabelle einer Fachentität (Name wie `SyncHandler.entity()`). */
  records(entity: string): Table<LocalRecord, string> {
    return this.table(entity);
  }
}

/**
 * Fasst die Migrationen für Dexie zusammen (#278, ADR 0114): Jede Versionsangabe kostet beim Öffnen Rechenzeit (Dexie
 * zerlegt das Schema jeder Version neu, bei 24 Versionen rund ein Drittel des Öffnens bei gedrosselter CPU). Dexie
 * vergleicht beim Upgrade das vorhandene Schema mit dem erklärten, Zwischenstände braucht es nur vor einem `upgrade`.
 * Erklärt werden deshalb nur Versionen mit `upgrade` und die letzte, jeweils mit dem bis dahin aufgelaufenen Schema
 * (gelöschte Tabellen bleiben als `null` stehen).
 */
export function declaredVersions(migrations: readonly LocalMigration[]): LocalMigration[] {
  const declared: LocalMigration[] = [];
  const cumulative: Record<string, string | null> = {};
  migrations.forEach((migration, index) => {
    Object.assign(cumulative, migration.stores);
    if (migration.upgrade || index === migrations.length - 1) {
      declared.push({ ...migration, stores: { ...cumulative } });
    }
  });
  return declared;
}

/** Präfix aller Datenbanken mit Daten einer Person. */
export const LOCAL_DB_PREFIX = 'gymprint-data-';

/**
 * Name der Datenbank einer Person: Hash der Profil-ID, die 1:1 am Keycloak-Subject hängt (#43). Der Hash hält
 * die ID aus Werkzeugen wie den DevTools heraus und ist kurz genug für jeden Browser.
 */
export async function localDbName(profileId: string): Promise<string> {
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(profileId));
  const hex = Array.from(new Uint8Array(digest).slice(0, 16), (byte) =>
    byte.toString(16).padStart(2, '0'),
  ).join('');
  return LOCAL_DB_PREFIX + hex;
}
