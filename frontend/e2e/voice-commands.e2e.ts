import { type Page } from '@playwright/test';

import { expect, signInOtherPerson, test, waitForServiceWorker } from './fixtures';

/**
 * Training nur per Sprache (#74, Abnahmekriterium 17, docs/02 §4.3a Qualitätssicherung): Eine Fake-Erkennung ersetzt
 * Sprach-Worker, Mikrofon und AudioWorklet und spielt erkannte Texte ein; ausgewertet wird wie mit dem echten Modell
 * (Vorfilter, Grundbefehle, Plausibilität, Ausführung). Das Training läuft im Flugmodus mit 5 Übungen und 15 Sätzen,
 * gemessen wird die Zeit vom Text bis zur Bestätigung (TNFA-00: unter 1,5 s ohne Verbindung).
 */

/** Erkennung ohne Modell: `window.gpSay(text)` liefert einen erkannten Text wie der Worker nach dem Sprechende. */
async function fakeRecognition(page: Page): Promise<void> {
  await page.addInitScript(() => {
    type Listener = ((event: { data: unknown }) => void) | null;
    const w = window as unknown as {
      gpSay: (text: string) => void;
      gpVoiceWorker: { onmessage: Listener } | null;
    };
    w.gpVoiceWorker = null;
    const RealWorker = window.Worker;
    class FakeVoiceWorker {
      onmessage: Listener = null;
      onerror: ((event: unknown) => void) | null = null;
      constructor() {
        w.gpVoiceWorker = this;
      }
      postMessage(message: { type: string }) {
        if (message.type === 'load')
          setTimeout(() =>
            this.onmessage?.({ data: { type: 'ready', loadMs: 1, benchmarkMs: 10 } }),
          );
      }
      terminate() {
        // nichts zu beenden
      }
      addEventListener() {
        // nur onmessage
      }
      removeEventListener() {
        // nur onmessage
      }
    }
    window.Worker = function (url: string | URL, options?: WorkerOptions) {
      if (options?.name === 'gp-voice') return new FakeVoiceWorker() as unknown as Worker;
      return new RealWorker(url, options);
    } as unknown as typeof Worker;
    w.gpSay = (text: string) =>
      w.gpVoiceWorker?.onmessage?.({ data: { type: 'text', text, ms: 0 } });

    // Mikrofon und AudioWorklet ohne Ton: nur die Verdrahtung, die der Dienst aufbaut
    navigator.mediaDevices.getUserMedia = () => Promise.resolve(new MediaStream());
    AudioWorklet.prototype.addModule = () => Promise.resolve();
    AudioContext.prototype.createMediaStreamSource = function () {
      return { connect: (node: unknown) => node } as unknown as MediaStreamAudioSourceNode;
    };
    window.AudioWorkletNode = class {
      port = {
        postMessage() {
          // kein Ton
        },
      };
      connect(node: unknown) {
        return node;
      }
      disconnect() {
        // nichts verbunden
      }
    } as unknown as typeof AudioWorkletNode;
  });
}

/** Ein geladenes Sprachpaket ohne Dateien und eingeschaltete Sprachbefehle auf diesem Gerät. */
async function installPackage(page: Page): Promise<void> {
  await page.evaluate(async () => {
    const cache = await caches.open('gp-voice');
    const pkg = {
      version: 'e2e',
      worker: '/voice/e2e-worker.js',
      worklet: '/voice/e2e-worklet.js',
      ortMjs: '/voice/ort.mjs',
      ortWasm: '/voice/ort.wasm',
      modelPath: '/voice/models/',
      whisper: 'onnx-community/whisper-tiny',
      whisperDtype: 'q8',
      vad: 'onnx-community/silero-vad',
      files: [],
    };
    await cache.put(
      '/voice/installed.json',
      new Response(JSON.stringify(pkg), { headers: { 'Content-Type': 'application/json' } }),
    );
    const device = JSON.parse(localStorage.getItem('gp.device') ?? '{}') as Record<string, unknown>;
    localStorage.setItem(
      'gp.device',
      JSON.stringify({ ...device, voiceEnabled: true, voiceListen: true, voiceTooSlow: false }),
    );
  });
}

/** Bibliothek spiegeln und einen Plan mit diesen Übungen anlegen (wie in workout.e2e.ts). */
async function createPlan(page: Page, queries: string[]): Promise<string> {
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
  for (const query of queries) {
    await sheet.getByRole('searchbox', { name: 'Übungen suchen' }).fill(query);
    const first = sheet.getByTestId('picker-list').getByRole('button').first();
    await expect(first).toContainText(query);
    await first.click();
  }
  await sheet.getByTestId('picker-done').click();
  await expect(sheet).toBeHidden();
  await page.getByTestId('plan-save').click();
  await expect(page).toHaveURL(/\/plans$/);
  return name;
}

/**
 * Spricht einen Befehl und misst die Zeit bis zur Bestätigung: vom erkannten Text bis zum nächsten Bild nach der
 * Änderung des Bestätigungsbands.
 */
function say(page: Page, text: string): Promise<number> {
  return page.evaluate(
    (spoken) =>
      new Promise<number>((resolve, reject) => {
        const region = document.querySelector('.band-region');
        if (!region) return reject(new Error('Kein Bestätigungsband'));
        const start = performance.now();
        const observer = new MutationObserver(() => {
          observer.disconnect();
          requestAnimationFrame(() => resolve(performance.now() - start));
        });
        observer.observe(region, { subtree: true, childList: true, characterData: true });
        setTimeout(() => {
          observer.disconnect();
          reject(new Error(`Keine Bestätigung für „${spoken}“`));
        }, 5000);
        (window as unknown as { gpSay: (text: string) => void }).gpSay(spoken);
      }),
    text,
  );
}

/** Eingabewege der Sätze im lokalen Stand des aktiven Trainings. */
function storedInputs(page: Page): Promise<string[]> {
  return page.evaluate(async () => {
    const names = (await indexedDB.databases())
      .map((db) => db.name ?? '')
      .filter((name) => name.startsWith('gymprint-data-'));
    for (const name of names) {
      const db = await new Promise<IDBDatabase>((resolve, reject) => {
        const request = indexedDB.open(name);
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
      });
      if (!db.objectStoreNames.contains('active-workout')) continue;
      const rows = await new Promise<
        { state?: { exercises: { loggedSets: { inputMethod: string }[] }[] } }[]
      >((resolve, reject) => {
        const request = db.transaction('active-workout').objectStore('active-workout').getAll();
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
      });
      db.close();
      const state = rows[0]?.state;
      if (state)
        return state.exercises.flatMap((exercise) =>
          exercise.loggedSets.map((set) => set.inputMethod),
        );
    }
    return [];
  });
}

test.describe('Grundbefehle per Sprache (#74)', () => {
  test('erfasst ein Training mit 5 Übungen und 15 Sätzen im Flugmodus nur per Sprache', async ({
    browser,
  }) => {
    test.slow();
    const { context, page } = await signInOtherPerson(browser);
    await fakeRecognition(page);
    await page.reload();
    await waitForServiceWorker(page);
    await installPackage(page);
    const plan = await createPlan(page, [
      'Kniebeuge',
      'Bankdrücken',
      'Rudern',
      'Beinpresse',
      'Bizepscurl',
    ]);

    // Ab hier ohne Netz (Flugmodus)
    await context.setOffline(true);
    await page
      .getByTestId('plan-list')
      .getByRole('link', { name: `${plan} starten` })
      .click();
    await expect(page).toHaveURL(/\/workout$/);
    await expect(page.getByTestId('voice-mic')).toContainText('hört zu');
    await expect(page.getByTestId('voice-note')).toHaveText('Nur Grundbefehle');
    const progress = page.getByRole('progressbar', { name: 'Fortschritt' });
    await expect(progress).toHaveAttribute('aria-valuetext', '0 von 15 Sätzen');
    const band = page.getByTestId('confirm-band');
    const times: number[] = [];

    // Erster Satz: falsch verstanden („800 Kilo“) → Rückfrage, „Ja“ speichert, „Rückgängig“ korrigiert
    await say(page, 'Satz fertig, 800 Kilo, 8');
    await expect(band).toContainText('800 kg?');
    await expect(page.getByRole('button', { name: 'Ja' })).toBeVisible();
    await expect(progress).toHaveAttribute('aria-valuetext', '0 von 15 Sätzen');
    await say(page, 'Ja');
    await expect(band).toContainText('Satz 1 · 800 kg × 8');
    await expect(progress).toHaveAttribute('aria-valuetext', '1 von 15 Sätzen');
    await say(page, 'Rückgängig');
    await expect(band).toContainText('Rückgängig gemacht');
    await expect(progress).toHaveAttribute('aria-valuetext', '0 von 15 Sätzen');

    // Gespräche verwirft schon der Vorfilter, ohne Anzeige
    await page.evaluate(() =>
      (window as unknown as { gpSay: (text: string) => void }).gpSay('Kannst du mal kurz helfen?'),
    );
    await expect(page.getByTestId('voice-text')).not.toContainText('helfen');

    // Nicht Verstandenes: Hinweis mit Befehlsübersicht, nichts gespeichert
    await say(page, 'Das war ein schwerer Satz');
    await expect(band).toContainText('Nicht verstanden');
    await expect(band.getByRole('button', { name: 'Befehle' })).toBeVisible();

    const commands = [
      'Satz fertig',
      'Acht Wiederholungen',
      'Fertig',
      'Wie geplant',
      'Plus zweieinhalb',
      'Satz fertig',
    ];
    for (let set = 1; set <= 15; set++) {
      // Werte ändern und abschließen im Wechsel; die Pause wird per Sprache übersprungen
      const command = commands[(set - 1) % commands.length]!;
      if (command === 'Acht Wiederholungen' || command === 'Plus zweieinhalb') {
        await say(page, command);
        // Abseits der Gewichtsschritte des Geräts (z. B. Kurzhanteln in 2 kg) fragt die App nach
        if ((await band.textContent())?.includes('?')) await say(page, 'Ja');
        await expect(band).toContainText('Jetzt:');
        times.push(await say(page, 'Fertig'));
      } else {
        times.push(await say(page, command));
      }
      await expect(progress).toHaveAttribute('aria-valuetext', `${set} von 15 Sätzen`);
      await expect(band).toContainText(/Satz \d · /);
      if (set < 15 && (await page.getByTestId('rest-skip').count()) > 0) {
        await say(page, 'Pause überspringen');
        await expect(band).toContainText('Pause übersprungen');
      }
    }
    expect(Math.max(...times)).toBeLessThan(1500);
    test.info().annotations.push({
      type: 'Sprechende bis Bestätigung',
      description: `max. ${Math.round(Math.max(...times))} ms, Mittel ${Math.round(times.reduce((a, b) => a + b, 0) / times.length)} ms`,
    });
    const inputs = await storedInputs(page);
    expect(inputs).toHaveLength(15);
    expect(new Set(inputs)).toEqual(new Set(['voice']));

    // Beenden fragt immer nach (FA-VOICE-02)
    await say(page, 'Training beenden');
    const sheet = page.getByRole('dialog', { name: 'Training beenden?' });
    await expect(sheet).toBeVisible();
    await sheet.getByRole('button', { name: 'Training speichern' }).click();
    await expect(page).toHaveURL(/\/result\/[0-9a-f-]{36}$/);
    await expect(page.getByTestId('result-sets')).toHaveText('15');
    await context.close();
  });
});
