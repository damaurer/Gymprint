import AxeBuilder from '@axe-core/playwright';
import {
  type APIRequestContext,
  Browser,
  BrowserContext,
  Page,
  test as base,
  expect,
  request,
} from '@playwright/test';

import { AUTH_FILE } from './paths';

export { expect };

/** Regeln nach WCAG 2.2 AA (TNFA-10). */
const AXE_TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];

/**
 * Prüft die Seite mit axe im hellen und im dunklen Design; jeder Verstoß bricht ab.
 * Bewegung ist reduziert, damit keine Übergänge die Kontrastmessung verfälschen.
 */
export async function expectAccessible(
  page: Page,
  options: { exclude?: string[] } = {},
): Promise<void> {
  for (const colorScheme of ['light', 'dark'] as const) {
    await page.emulateMedia({ colorScheme, reducedMotion: 'reduce' });
    let builder = new AxeBuilder({ page }).withTags(AXE_TAGS);
    for (const selector of options.exclude ?? []) builder = builder.exclude(selector);
    const { violations } = await builder.analyze();
    const summary = violations.map(
      (violation) =>
        `${violation.id} (${violation.impact}): ${violation.nodes.map((node) => node.target.join(' ')).join(', ')}`,
    );
    expect(summary, `axe-Verstöße im Design „${colorScheme}“ auf ${page.url()}`).toEqual([]);
  }
  await page.emulateMedia({ colorScheme: null, reducedMotion: null });
}

/** Zugängliche Namen der Elemente, die nacheinander per Tab den Fokus bekommen. */
export async function focusOrder(page: Page, steps: number): Promise<string[]> {
  const names: string[] = [];
  for (let i = 0; i < steps; i++) {
    await page.keyboard.press('Tab');
    names.push(
      await page.evaluate(() => {
        const element = document.activeElement as HTMLElement | null;
        return (element?.getAttribute('aria-label') ?? element?.textContent ?? '')
          .replace(/\s+/g, ' ')
          .trim();
      }),
    );
  }
  return names;
}

/** Wartet, bis der Service Worker die Seite steuert (Voraussetzung für Offline-Tests). */
export async function waitForServiceWorker(page: Page): Promise<void> {
  await page.evaluate(async () => {
    await navigator.serviceWorker.ready;
    if (!navigator.serviceWorker.controller) {
      await new Promise((resolve) =>
        navigator.serviceWorker.addEventListener('controllerchange', resolve, { once: true }),
      );
    }
  });
}

/** Name der lokalen Datenbank der angemeldeten Person (#49). */
export async function localDatabases(page: Page): Promise<string[]> {
  return page.evaluate(async () =>
    (await indexedDB.databases())
      .map((db) => db.name ?? '')
      .filter((name) => name.startsWith('gymprint-data-')),
  );
}

/** Folge-Nummer des letzten Abgleichs aus der lokalen Datenbank, `null` vor der Erstbefüllung. */
export async function syncedSeq(page: Page): Promise<number | null> {
  const [name] = await localDatabases(page);
  if (!name) return null;
  return page.evaluate(
    (dbName) =>
      new Promise<number | null>((resolve, reject) => {
        const request = indexedDB.open(dbName);
        request.onerror = () => reject(request.error);
        request.onsuccess = () => {
          const db = request.result;
          if (!db.objectStoreNames.contains('syncState')) {
            db.close();
            return resolve(null);
          }
          const get = db.transaction('syncState').objectStore('syncState').get('changes');
          get.onsuccess = () => {
            db.close();
            resolve((get.result as { seq: number } | undefined)?.seq ?? null);
          };
        };
      }),
    name,
  );
}

/**
 * Ein Datensatz aus der lokalen Datenbank (`table` = Entität), `null` ohne ihn. Lokale Änderungen schreibt die App
 * asynchron; vor einem Neuladen damit warten, bis die letzte Änderung gespeichert ist.
 */
export async function localRecord(
  page: Page,
  table: string,
  id: string,
): Promise<Record<string, unknown> | null> {
  const [name] = await localDatabases(page);
  if (!name) return null;
  return page.evaluate(
    ({ dbName, store, key }) =>
      new Promise<Record<string, unknown> | null>((resolve, reject) => {
        const request = indexedDB.open(dbName);
        request.onerror = () => reject(request.error);
        request.onsuccess = () => {
          const db = request.result;
          if (!db.objectStoreNames.contains(store)) {
            db.close();
            return resolve(null);
          }
          const get = db.transaction(store).objectStore(store).get(key);
          get.onsuccess = () => {
            db.close();
            resolve((get.result as Record<string, unknown> | undefined) ?? null);
          };
        };
      }),
    { dbName: name, store: table, key: id },
  );
}

/** Angemeldet als `sportler1`: `test.use(signedIn)` in einem `describe`. */
export const signedIn = { storageState: AUTH_FILE };

/** Zweites Gerät desselben Sportlers: eigener Browserkontext mit gespeicherter Anmeldung. */
export async function secondDevice(
  browser: Browser,
  storageState = AUTH_FILE,
): Promise<BrowserContext> {
  return browser.newContext({ storageState });
}

interface Fixtures {
  /** Nach jedem Test die zuletzt besuchte Seite mit axe prüfen; abschalten nur mit Begründung. */
  a11yAfterEach: boolean;
  checkA11yAfterEach: void;
  /** Jeder Test bricht bei einem Verstoß gegen die Content Security Policy der App ab (#123, TNFA-04). */
  checkCspViolations: void;
}

/** Meldungen der Browser über blockierte Inhalte (Chromium und WebKit „Refused to …“, Firefox „Content-Security-Policy:“). */
const CSP_MESSAGE = /Content[- ]Security[- ]Policy/i;

/**
 * `test` für alle E2E-Tests. Hilfen: `context.setOffline()` für Offline, `secondDevice()` für ein
 * zweites Gerät, `page.clock` für die Uhrzeit, `test.use(signedIn)` für einen angemeldeten Sportler.
 */
export const test = base.extend<Fixtures>({
  a11yAfterEach: [true, { option: true }],
  checkA11yAfterEach: [
    async ({ page, a11yAfterEach }, use, testInfo) => {
      await use();
      // Nur Seiten der App, nicht z. B. die Anmeldeseite von Keycloak
      const appOrigin = new URL(testInfo.project.use.baseURL ?? 'http://localhost').origin;
      const onApp = page.url().startsWith(appOrigin);
      if (a11yAfterEach && testInfo.status === testInfo.expectedStatus && onApp) {
        await expectAccessible(page);
      }
    },
    { auto: true },
  ],
  checkCspViolations: [
    async ({ page }, use, testInfo) => {
      const appOrigin = new URL(testInfo.project.use.baseURL ?? 'http://localhost').origin;
      const violations: string[] = [];
      // Ereignis securitypolicyviolation auf jeder Seite der App, auch nach Navigationen
      await page.addInitScript(() => {
        document.addEventListener('securitypolicyviolation', (event) =>
          console.error(
            `Content-Security-Policy-Verstoß: ${event.effectiveDirective} ${event.blockedURI}`,
          ),
        );
      });
      page.on('console', (message) => {
        const source = message.location().url || page.url();
        if (CSP_MESSAGE.test(message.text()) && source.startsWith(appOrigin)) {
          violations.push(message.text());
        }
      });
      await use();
      expect(violations, `CSP-Verstöße auf ${page.url()}`).toEqual([]);
    },
    { auto: true },
  ],
});

/**
 * Keycloak aus compose.yaml; die Verwaltung (admin/admin) gibt es nur lokal und in der CI. Gegen staging (Abnahme,
 * ADR 0101) kommen Adresse und Verwaltungskonto aus der Umgebung.
 */
const KEYCLOAK_URL = process.env['E2E_KEYCLOAK_URL'] ?? 'http://localhost:9080';
const KEYCLOAK_ADMIN = process.env['E2E_KEYCLOAK_ADMIN'] ?? 'admin';
const KEYCLOAK_ADMIN_PASSWORD = process.env['E2E_KEYCLOAK_ADMIN_PASSWORD'] ?? 'admin';

/** Zugriff auf die Admin-API des Realms gymprint mit dem lokalen Verwaltungskonto. */
export async function keycloakAdmin(): Promise<{ api: APIRequestContext; users: string }> {
  const login = await request.newContext({ baseURL: KEYCLOAK_URL });
  const token = await login.post('/realms/master/protocol/openid-connect/token', {
    form: {
      grant_type: 'password',
      client_id: 'admin-cli',
      username: KEYCLOAK_ADMIN,
      password: KEYCLOAK_ADMIN_PASSWORD,
    },
  });
  expect(token.ok()).toBe(true);
  const { access_token } = (await token.json()) as { access_token: string };
  await login.dispose();
  const api = await request.newContext({
    baseURL: KEYCLOAK_URL,
    extraHTTPHeaders: { Authorization: `Bearer ${access_token}` },
  });
  return { api, users: '/admin/realms/gymprint/users' };
}

/**
 * Legt ein Wegwerfkonto im Realm an und meldet es in einem eigenen Browserkontext an (mit Einwilligung). Für Tests,
 * die eine zweite Person brauchen, ohne `sportler2` mit `auth.e2e.ts` (meldet überall ab) zu teilen.
 */
export async function signInOtherPerson(
  browser: Browser,
): Promise<{ context: BrowserContext; page: Page }> {
  const { api, users } = await keycloakAdmin();
  const username = `person-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`;
  const password = 'Andere-Person-2026!';
  const created = await api.post(users, {
    data: {
      username,
      email: `${username}@example.org`,
      firstName: 'Alex',
      lastName: 'Andere',
      enabled: true,
      emailVerified: true,
      credentials: [{ type: 'password', value: password, temporary: false }],
    },
  });
  expect(created.status()).toBe(201);
  await api.dispose();

  // Ohne die gespeicherte Anmeldung von sportler1 aus `test.use(signedIn)`
  const context = await browser.newContext({ storageState: { cookies: [], origins: [] } });
  const page = await context.newPage();
  await page.goto('/oauth2/authorization/keycloak');
  await page.locator('#username').fill(username);
  await page.locator('#password').fill(password);
  await page.locator('#kc-login').click();
  await page.waitForURL((url) => url.pathname === '/consent');
  await page.getByRole('checkbox', { name: /Datenschutzhinweise gelesen/ }).check();
  await page.getByRole('button', { name: /Bestätigen & fortfahren/ }).click();
  // Die erste Bestätigung führt ins Erstgespräch (#112)
  await page.waitForURL((url) => url.pathname === '/onboarding');
  await forgetDevice(page);
  return { context, page };
}

/**
 * Entfernt die Gerätekennung (`DEVICE_ID_KEY`) aus dem Browser, bevor ein Test den Zustand als Anmeldung für weitere
 * Kontexte übernimmt. Das Dashboard (#76) legt sie schon beim ersten Besuch an; sonst wären alle so geöffneten
 * „Geräte“ dasselbe Gerät (FA-WORK-11).
 */
export async function forgetDevice(page: Page): Promise<void> {
  await page.evaluate(() => localStorage.removeItem('gp.deviceId'));
}
