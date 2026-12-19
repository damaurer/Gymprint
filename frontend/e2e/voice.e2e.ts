import { join } from 'node:path';

import { type Page } from '@playwright/test';

import { expect, signInOtherPerson, test, waitForServiceWorker } from './fixtures';

/**
 * Spracherkennung auf dem Gerät (#73, ADR 0046) mit dem echten Sprachmodell: laden, pausieren, fortsetzen, im Flugmodus
 * im Training zuhören, Gespräche verwerfen, nichts speichern und löschen. Das Mikrofon ersetzt eine WAV-Datei in
 * Endlosschleife (Chromium: `--use-file-for-fake-audio-capture`): erst ein Befehl, dann ein Gespräch.
 *
 * Braucht ein Sprachmodell auf dem Server (`gymprint.voice.model-location`, docs/03 B4); ohne es wird der Test
 * übersprungen. Nur Chromium kann ein Mikrofon aus einer Datei vortäuschen.
 */
const AUDIO = join(__dirname, 'media/voice-commands.wav');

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

/** Merkt sich offene Mikrofonströme und jeden angezeigten Text, bevor die App startet. */
async function observe(page: Page): Promise<void> {
  await page.addInitScript(() => {
    const w = window as unknown as { gpStreams: MediaStream[]; gpTexts: string[] };
    w.gpStreams = [];
    w.gpTexts = [];
    const original = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
    navigator.mediaDevices.getUserMedia = async (constraints) => {
      const stream = await original(constraints);
      w.gpStreams.push(stream);
      return stream;
    };
    new MutationObserver(() => {
      const text = document.querySelector('[data-testid="voice-text"]')?.textContent?.trim();
      if (text && w.gpTexts.at(-1) !== text) w.gpTexts.push(text);
    }).observe(document, { subtree: true, childList: true, characterData: true });
  });
}

function microphoneLive(page: Page): Promise<boolean> {
  return page.evaluate(() =>
    (window as unknown as { gpStreams: MediaStream[] }).gpStreams.some((stream) =>
      stream.getTracks().some((track) => track.readyState === 'live'),
    ),
  );
}

test.describe('Sprachbefehle (#73)', () => {
  test('lädt das Modell nach Rückfrage, hört offline im Training zu, verwirft Gespräche und speichert nichts', async ({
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
    test.slow();

    const { context, page } = await signInOtherPerson(browser);
    await observe(page);
    await page.reload();
    await waitForServiceWorker(page);

    // Größte Datei zurückhalten, damit „Pausieren“ sicher während des Downloads greift
    let release: () => void = () => undefined;
    const held = new Promise<void>((resolve) => (release = resolve));
    await context.route('**/decoder_model_merged_quantized.onnx?*', async (route) => {
      await held;
      await route.continue();
    });

    await page.goto('/settings');
    // Headless-Chromium meldet keine Verbindungsart; „nur im WLAN“ bleibt trotzdem aus, damit nichts wartet
    await page.getByRole('switch', { name: /Nur im WLAN laden/ }).uncheck();
    await page.getByRole('switch', { name: /Sprachbefehle/ }).check();
    const ask = page.getByRole('dialog', { name: 'Sprachmodell laden?' });
    await expect(ask).toContainText(/\d+ MB/);
    await ask.getByRole('button', { name: 'Laden' }).click();
    const status = page.getByTestId('voice-model-status');
    await expect(status).toHaveText(/Wird geladen · \d+ von \d+ MB/);
    await page.getByRole('button', { name: 'Pausieren' }).click();
    await expect(status).toHaveText(/Pausiert · \d+ von \d+ MB/);

    await context.unroute('**/decoder_model_merged_quantized.onnx?*');
    release();
    await page.getByRole('button', { name: 'Fortsetzen' }).click();
    await expect(status).toHaveText(/Geladen · \d+ MB/, { timeout: 60_000 });

    const plan = await createPlan(page);

    // Ab hier ohne Netz: Erkennung im Flugmodus; nichts darf das Gerät verlassen
    await context.setOffline(true);
    const sent: string[] = [];
    context.on('request', (r) => {
      if (r.method() !== 'GET') sent.push(`${r.method()} ${r.url()}`);
    });
    await page
      .getByTestId('plan-list')
      .getByRole('link', { name: `${plan} starten` })
      .click();
    await expect(page).toHaveURL(/\/workout$/);

    const mic = page.getByTestId('voice-mic');
    await expect(mic).toContainText('hört zu', { timeout: 60_000 });
    await expect(page.getByTestId('voice-note')).toHaveText('Nur Grundbefehle');
    // Befehl aus der Datei: Zahlen und Einheit erkannt (Robotersprache, deshalb nur grob geprüft)
    await expect(page.getByTestId('voice-text')).toHaveText(/(acht|8).*(kilo|80)|wiederhol/i, {
      timeout: 60_000,
    });
    // Eine ganze Schleife abwarten: Das Gespräch danach erscheint nie
    await page.waitForTimeout(13_000);
    const texts = await page.evaluate(() => (window as unknown as { gpTexts: string[] }).gpTexts);
    expect(texts.length).toBeGreaterThan(0);
    expect(texts.join(' | ')).not.toMatch(/wochenende|eigentlich/i);

    // Tippen pausiert und gibt das Mikrofon frei; erneutes Tippen hört wieder zu
    await mic.click();
    await expect(mic).toContainText('pausiert');
    await expect.poll(() => microphoneLive(page)).toBe(false);
    await mic.click();
    await expect.poll(() => microphoneLive(page), { timeout: 30_000 }).toBe(true);

    // Im Hintergrund bzw. bei gesperrtem Bildschirm wird nicht zugehört
    await page.evaluate(() => {
      Object.defineProperty(document, 'visibilityState', {
        configurable: true,
        get: () => 'hidden',
      });
      document.dispatchEvent(new Event('visibilitychange'));
    });
    await expect.poll(() => microphoneLive(page)).toBe(false);
    await page.evaluate(() => {
      Object.defineProperty(document, 'visibilityState', {
        configurable: true,
        get: () => 'visible',
      });
      document.dispatchEvent(new Event('visibilitychange'));
    });
    await expect.poll(() => microphoneLive(page), { timeout: 30_000 }).toBe(true);

    // Keine Aufnahme gespeichert: nur Programmdateien im Cache, keine Audiodaten in IndexedDB
    const stored = await page.evaluate(async () => {
      const entries: string[] = [];
      for (const name of await caches.keys()) {
        const cache = await caches.open(name);
        for (const request of await cache.keys()) {
          const response = await cache.match(request);
          entries.push(
            `${name} ${new URL(request.url).pathname} ${response?.headers.get('Content-Type') ?? ''}`,
          );
        }
      }
      // Jede Datenbank durchsuchen: Ton läge dort als Binärwert (Blob, ArrayBuffer, Float32Array)
      const binary: string[] = [];
      const isBinary = (value: unknown, depth = 0): boolean =>
        value instanceof Blob ||
        value instanceof ArrayBuffer ||
        ArrayBuffer.isView(value) ||
        (depth < 6 &&
          typeof value === 'object' &&
          value !== null &&
          Object.values(value).some((inner) => isBinary(inner, depth + 1)));
      for (const { name } of await indexedDB.databases()) {
        if (!name) continue;
        const db = await new Promise<IDBDatabase>((resolve, reject) => {
          const open = indexedDB.open(name);
          open.onsuccess = () => resolve(open.result);
          open.onerror = () => reject(open.error);
        });
        for (const store of Array.from(db.objectStoreNames)) {
          const values = await new Promise<unknown[]>((resolve, reject) => {
            const all = db.transaction(store).objectStore(store).getAll();
            all.onsuccess = () => resolve(all.result);
            all.onerror = () => reject(all.error);
          });
          if (values.some((value) => isBinary(value))) binary.push(`${name}/${store}`);
        }
        db.close();
      }
      return { entries, binary };
    });
    expect(
      stored.entries.filter((entry) =>
        / audio\/|\.(wav|webm|m4a|ogg|opus|pcm)( |$)|recording/i.test(entry),
      ),
    ).toEqual([]);
    expect(stored.entries.filter((entry) => entry.startsWith('gp-voice-parts'))).toEqual([]);
    expect(stored.binary).toEqual([]);
    expect(sent).toEqual([]);

    // Löschen in den Einstellungen
    await context.setOffline(false);
    await page.goto('/settings');
    await page.getByTestId('voice-delete').click();
    await page
      .getByRole('dialog', { name: 'Sprachmodell löschen?' })
      .getByRole('button', { name: 'Löschen' })
      .click();
    await expect(page.getByTestId('voice-model-status')).toHaveText(/Nicht geladen/);
    expect(
      await page.evaluate(async () =>
        (await caches.keys()).filter((name) => name.startsWith('gp-voice')),
      ),
    ).toEqual([]);
    await context.close();
  });
});

/** Bibliothek spiegeln und einen Plan mit einer Übung anlegen (wie in workout.e2e.ts); liefert den Plannamen. */
async function createPlan(page: Page): Promise<string> {
  await page.goto('/exercises');
  await expect(page.getByTestId('exercise-count')).toHaveText(/\d\.\d{3} Übungen/, {
    timeout: 30_000,
  });
  const name = `Sprache ${Date.now().toString(36)}`;
  await page.goto('/plans/new');
  await page.getByTestId('plan-name').fill(name);
  await page.getByTestId('plan-next').click();
  await expect(page).toHaveURL(/\/plans\/[0-9a-f-]{36}$/);
  await page.getByTestId('plan-add-exercise').click();
  const sheet = page.getByRole('dialog', { name: 'Übung hinzufügen' });
  await sheet.getByRole('searchbox', { name: 'Übungen suchen' }).fill('Kniebeuge');
  const first = sheet.getByTestId('picker-list').getByTestId('picker-row').first();
  await expect(first).toContainText('Kniebeuge');
  await first.click();
  await sheet.getByTestId('picker-done').click();
  await expect(sheet).toBeHidden();
  await page.getByTestId('plan-save').click();
  await expect(page).toHaveURL(/\/plans$/);
  return name;
}
