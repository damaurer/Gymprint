import { join } from 'node:path';

import type { Route } from '@playwright/test';

import { expect, signInOtherPerson, test } from './fixtures';

/**
 * Abnahmekriterium 16 per Sprache (#114, ADR 0087) mit dem echten Sprachmodell: Das Mikrofon ersetzt eine WAV-Datei in
 * Endlosschleife (Chromium: `--use-file-for-fake-audio-capture`) mit dem Satz aus dem Kriterium (espeak-ng, deshalb
 * nur grob geprüft). Ohne Modell bietet das Erstgespräch den Download an; danach erscheint der Satz als Text im
 * Eingabefeld und geht erst mit „Senden“ an den Server. Die Gesprächsführung danach prüft `OnboardingIT`.
 *
 * Braucht ein Sprachmodell auf dem Server (`gymprint.voice.model-location`, docs/03 B4), sonst übersprungen; läuft im
 * nächtlichen CI-Lauf. Nur Chromium kann ein Mikrofon aus einer Datei vortäuschen.
 */
const AUDIO = join(__dirname, 'media/onboarding-sentence.wav');
const ONBOARDING = '9c1f6f0e-6a4b-4d43-9f2a-1d7c1e2b0f01';

test.use({
  permissions: ['microphone'],
  launchOptions: {
    executablePath: process.env['E2E_CHROMIUM_PATH'],
    args: [
      '--use-fake-ui-for-media-stream',
      '--use-fake-device-for-media-stream',
      `--use-file-for-fake-audio-capture=${AUDIO}`,
    ],
  },
});

test('spricht im Erstgespräch den Satz aus Abnahmekriterium 16 und sendet ihn nach Prüfung (#114)', async ({
  browser,
  browserName,
  request,
}) => {
  test.skip(browserName !== 'chromium', 'Mikrofon aus Datei gibt es nur in Chromium');
  const model = await request.get('/voice/models/model.json');
  test.skip(
    model.status() === 404,
    'Kein Sprachmodell auf dem Server (gymprint.voice.model-location)',
  );
  test.setTimeout(300_000);

  const { context, page } = await signInOtherPerson(browser);
  const sent: unknown[] = [];
  const state = {
    id: ONBOARDING,
    conversationId: '9c1f6f0e-6a4b-4d43-9f2a-1d7c1e2b0f02',
    status: 'running',
    repeated: false,
    questions: 0,
    remaining: 4,
    pending: { kind: 'open', field: null, chips: [] },
    fields: [],
    assumptions: [],
    consent: null,
    working: false,
    proposalId: null,
    startedAt: '2026-11-28T10:00:00Z',
    endedAt: null,
    messages: [],
  };
  // Gesprächsführung vorgespielt (Modell des Trainers ist in der Testumgebung nicht eingerichtet)
  await context.route('**/api/ai/onboarding/current', (route: Route) =>
    route.fulfill({ json: state }),
  );
  await context.route(`**/api/ai/onboarding/${ONBOARDING}/messages`, async (route: Route) => {
    sent.push(route.request().postDataJSON());
    await route.fulfill({ status: 202, json: { onboarding: state, run: null, followUp: null } });
  });
  // Headless-Chromium meldet keine Verbindungsart; „nur im WLAN“ aus, damit der Download nicht wartet
  await page.evaluate(() =>
    localStorage.setItem('gp.device', JSON.stringify({ voiceWifiOnly: false })),
  );
  await page.goto('/onboarding');

  // Ohne Modell: Antippen bietet den Download an
  await page.getByRole('button', { name: 'Spracheingabe: Sprachmodell laden' }).click();
  const ask = page.getByRole('dialog', { name: 'Sprachmodell laden?' });
  await expect(ask).toContainText(/\d+ MB/);
  await ask.getByRole('button', { name: 'Laden' }).click();
  const mic = page.getByRole('button', { name: 'Spracheingabe starten' });
  await expect(mic).toBeVisible({ timeout: 120_000 });

  // Erlaubnis schon erteilt (permissions): keine Erklärung vor der Abfrage
  await mic.click();
  await expect(page.getByTestId('voice-input-status')).toHaveText(/hört zu/i, { timeout: 60_000 });
  // Eine ganze Schleife (Satz und Pause) aufnehmen
  await page.waitForTimeout(11_500);
  await page.getByRole('button', { name: 'Aufnahme beenden' }).click();

  const input = page.getByTestId('onboarding-input');
  await expect(input).toHaveValue(/muske/i, { timeout: 60_000 });
  await expect(input).toHaveValue(/woche.*stunde/i);
  expect(sent).toEqual([]);

  await input.press('Enter');
  await expect.poll(() => sent.length).toBe(1);
  expect(JSON.stringify(sent[0])).toMatch(/muske.*woche/i);
  await context.close();
});
