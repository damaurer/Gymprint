/**
 * Legt das aktuelle CSRF-Token in IndexedDB ab (#42). Der Service Worker kann keine Cookies lesen, braucht das
 * Token aber für schreibende Aufrufe aus Benachrichtigungen (docs/02 §6, #126) und für die Warteschlange.
 */
const DB_NAME = 'gymprint-session';
const STORE = 'csrf';
const KEY = 'token';

function open(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, 1);
    request.onupgradeneeded = () => request.result.createObjectStore(STORE);
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

function run<T>(
  mode: IDBTransactionMode,
  action: (store: IDBObjectStore) => IDBRequest<T>,
): Promise<T> {
  return open().then((db) =>
    new Promise<T>((resolve, reject) => {
      const request = action(db.transaction(STORE, mode).objectStore(STORE));
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    }).finally(() => db.close()),
  );
}

export function storeCsrfToken(token: string): Promise<void> {
  return run('readwrite', (store) => store.put(token, KEY)).then(() => undefined);
}

export function readStoredCsrfToken(): Promise<string | null> {
  return run<string | undefined>(
    'readonly',
    (store) => store.get(KEY) as IDBRequest<string | undefined>,
  ).then((t) => t ?? null);
}

const DATA_DB_KEY = 'dataDb';

/**
 * Name der lokalen Datenbank der angemeldeten Person (#50): Der Service Worker überträgt mit Background Sync die
 * Warteschlange auch, wenn die App geschlossen ist, und muss dafür wissen, welche Datenbank gilt. `null` löscht.
 */
export function storeDataDbName(name: string | null): Promise<void> {
  const change =
    name === null
      ? run('readwrite', (store) => store.delete(DATA_DB_KEY))
      : run('readwrite', (store) => store.put(name, DATA_DB_KEY));
  return change.then(() => undefined);
}

/**
 * Löscht die Daten des Service Workers zur Sitzung (CSRF-Token, Name der lokalen Datenbank), z. B. nach der
 * Kontolöschung (#52). Hält ein anderer Tab die Datenbank offen, wird sie gelöscht, sobald er sie schließt.
 */
export function clearSessionStore(): Promise<void> {
  if (typeof indexedDB === 'undefined') return Promise.resolve();
  return new Promise((resolve) => {
    const request = indexedDB.deleteDatabase(DB_NAME);
    request.onsuccess = () => resolve();
    request.onerror = () => resolve();
    request.onblocked = () => resolve();
  });
}
