import { writeFileSync, mkdirSync } from 'node:fs';
import { dirname, join } from 'node:path';

import { expect, test } from './fixtures';

/**
 * Ladezeit mit Mittelklasse-Drosselung (#39, ADR 0014), angelehnt an Lighthouse „mobile“:
 * vierfach langsamere CPU, 150 ms Latenz, 1,6 Mbit/s. Gemessen werden LCP und die
 * Blockierzeit (Total Blocking Time, Näherung für INP) beim ersten Besuch ohne Cache.
 * Bis #126 nur Warnung; mit E2E_PERF_STRICT=1 Pflicht.
 */
const BUDGET = { lcp: 2500, tbt: 200 };
const PAGES = ['/welcome', '/'];
const REPORT = join(__dirname, '../../target/e2e/performance.json');

test.describe('Leistung', () => {
  // Jede Seite wie beim ersten Besuch: ohne Service Worker und ohne HTTP-Cache
  test.use({ a11yAfterEach: false, serviceWorkers: 'block' });

  test('LCP und Blockierzeit beim ersten Besuch', async ({ page, context }) => {
    // Nur ein Projekt misst und schreibt den Bericht; `isMobile` gilt auch für die Tablets.
    test.skip(test.info().project.name !== 'phone-chromium', 'nur Smartphone-Chromium (CDP)');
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

    const results = [];
    for (const path of PAGES) {
      await page.goto(path, { waitUntil: 'load' });
      await page.locator('h1').waitFor();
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
      // Nächste Seite wieder ohne Cache
      await cdp.send('Network.clearBrowserCache');
    }

    mkdirSync(dirname(REPORT), { recursive: true });
    writeFileSync(REPORT, JSON.stringify({ budget: BUDGET, results }, null, 2));
    await test.info().attach('performance.json', { path: REPORT, contentType: 'application/json' });

    const overBudget = results.filter(
      (result) => result.lcp > BUDGET.lcp || result.tbt > BUDGET.tbt,
    );
    for (const result of overBudget) {
      test.info().annotations.push({
        type: 'warning',
        description: `${result.path}: LCP ${result.lcp} ms (≤ ${BUDGET.lcp}), TBT ${result.tbt} ms (≤ ${BUDGET.tbt})`,
      });
    }
    console.log('Leistung', JSON.stringify(results));
    if (process.env['E2E_PERF_STRICT']) expect(overBudget).toEqual([]);
  });
});
