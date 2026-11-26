import { Dexie, type Table } from 'dexie';

import { LOCAL_MIGRATIONS, type LocalMigration } from './local-schema';

/** Art der Operation wie im Sync-Protokoll (`SyncOperationType`, #48). */
export type OutboxOp = 'CREATE' | 'UPDATE' | 'DELETE';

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
    for (const migration of migrations) {
      const version = this.version(migration.version).stores(migration.stores);
      if (migration.upgrade) version.upgrade(migration.upgrade);
    }
  }

  /** Tabelle einer Fachentität (Name wie `SyncHandler.entity()`). */
  records(entity: string): Table<LocalRecord, string> {
    return this.table(entity);
  }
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
