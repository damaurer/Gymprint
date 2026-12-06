import { writeFileSync, mkdirSync } from 'node:fs';
import { dirname, join } from 'node:path';

import type { BrowserContext, CDPSession, Page } from '@playwright/test';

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
 * Vorläufige Grenzen, falls eine Seite das Budget noch nicht einhält; sie dürfen nur sinken. Seit #280 leer: Alle Seiten
 * liegen unter 2,5 s (Startseite mit Daten aus dem HTML-Vorabladen und nachgeladenen Karten, Training und Gym-Seite mit
 * `@defer`, siehe ADR 0116).
 */
const PROVISIONAL: Record<string, { lcp: number; tbt: number }> = {};
/**
 * Rechenzeit des Prüfstücks {@link benchmark} in Millisekunden auf dem Rechner, auf dem die vierfache Drosselung das
 * Mittelklasse-Gerät nachbildet (Cloud-Sandbox mit vier Kernen, #280). Ein langsamerer Rechner, etwa ein Runner der CI
 * mit zwei geteilten Kernen, wird weniger gedrosselt, damit das nachgebildete Gerät gleich schnell bleibt (wie die
 * Kalibrierung über den Benchmark-Index in Lighthouse, #297).
 */
const REFERENCE_BENCHMARK_MS = 85;
const CPU_RATE = 4;
/** Messungen je Seite; gewertet wird der Median, damit ein einzelner Ausreißer des Rechners nicht entscheidet. */
const RUNS = 3;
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

/** Festes Rechenstück ohne DOM: Ganzzahlarithmetik, Objekte, Zeichenketten und Sortieren. */
function benchmark(): number {
  const start = performance.now();
  let x = 0;
  const items: { v: number; s: string }[] = [];
  for (let i = 0; i < 20_000_000; i++) {
    x = (x * 31 + i) % 1_000_003;
    if (i % 10_000 === 0) items.push({ v: x, s: String(x) });
  }
  items.sort((a, b) => a.v - b.v);
  return performance.now() - start + (items.length > 0 ? 0 : x);
}

/** Drosselung für diesen Rechner: vierfach auf dem Referenzrechner, weniger auf langsameren, mindestens 1. */
async function cpuRate(page: Page): Promise<{ rate: number; benchmarkMs: number }> {
  const runs: number[] = [];
  for (let i = 0; i < 3; i++) runs.push(await page.evaluate(benchmark));
  const benchmarkMs = Math.round(Math.min(...runs));
  const rate = Math.round(((CPU_RATE * REFERENCE_BENCHMARK_MS) / benchmarkMs) * 10) / 10;
  return { rate: Math.min(CPU_RATE, Math.max(1, rate)), benchmarkMs };
}

function median(values: number[]): number {
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.floor(sorted.length / 2)]!;
}

async function measure(
  page: Page,
  context: BrowserContext,
  paths: readonly string[],
): Promise<Result[]> {
  const cdp = await context.newCDPSession(page);
  const cpu = await cpuRate(page);
  console.log('Leistung Drosselung', JSON.stringify(cpu));
  test.info().annotations.push({
    type: 'CPU-Drosselung',
    description: `${cpu.rate}× (Prüfstück ${cpu.benchmarkMs} ms, Referenz ${REFERENCE_BENCHMARK_MS} ms)`,
  });
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: cpu.rate });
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
    const runs: Result[] = [];
    for (let run = 0; run < RUNS; run++) runs.push(await visit(page, cdp, path));
    results.push({
      path,
      lcp: median(runs.map((r) => r.lcp)),
      fcp: median(runs.map((r) => r.fcp)),
      tbt: median(runs.map((r) => r.tbt)),
    });
  }
  return results;
}

async function visit(page: Page, cdp: CDPSession, path: string): Promise<Result> {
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
  return { path, lcp: Math.round(lcp), fcp: Math.round(fcp), tbt: Math.round(tbt) };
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
      description: `${result.path}: LCP ${result.lcp} ms (Ziel ${BUDGET.lcp}), TBT ${result.tbt} ms (Ziel ${BUDGET.tbt}), Ziel aus TNFA-01`,
    });
  }
  const overBudget = results.filter(
    (result) => result.lcp > limitOf(result.path).lcp || result.tbt > limitOf(result.path).tbt,
  );
  console.log('Leistung', name, JSON.stringify(results));
  if (STRICT) expect(overBudget).toEqual([]);
}

test.describe('Leistung', { tag: '@zeitkritisch' }, () => {
  test.use({ a11yAfterEach: false, serviceWorkers: 'block' });
  // Nur ein Projekt misst und schreibt den Bericht; `isMobile` gilt auch für die Tablets.
  test.beforeEach(() => {
    test.skip(test.info().project.name !== 'phone-chromium', 'nur Smartphone-Chromium (CDP)');
  });

  test('LCP und Blockierzeit beim ersten Besuch ohne Anmeldung', async ({ page, context }) => {
    test.setTimeout(120_000);
    report('public', await measure(page, context, PUBLIC_PAGES));
  });

  test.describe('angemeldet', () => {
    test.use(signedIn);
    test.setTimeout(480_000);

    test('LCP und Blockierzeit der wichtigsten Bildschirme', async ({ page, context }) => {
      report('signed-in', await measure(page, context, SIGNED_IN_PAGES));
    });
  });
});
