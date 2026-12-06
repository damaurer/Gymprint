import { defineConfig, devices } from '@playwright/test';

/**
 * End-to-End-Tests (#39, ADR 0014) gegen die laufende App mit den Diensten aus compose.yaml.
 * Lokal: `pnpm build`, dann `pnpm e2e`; ein laufendes Backend wird mitbenutzt, sonst startet
 * Playwright es mit `./mvnw spring-boot:run`. Weitere Fachtests legen ihre Dateien als
 * `e2e/<bereich>.e2e.ts` ab und nutzen `test` aus `./fixtures`.
 */
const baseURL = process.env['E2E_BASE_URL'] ?? 'http://localhost:8080';
const ci = !!process.env['CI'];
/** Eigener Chromium, z. B. in Umgebungen mit vorinstalliertem Browser. */
const chromiumPath = process.env['E2E_CHROMIUM_PATH'];
/**
 * Sonst der volle Chromium im neuen Headless-Modus statt der Headless-Shell: Die Shell zeigt keine Benachrichtigungen
 * an (`registration.getNotifications` bleibt leer), Push- und Pausen-Benachrichtigungen ließen sich nicht prüfen.
 */
const chromium = chromiumPath
  ? { launchOptions: { executablePath: chromiumPath } }
  : { channel: 'chromium' };

export default defineConfig({
  testDir: '.',
  testMatch: '**/*.e2e.ts',
  outputDir: '../../target/e2e/results',
  fullyParallel: true,
  forbidOnly: ci,
  retries: ci ? 1 : 0,
  // Die Runner der CI (zwei geteilte Kerne neben App, PostgreSQL und Keycloak) sind deutlich langsamer als ein
  // Entwicklerrechner; lange Abläufe brauchen dort mehr Zeit (#297). `test.slow()` verdreifacht auch diesen Wert.
  timeout: ci ? 60_000 : 30_000,
  expect: { timeout: ci ? 10_000 : 5_000 },
  workers: ci ? 2 : undefined,
  reporter: ci
    ? [['github'], ['html', { outputFolder: '../../target/e2e/report', open: 'never' }]]
    : [['list'], ['html', { outputFolder: '../../target/e2e/report', open: 'never' }]],
  use: {
    baseURL,
    locale: 'de-DE',
    timezoneId: 'Europe/Berlin',
    // Nur im Fehlerfall: Trace, Screenshot und (in der CI) Video als Artefakt
    trace: 'retain-on-failure',
    video: ci ? 'retain-on-failure' : 'off',
    screenshot: 'only-on-failure',
  },
  projects: [
    {
      name: 'setup',
      testMatch: /auth\.setup\.ts/,
      use: { ...devices['Desktop Chrome'], ...chromium },
    },
    {
      name: 'phone-chromium',
      use: { ...devices['Pixel 7'], ...chromium },
      dependencies: ['setup'],
    },
    { name: 'phone-webkit', use: { ...devices['iPhone 14'] }, dependencies: ['setup'] },
    {
      name: 'tablet-chromium',
      use: { ...devices['Galaxy Tab S4'], ...chromium },
      dependencies: ['setup'],
    },
    { name: 'tablet-webkit', use: { ...devices['iPad (gen 7)'] }, dependencies: ['setup'] },
    {
      name: 'desktop-chromium',
      use: { ...devices['Desktop Chrome'], ...chromium },
      dependencies: ['setup'],
    },
    { name: 'desktop-firefox', use: { ...devices['Desktop Firefox'] }, dependencies: ['setup'] },
    { name: 'desktop-webkit', use: { ...devices['Desktop Safari'] }, dependencies: ['setup'] },
  ],
  webServer: {
    command: 'cd .. && ./mvnw -q spring-boot:run -Dskip.frontend',
    url: `${baseURL}/management/health`,
    reuseExistingServer: true,
    timeout: 240_000,
  },
});
