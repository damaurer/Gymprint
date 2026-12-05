import { writeFileSync, mkdirSync } from 'node:fs';
import { dirname, join } from 'node:path';

import type { BrowserContext, Page } from '@playwright/test';

import { expect, signedIn, test } from './fixtures';

/**
 * Ladezeit mit Mittelklasse-Drosselung (#39, #126, ADR 0014, ADR 0099), angelehnt an Lighthouse „mobile“:
 * vierfach langsamere CPU, 150 ms Latenz, 1,6 Mbit/s. Gemessen werden LCP und die Blockierzeit (Total Blocking
 * Time, Näherung für INP) beim ersten Besuch ohne Cache, für die Startseite ohne Anmeldung und für die wichtigsten
 * Bildschirme angemeldet. Seit #126 Pflicht; E2E_PERF_STRICT=0 macht Überschreitungen wieder zu Warnungen (nur zum
 * Nachmessen auf langsamen Rechnern, nie in der CI).
 */
const BUDGET = { lcp: 2500, tbt: 200 };
/**
 * Vorläufige Grenzen bis zur Behebung (#258), knapp über den Messwerten nach den Verbesserungen aus #258 (Vorwärmen
 * der Route, Rahmen im main-Bundle, Sheets ohne CDK beim Start, Bibliothek nach der ersten Seite); sie dürfen nur
 * sinken. Eine Seite, die das Budget wieder einhält, gehört hier heraus.
 */
const PROVISIONAL: Record<string, { lcp: number; tbt: number }> = {
  '/': { lcp: 4000, tbt: 200 },
  '/workout': { lcp: 4000, tbt: 200 },
  '/plans': { lcp: 3500, tbt: 200 },
  '/history': { lcp: 3000, tbt: 200 },
  '/coach': { lcp: 3500, tbt: 200 },
  '/nutrition': { lcp: 3500, tbt: 200 },
  '/gyms/:id': { lcp: 4700, tbt: 200 },
};
const REPORT = join(__dirname, '../../target/e2e/performance.json');
const STRICT = process.env['E2E_PERF_STRICT'] !== '0';
/** Gym aus den Entwicklungsdaten (db/changelog/dev), wie in gyms.e2e.ts */
const GYM = 'b7c1e0f0-0000-4000-8000-000000000001';
const PUBLIC_PAGES = ['/welcome'];
const SIGNED_IN_PAGES = [
  '/',
  '/workout',
  '/plans',
  '/history',
  '/coach',
  '/nutrition',
  `/gyms/${GYM}`,
];

interface Result {
  path: string;
  lcp: number;
  fcp: number;
  tbt: number;
}

async function measure(
  page: Page,
  context: BrowserContext,
  paths: readonly string[],
): Promise<Result[]> {
  const cdp = await context.newCDPSession(page);
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 });
  await cdp.send('Network.enable');
  await cdp.send('Network.emulateNetworkConditions', {
    offline: false,
    latency: 150,
    downloadThroughput: (1.6 * 1024 * 1024) / 8,
    uploadThroughput: (750 * 1024) / 8,
  });
  await page.addInitScript(() => {
    const metrics = { lcp: 0, longTasks: [] as { start: number; duration: number }[], fcp: 0 };
    (window as unknown as { __gpMetrics: typeof metrics }).__gpMetrics = metrics;
    new PerformanceObserver((list) => {
      for (const entry of list.getEntries()) metrics.lcp = entry.startTime;
    }).observe({ type: 'largest-contentful-paint', buffered: true });
    new PerformanceObserver((list) => {
      for (const entry of list.getEntries())
        metrics.longTasks.push({ start: entry.startTime, duration: entry.duration });
    }).observe({ type: 'longtask', buffered: true });
    new PerformanceObserver((list) => {
      for (const entry of list.getEntries())
        if (entry.name === 'first-contentful-paint') metrics.fcp = entry.startTime;
    }).observe({ type: 'paint', buffered: true });
  });

  const results: Result[] = [];
  for (const path of paths) {
    // Jede Seite wie beim ersten Besuch: ohne HTTP-Cache (Service Worker ist gesperrt)
    await cdp.send('Network.clearBrowserCache');
    await page.goto(path, { waitUntil: 'load' });
    await page.locator('h1').first().waitFor({ state: 'attached' });
    // Ruhe abwarten, damit späte lange Aufgaben noch zählen
    await page.waitForTimeout(2000);
    const { lcp, fcp, longTasks } = await page.evaluate(
      () =>
        (
          window as unknown as {
            __gpMetrics: {
              lcp: number;
              fcp: number;
              longTasks: { start: number; duration: number }[];
            };
          }
        ).__gpMetrics,
    );
    const tbt = longTasks
      .filter((task) => task.start >= fcp)
      .reduce((sum, task) => sum + Math.max(0, task.duration - 50), 0);
    results.push({ path, lcp: Math.round(lcp), fcp: Math.round(fcp), tbt: Math.round(tbt) });
  }
  return results;
}

function report(name: string, results: Result[]): void {
  const file = REPORT.replace('.json', `-${name}.json`);
  mkdirSync(dirname(file), { recursive: true });
  writeFileSync(
    file,
    JSON.stringify({ budget: BUDGET, provisional: PROVISIONAL, results }, null, 2),
  );
  void test
    .info()
    .attach(`performance-${name}.json`, { path: file, contentType: 'application/json' });
  const limitOf = (path: string) => PROVISIONAL[path.replace(GYM, ':id')] ?? BUDGET;
  for (const result of results.filter((r) => r.lcp > BUDGET.lcp || r.tbt > BUDGET.tbt)) {
    test.info().annotations.push({
      type: 'warning',
      description: `${result.path}: LCP ${result.lcp} ms (Ziel ${BUDGET.lcp}), TBT ${result.tbt} ms (Ziel ${BUDGET.tbt}), vorläufig erlaubt bis #258`,
    });
  }
  const overBudget = results.filter(
    (result) => result.lcp > limitOf(result.path).lcp || result.tbt > limitOf(result.path).tbt,
  );
  console.log('Leistung', name, JSON.stringify(results));
  if (STRICT) expect(overBudget).toEqual([]);
}

test.describe('Leistung', () => {
  test.use({ a11yAfterEach: false, serviceWorkers: 'block' });
  // Nur ein Projekt misst und schreibt den Bericht; `isMobile` gilt auch für die Tablets.
  test.beforeEach(() => {
    test.skip(test.info().project.name !== 'phone-chromium', 'nur Smartphone-Chromium (CDP)');
  });

  test('LCP und Blockierzeit beim ersten Besuch ohne Anmeldung', async ({ page, context }) => {
    report('public', await measure(page, context, PUBLIC_PAGES));
  });

  test.describe('angemeldet', () => {
    test.use(signedIn);
    test.setTimeout(180_000);

    test('LCP und Blockierzeit der wichtigsten Bildschirme', async ({ page, context }) => {
      report('signed-in', await measure(page, context, SIGNED_IN_PAGES));
    });
  });
});
