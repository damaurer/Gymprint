import { type Page } from '@playwright/test';

import { expect } from './fixtures';

/** Gemeinsame Hilfen der Sprach-Tests (#74, #113): Fake-Erkennung, Sprachpaket, Plan, Sprechen mit Zeitmessung. */

/** Erkennung ohne Modell: `window.gpSay(text)` liefert einen erkannten Text wie der Worker nach dem Sprechende. */
export async function fakeRecognition(page: Page): Promise<void> {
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
export async function installPackage(page: Page): Promise<void> {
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
export async function createPlan(page: Page, queries: string[]): Promise<string> {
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
    const first = sheet.getByTestId('picker-list').getByTestId('picker-row').first();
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
export function say(page: Page, text: string): Promise<number> {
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
export function storedInputs(page: Page): Promise<string[]> {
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
