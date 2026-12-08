import { defineConfig, devices } from '@playwright/test';

import type { AbnahmeOptions } from './abnahme';

/**
 * Abnahme-Suite (#128, ADR 0101): je Abnahmekriterium aus docs/01 §9 eine Datei `ak-NN.spec.ts`, die den Ablauf aus
 * Sicht der Person durchgehend nachstellt. Video und Trace entstehen bei jedem Test und sind der Nachweis in
 * docs/abnahme.md.
 *
 * - `abnahme`: alle automatisierten Kriterien, KI-Antworten aus den Aufzeichnungen in `aufzeichnungen/`
 *   (nächtlich in der CI, Workflow abnahme.yml).
 * - `abnahme-ki`: nur die KI-Kriterien (Tag `@ki`) gegen den in der Umgebung aktiven echten Anbieter, mit denselben
 *   deterministischen Prüfungen; Probe für Modell- und Anbieterwechsel (docs/03 B5).
 *
 * Aufruf: `pnpm abnahme` (gegen http://localhost:8080) oder mit `E2E_BASE_URL`, `E2E_KEYCLOAK_URL` und
 * `E2E_MAILPIT_URL` gegen staging.
 */
const baseURL = process.env['E2E_BASE_URL'] ?? 'http://localhost:8080';
const ci = !!process.env['CI'];
const chromiumPath = process.env['E2E_CHROMIUM_PATH'];
/** Lokal ohne ffmpeg: `E2E_VIDEO=off` (der Nachweis braucht Video, siehe docs/abnahme.md). */
export const video = process.env['E2E_VIDEO'] !== 'off';
/** Sonst der volle Chromium im neuen Headless-Modus statt der Headless-Shell (keine Benachrichtigungen, #297). */
const chromium = chromiumPath
  ? { launchOptions: { executablePath: chromiumPath } }
  : { channel: 'chromium' };

export default defineConfig<AbnahmeOptions>({
  testDir: '.',
  testMatch: 'ak-*.spec.ts',
  outputDir: '../../../target/abnahme/results',
  // Abläufe mit zwei Geräten, Nachtläufen und Uhr dauern länger als die Fachtests
  timeout: 180_000,
  expect: { timeout: 15_000 },
  fullyParallel: true,
  forbidOnly: ci,
  // Ein Nachweis gilt nur ohne Wiederholung
  retries: 0,
  workers: ci ? 2 : undefined,
  reporter: [
    [ci ? 'github' : 'list'],
    ['html', { outputFolder: '../../../target/abnahme/report', open: 'never' }],
    ['json', { outputFile: '../../../target/abnahme/ergebnis.json' }],
  ],
  use: {
    baseURL,
    locale: 'de-DE',
    timezoneId: 'Europe/Berlin',
    // Nachweis: jeder Ablauf mit Video und Trace
    video: video ? 'on' : 'off',
    trace: 'on',
    screenshot: 'on',
    ...devices['Pixel 7'],
    ...chromium,
  },
  projects: [
    { name: 'abnahme', use: { kiModus: 'aufzeichnung' } },
    { name: 'abnahme-ki', grep: /@ki/, use: { kiModus: 'anbieter' } },
  ],
});
