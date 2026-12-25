import {
  type Browser,
  type BrowserContext,
  type Locator,
  type Page,
  type TestInfo,
  request,
} from '@playwright/test';

import { expect, test as base, signInOtherPerson } from '../fixtures';

export { expect };

/**
 * Gemeinsame Schritte der Abnahme-Suite (#128). Jede Datei `ak-NN.spec.ts` stellt ein Abnahmekriterium aus docs/01 §9
 * als durchgehenden Ablauf aus Sicht der Person nach; jede Prüfung hängt mit `nachweis()` eine Zeile an den Bericht,
 * die docs/abnahme.md übernimmt.
 */

/** `aufzeichnung`: KI-Antworten aus `aufzeichnungen/`; `anbieter`: echter Anbieter der Umgebung (`abnahme-ki`). */
export type KiModus = 'aufzeichnung' | 'anbieter';

export interface AbnahmeOptions {
  kiModus: KiModus;
}

export const test = base.extend<AbnahmeOptions>({
  kiModus: ['aufzeichnung', { option: true }],
});

/** Mailpit der Umgebung (lokal aus compose.yaml, auf staging das Test-Postfach). */
const MAILPIT_URL = process.env['E2E_MAILPIT_URL'] ?? 'http://localhost:8025';

/** Hält eine geprüfte Aussage im Bericht fest (Annotation `nachweis`). */
export function nachweis(info: TestInfo, aussage: string): void {
  info.annotations.push({ type: 'nachweis', description: aussage });
}

/** Geräteoptionen des Projekts für weitere Kontexte derselben oder einer anderen Person. */
export function geraet(info: TestInfo) {
  const { viewport, userAgent, deviceScaleFactor, isMobile, hasTouch, locale, timezoneId } =
    info.project.use;
  return {
    viewport,
    userAgent,
    deviceScaleFactor,
    isMobile,
    hasTouch,
    locale,
    timezoneId,
    baseURL: info.project.use.baseURL,
    // Weitere Geräte zeichnen ebenfalls auf (Nachweis)
    ...(process.env['E2E_VIDEO'] === 'off'
      ? {}
      : { recordVideo: { dir: info.outputPath('videos') } }),
  };
}

/**
 * Neue Person (Wegwerfkonto im Realm, angemeldet, Datenschutzhinweise bestätigt) auf einem Gerät des Projekts. Jede
 * Abnahme nutzt eigene Personen, damit die Abläufe unabhängig und parallel laufen.
 */
export async function neuePerson(
  browser: Browser,
  info: TestInfo,
): Promise<{ context: BrowserContext; page: Page }> {
  const other = await signInOtherPerson(browser);
  const storageState = await other.context.storageState();
  await other.context.close();
  const context = await browser.newContext({ ...geraet(info), storageState });
  return { context, page: await context.newPage() };
}

/** XSRF-Token der Sitzung für Aufrufe aus der Seite (wie die App). */
export async function api<T = unknown>(
  page: Page,
  method: string,
  path: string,
  body?: unknown,
): Promise<{ status: number; json: T }> {
  return page.evaluate(
    async ({ method, path, body }) => {
      const token = decodeURIComponent(
        document.cookie
          .split('; ')
          .find((part) => part.startsWith('XSRF-TOKEN='))
          ?.split('=')[1] ?? '',
      );
      const response = await fetch(path, {
        method,
        headers: { 'Content-Type': 'application/json', 'X-XSRF-TOKEN': token },
        body: body === undefined ? undefined : JSON.stringify(body),
      });
      const text = await response.text();
      return { status: response.status, json: (text ? JSON.parse(text) : null) as T };
    },
    { method, path, body },
  );
}

/** Bibliothek spiegeln (Voraussetzung für Planung und Offline). */
export async function bibliothekLaden(page: Page): Promise<void> {
  await page.goto('/exercises');
  await expect(page.getByTestId('exercise-count')).toHaveText(/\d\.\d{3} Übungen/, {
    timeout: 60_000,
  });
}

/** Legt über die Oberfläche einen Plan mit den ersten Treffern der Suchbegriffe an; liefert den Namen. */
export async function planAnlegen(
  page: Page,
  suchbegriffe: string[],
  name?: string,
): Promise<string> {
  const planName = name ?? `Abnahme ${Date.now().toString(36)}`;
  await page.goto('/plans/new');
  await page.getByTestId('plan-name').fill(planName);
  await page.getByTestId('plan-next').click();
  await expect(page).toHaveURL(/\/plans\/[0-9a-f-]{36}$/);
  await page.getByTestId('plan-add-exercise').click();
  const sheet = page.getByRole('dialog', { name: 'Übung hinzufügen' });
  for (const begriff of suchbegriffe) {
    await sheet.getByRole('searchbox', { name: 'Übungen suchen' }).fill(begriff);
    const erster = sheet.getByTestId('picker-list').getByTestId('picker-row').first();
    await expect(erster).toContainText(begriff);
    await erster.click();
  }
  await sheet.getByTestId('picker-done').click();
  await expect(sheet).toBeHidden();
  await page.getByTestId('plan-save').click();
  await expect(page).toHaveURL(/\/plans$/);
  return planName;
}

/** Startet den Plan aus der Planliste. */
export async function trainingStarten(page: Page, plan: string): Promise<void> {
  await page.goto('/plans');
  await page
    .getByTestId('plan-list')
    .getByRole('link', { name: `${plan} starten` })
    .click();
  await expect(page).toHaveURL(/\/workout$/);
  await expect(page.getByRole('heading', { level: 1, name: plan })).toBeVisible();
}

/** Schiebt eine offene Pause zur Leiste zu, damit die Übungen darüber frei liegen. */
export async function pauseZuschieben(page: Page): Promise<void> {
  if (await page.getByTestId('rest-countdown').isVisible())
    await page.getByTestId('rest-toggle').click();
}

/** Erfasst alle Sätze planmäßig mit je einem Tippen; liefert die Zahl der Sätze. */
export async function alleSaetzeErfassen(page: Page): Promise<number> {
  const fortschritt = page.getByRole('progressbar', { name: 'Fortschritt' });
  const gesamt = Number(
    /von (\d+) Sätzen/.exec((await fortschritt.getAttribute('aria-valuetext')) ?? '')?.[1],
  );
  const satz = page.getByTestId('complete-set');
  const weiter = page.getByRole('button', { name: 'Zur nächsten offenen Übung' });
  for (let i = 0; i < gesamt; i++) {
    // Nach dem letzten Satz einer Übung springt die App erst mit dem Pausenende weiter; mit fester Uhr (AK 21)
    // öffnet der Ablauf die nächste offene Übung selbst, wie es die Person auch tun würde
    if (
      !(await satz
        .waitFor({ state: 'visible', timeout: 3_000 })
        .then(() => true)
        .catch(() => false))
    ) {
      await pauseZuschieben(page);
      if (await weiter.isVisible()) await weiter.click();
      else await naechsteOffeneUebung(page).click();
    }
    await satz.click();
    await expect(fortschritt).toHaveAttribute('aria-valuetext', `${i + 1} von ${gesamt} Sätzen`);
  }
  return gesamt;
}

/** Kopf der ersten zugeklappten Übung, die noch offene Sätze hat. */
function naechsteOffeneUebung(page: Page): Locator {
  return page
    .getByRole('listitem')
    .getByRole('heading', { level: 2 })
    .getByRole('button', { expanded: false })
    .filter({ hasText: /(\d+) von (?!\1\b)\d+ Sätzen/ })
    .first();
}

/** Beendet das Training und speichert; liefert die ID der Einheit. */
export async function trainingBeenden(page: Page): Promise<string> {
  await page.getByTestId('finish').click();
  await page
    .getByRole('dialog', { name: 'Training beenden?' })
    .getByRole('button', { name: 'Training speichern' })
    .click();
  await expect(page).toHaveURL(/\/result\/[0-9a-f-]{36}$/);
  return page.url().split('/').at(-1) ?? '';
}

/** Wartet, bis die Warteschlange der lokalen Datenbank leer ist. */
export async function abgeglichen(page: Page): Promise<void> {
  await expect
    .poll(
      () =>
        page.evaluate(async () => {
          let count = 0;
          for (const { name } of await indexedDB.databases()) {
            if (!name?.startsWith('gymprint-data-')) continue;
            const db = await new Promise<IDBDatabase>((resolve, reject) => {
              const open = indexedDB.open(name);
              open.onsuccess = () => resolve(open.result);
              open.onerror = () => reject(open.error);
            });
            if (db.objectStoreNames.contains('outbox'))
              count += await new Promise<number>((resolve, reject) => {
                const all = db.transaction('outbox').objectStore('outbox').count();
                all.onsuccess = () => resolve(all.result);
                all.onerror = () => reject(all.error);
              });
            db.close();
          }
          return count;
        }),
      { timeout: 30_000 },
    )
    .toBe(0);
}

/** Zweites Gerät derselben Person (eigener Browserkontext mit der Anmeldung des ersten). */
export async function zweitesGeraet(
  erstes: BrowserContext,
  info: TestInfo,
): Promise<{ context: BrowserContext; page: Page }> {
  const state = await erstes.storageState();
  // Jedes Gerät hat eine eigene Gerätekennung (FA-WORK-11)
  const origins = state.origins.map((origin) => ({
    ...origin,
    localStorage: origin.localStorage.filter((entry) => entry.name !== 'gp.deviceId'),
  }));
  const browser = erstes.browser();
  if (!browser) throw new Error('kein Browser');
  const context = await browser.newContext({
    ...geraet(info),
    storageState: { cookies: state.cookies, origins },
  });
  return { context, page: await context.newPage() };
}

/** Letzte E-Mail an `to` aus Mailpit (wartet bis zu 30 s). */
export async function letzteMail(
  to: string,
): Promise<{ subject: string; text: string; html: string }> {
  const mailpit = await request.newContext({ baseURL: MAILPIT_URL });
  try {
    let id = '';
    await expect
      .poll(
        async () => {
          const search = await mailpit.get('/api/v1/search', { params: { query: `to:"${to}"` } });
          const body = (await search.json()) as { messages: { ID: string }[] };
          id = body.messages[0]?.ID ?? '';
          return id;
        },
        { timeout: 30_000 },
      )
      .not.toBe('');
    const message = (await (await mailpit.get(`/api/v1/message/${id}`)).json()) as {
      Subject: string;
      Text: string;
      HTML: string;
    };
    return { subject: message.Subject, text: message.Text, html: message.HTML };
  } finally {
    await mailpit.dispose();
  }
}

/** Erster Link in einer E-Mail, dessen Adresse `teil` enthält. */
export function linkAus(mail: { text: string; html: string }, teil: string): string {
  const links = [...`${mail.html} ${mail.text}`.matchAll(/https?:\/\/[^\s"'<>]+/g)].map((match) =>
    match[0].replaceAll('&amp;', '&'),
  );
  const link = links.find((url) => url.includes(teil));
  if (!link) throw new Error(`kein Link mit ${teil}`);
  return link;
}

/** Simulierter Standort wie in gym-detection.e2e.ts (ohne Browserfreigabe, zählt die Abfragen). */
export type Geo = { latitude: number; longitude: number; accuracy: number } | 'denied';

/** Ersetzt die Geolocation-API; `setGeo` ändert den Standort, `geoCalls` zählt die Abfragen seit dem Laden. */
export async function simulateLocation(page: Page, geo: Geo): Promise<void> {
  await page.addInitScript((initial) => {
    const state = window as unknown as { __gpGeo: unknown; __gpGeoCalls: number };
    state.__gpGeo ??= initial;
    state.__gpGeoCalls = 0;
    const geolocation = {
      getCurrentPosition(success: PositionCallback, failure?: PositionErrorCallback | null) {
        state.__gpGeoCalls += 1;
        const value = state.__gpGeo as Geo;
        setTimeout(() => {
          if (value === 'denied')
            failure?.({
              code: 1,
              message: 'denied',
              PERMISSION_DENIED: 1,
              POSITION_UNAVAILABLE: 2,
              TIMEOUT: 3,
            } as GeolocationPositionError);
          else
            success({
              coords: {
                ...value,
                altitude: null,
                altitudeAccuracy: null,
                heading: null,
                speed: null,
              },
              timestamp: Date.now(),
            } as unknown as GeolocationPosition);
        }, 20);
      },
      watchPosition() {
        throw new Error('watchPosition ist nicht erlaubt (#86)');
      },
      clearWatch() {
        /* nie benutzt */
      },
    };
    Object.defineProperty(navigator, 'geolocation', { value: geolocation, configurable: true });
  }, geo);
}

export function geoCalls(page: Page): Promise<number> {
  return page.evaluate(() => (window as unknown as { __gpGeoCalls: number }).__gpGeoCalls);
}

export interface Programm {
  readonly days: readonly {
    readonly id: string;
    readonly planId: string;
    readonly label: string;
  }[];
}

/**
 * Beispielprogramm „Push Pull Beine“ an den Wochentagen (1 = Montag) über `POST /api/dev/program`. Nur mit Profil
 * `dev` bzw. `abnahme` (siehe docs/abnahme.md, Voraussetzungen); steht für ein vorher vom Trainer erstelltes Programm.
 */
export async function beispielprogramm(page: Page, weekdays: number[]): Promise<Programm> {
  await page.goto('/');
  const { status, json } = await api<Programm>(page, 'POST', '/api/dev/program', { weekdays });
  expect(status).toBe(200);
  return json;
}

/** Abgeschlossene Einheit eines Programmtags über die Synchronisation (wie von einem anderen Gerät). */
export async function einheitMelden(
  page: Page,
  day: { id: string; planId: string; label: string },
  startedAt: string,
): Promise<void> {
  const { status, json } = await api<{ results: { status: string }[] }>(
    page,
    'POST',
    '/api/sync/push',
    {
      operations: [
        {
          idempotencyKey: crypto.randomUUID(),
          entity: 'workout-session',
          id: crypto.randomUUID(),
          op: 'CREATE',
          clientTs: new Date().toISOString(),
          patch: {
            planId: day.planId,
            planName: day.label,
            programDayId: day.id,
            startedAt,
            endedAt: new Date(Date.parse(startedAt) + 60 * 60_000).toISOString(),
            exercises: [],
          },
        },
      ],
    },
  );
  expect(status).toBe(200);
  expect(json.results[0]?.status).toBe('APPLIED');
}

/** Legt ein Gym an (Name, Ort) und landet in der Einrichtung; liefert die ID. */
export async function gymAnlegen(page: Page, name: string, ort: string): Promise<string> {
  await page.goto('/gyms/new');
  await page.getByRole('textbox', { name: /^Name/ }).fill(name);
  await page.getByRole('textbox', { name: /^Ort/ }).fill(ort);
  await page.getByTestId('gym-next').click();
  // Ohne Hersteller und ohne Vorlage direkt in die Einrichtung (#135)
  await expect(page).toHaveURL(/\/gyms\/[0-9a-f-]{36}\/manufacturers$/);
  await page.getByTestId('makers-unknown').click();
  await page.getByTestId('template-none').click();
  await expect(page).toHaveURL(/\/gyms\/[0-9a-f-]{36}\/setup$/);
  return page.url().split('/').at(-2)!;
}

/**
 * Erfasst in der Einrichtung ein neues Gerät von Hand (Art `art`, z. B. /Maschine/) mit den ersten beiden
 * vorgeschlagenen Übungen (bevorzugt solche, deren Name `bevorzugt` trifft); liefert deren Namen.
 */
export async function geraetErfassen(
  page: Page,
  name: string,
  art: RegExp,
  bevorzugt?: RegExp,
): Promise<string[]> {
  await page.getByTestId('equipment-add').click();
  const sheet = page.getByRole('dialog');
  await sheet.getByRole('searchbox', { name: 'Gerät suchen' }).fill(name);
  await sheet.getByRole('button', { name: `„${name}“ als neues Gerät erfassen` }).click();
  await expect(page).toHaveURL(/\/equipment\/new\?/);
  await page
    .locator('label', { has: page.getByRole('radio', { name: art }) })
    .first()
    .click();
  for (let step = 0; step < 2 && (await page.getByTestId('equipment-next').isVisible()); step++)
    await page.getByTestId('equipment-next').click();
  const alle = page.getByTestId('equipment-exercises').getByRole('button');
  await expect(alle.first()).toBeVisible();
  const passend = bevorzugt ? alle.filter({ hasText: bevorzugt }) : alle;
  const liste = (await passend.count()) >= 2 ? passend : alle;
  const namen: string[] = [];
  for (const index of [0, 1]) {
    const eintrag = liste.nth(index);
    namen.push((await eintrag.locator('.name').textContent())!.trim());
    await eintrag.click();
  }
  await expect(page.getByTestId('equipment-new-count')).toContainText('2 Übungen gewählt');
  await page.getByTestId('equipment-new-save').click();
  await expect(page).toHaveURL(/\/setup$/);
  return namen;
}

/**
 * KI-Kriterien im Projekt `abnahme` (nächtlich, ohne echten Anbieter): Den Serverteil mit `ReplayChatModel` und den
 * Aufzeichnungen unter `src/test/resources/ai/replay/` prüfen die genannten Integrationstests im selben nächtlichen
 * Lauf (Workflow abnahme.yml, Job „KI mit Aufzeichnungen“), die Oberfläche mit vorgespielten Antworten die genannten
 * E2E-Tests. Der Browser-Ablauf hier läuft nur in `abnahme-ki` gegen den echten Anbieter (ADR 0101).
 */
export function nurMitAnbieter(kiModus: KiModus, info: TestInfo, nachweise: string[]): void {
  if (kiModus === 'anbieter') return;
  for (const quelle of nachweise) nachweis(info, `Aufzeichnung: ${quelle}`);
  test.skip(
    true,
    `mit Aufzeichnungen nachgewiesen durch ${nachweise.join(', ')}; Ablauf hier in abnahme-ki`,
  );
}

/** Schickt dem KI-Trainer eine Nachricht und wartet, bis die Antwort fertig ist (echter Anbieter, bis 3 Minuten). */
export async function trainerFragen(page: Page, text: string): Promise<void> {
  if (!page.url().endsWith('/coach')) await page.goto('/coach');
  const feld = page.getByRole('textbox', { name: 'Nachricht an den Trainer' });
  await feld.fill(text);
  await feld.press('Enter');
  await expect(page.getByTestId('coach-status')).not.toHaveText('Bereit', { timeout: 15_000 });
  await expect(page.getByTestId('coach-status')).toHaveText('Bereit', { timeout: 180_000 });
}

export interface BibliotheksUebung {
  readonly id: string;
  readonly slug: string;
  readonly nameDe: string;
  readonly equipment: string;
  readonly muscleGroups: string[];
}

/** Übungsbibliothek des Servers, nach ID. */
export async function bibliothek(page: Page): Promise<Map<string, BibliotheksUebung>> {
  const { json } = await api<{ exercises: BibliotheksUebung[] }>(
    page,
    'GET',
    '/api/exercises/library',
  );
  return new Map(json.exercises.map((exercise) => [exercise.id, exercise]));
}

/** Fordert einen Programmvorschlag an und öffnet ihn, sobald er fertig ist (echter Anbieter, bis 5 Minuten). */
export async function vorschlagAnfordern(
  page: Page,
  body: { gymId?: string; withoutGym?: boolean; source?: string; feedback?: string },
): Promise<void> {
  await page.goto('/');
  const start = await api(page, 'POST', '/api/program/proposals', { source: 'manual', ...body });
  expect(start.status).toBe(202);
  await vorschlagOeffnen(page);
}

/** Öffnet den offenen Vorschlag über die Karte auf der Startseite. */
export async function vorschlagOeffnen(page: Page): Promise<void> {
  await page.goto('/');
  const karte = page.getByTestId('program-proposal-open');
  await expect(karte).toBeVisible({ timeout: 300_000 });
  await karte.getByRole('link', { name: 'Ansehen' }).click();
  await expect(page).toHaveURL(/\/program\/proposal$/);
  await expect(page.getByTestId('proposal-review')).toBeVisible();
}

/**
 * Kamera mit Standbild: `getUserMedia` liefert einen Videostrom aus einem Canvas, auf das `kameraBild` ein Bild malt
 * (z. B. den abfotografierten QR-Code einer anderen Person). Vor dem Laden der Seite aufrufen.
 */
export async function kameraVorspielen(page: Page): Promise<void> {
  await page.addInitScript(() => {
    const canvas = document.createElement('canvas');
    canvas.width = 640;
    canvas.height = 480;
    const state = window as unknown as { __gpCamera: HTMLCanvasElement };
    state.__gpCamera = canvas;
    const context = canvas.getContext('2d')!;
    context.fillStyle = '#fff';
    context.fillRect(0, 0, 640, 480);
    Object.defineProperty(navigator, 'mediaDevices', {
      configurable: true,
      value: {
        getUserMedia: async () => {
          // Regelmäßig neu malen, damit der Strom Bilder liefert
          setInterval(() => context.drawImage(canvas, 0, 0), 100);
          return canvas.captureStream(10);
        },
      },
    });
  });
}

/** Malt ein PNG (Bildschirmfoto) mittig auf die vorgespielte Kamera. */
export async function kameraBild(page: Page, png: Buffer): Promise<void> {
  await page.evaluate(async (data) => {
    const canvas = (window as unknown as { __gpCamera: HTMLCanvasElement }).__gpCamera;
    const image = new Image();
    image.src = `data:image/png;base64,${data}`;
    await image.decode();
    const context = canvas.getContext('2d')!;
    context.fillStyle = '#fff';
    context.fillRect(0, 0, canvas.width, canvas.height);
    const size = Math.min(canvas.height - 40, image.width);
    context.drawImage(image, (canvas.width - size) / 2, (canvas.height - size) / 2, size, size);
  }, png.toString('base64'));
}

/** Kontrahenten-Modus in drei Schritten einschalten (von `/rivals/connect` aus). */
export async function kontrahentenEinschalten(page: Page): Promise<void> {
  await page.goto('/rivals/connect');
  await expect(page).toHaveURL(/\/rivals\/consent\?next=connect$/);
  await page.getByTestId('rival-consent-next').click();
  await page.getByTestId('rival-consent-next').click();
  await page.getByTestId('rival-consent-agree').click();
  await expect(page).toHaveURL(/\/rivals\/connect$/);
}

/** Wartet, bis der Verlauf unter `/rivals` den Text zeigt (lädt neu, bis zu `timeout`). */
export async function verlaufZeigt(
  page: Page,
  text: string | RegExp,
  timeout = 30_000,
): Promise<void> {
  await expect(async () => {
    await page.goto('/rivals');
    await expect(page.getByTestId('rival-history')).toContainText(text, { timeout: 1_000 });
  }).toPass({ timeout });
}
