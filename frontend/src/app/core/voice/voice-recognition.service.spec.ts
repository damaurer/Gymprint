import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

import { DeviceSettingsService } from '../settings/device-settings.service';
import { VoicePackageService } from './voice-package.service';
import type { VoiceWorkerRequest } from './voice-protocol';
import { VoiceRecognitionService } from './voice-recognition.service';

/** Sprach-Worker ohne Modell: merkt sich die Nachrichten und meldet auf Wunsch „bereit“. */
class FakeWorker {
  static last: FakeWorker | null = null;
  readonly messages: VoiceWorkerRequest[] = [];
  onmessage: ((event: MessageEvent) => void) | null = null;
  onerror: (() => void) | null = null;
  terminated = false;

  constructor() {
    FakeWorker.last = this;
  }

  postMessage(message: VoiceWorkerRequest): void {
    this.messages.push(message);
    if (message.type === 'load')
      queueMicrotask(() =>
        this.onmessage?.({ data: { type: 'ready', loadMs: 1, benchmarkMs: 500 } } as MessageEvent),
      );
  }

  terminate(): void {
    this.terminated = true;
  }
}

class FakeAudioContext {
  static count = 0;
  readonly audioWorklet = { addModule: async () => undefined };
  readonly destination = {};
  closed = false;

  constructor() {
    FakeAudioContext.count++;
  }

  createMediaStreamSource() {
    return { connect: (node: unknown) => node };
  }

  createGain() {
    return { gain: { value: 1 }, connect: (node: unknown) => node };
  }

  async close(): Promise<void> {
    this.closed = true;
  }
}

class FakeAudioWorkletNode {
  readonly port = { postMessage: () => undefined };
  connect(node: unknown) {
    return node;
  }
  readonly disconnect = vi.fn();
}

interface Microphone {
  readonly track: { stop: ReturnType<typeof vi.fn> };
  resolve(): void;
}

/** `getUserMedia` wartet wie die Rückfrage des Browsers, bis der Test sie beantwortet. */
function fakeMicrophone(): { grants: Microphone[]; getUserMedia: () => Promise<MediaStream> } {
  const grants: Microphone[] = [];
  return {
    grants,
    getUserMedia: () =>
      new Promise<MediaStream>((resolve) => {
        const track = { stop: vi.fn() };
        grants.push({
          track,
          resolve: () => resolve({ getTracks: () => [track] } as unknown as MediaStream),
        });
      }),
  };
}

async function flush(): Promise<void> {
  for (let i = 0; i < 20; i++) await new Promise((resolve) => setTimeout(resolve));
  TestBed.tick();
}

describe('VoiceRecognitionService (#73)', () => {
  let microphone: ReturnType<typeof fakeMicrophone>;

  beforeEach(() => {
    microphone = fakeMicrophone();
    FakeWorker.last = null;
    FakeAudioContext.count = 0;
    vi.stubGlobal('Worker', FakeWorker);
    vi.stubGlobal('AudioContext', FakeAudioContext);
    vi.stubGlobal('AudioWorkletNode', FakeAudioWorkletNode);
    vi.stubGlobal('caches', {});
    Object.defineProperty(navigator, 'mediaDevices', {
      configurable: true,
      value: { getUserMedia: microphone.getUserMedia },
    });
    TestBed.configureTestingModule({
      providers: [
        {
          provide: DeviceSettingsService,
          useValue: { voiceEnabled: signal(true), voiceTooSlow: signal(false) },
        },
        {
          provide: VoicePackageService,
          useValue: {
            installed: signal({
              version: 'v1',
              worker: '/voice/runtime/w.js',
              worklet: '/voice/runtime/l.js',
              modelPath: '/voice/models/',
            }),
          },
        },
      ],
    });
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    Reflect.deleteProperty(navigator, 'mediaDevices');
  });

  const context = { language: 'de' as const, exerciseNames: ['Kniebeuge'] };

  it('listens with the microphone and releases it on stop', async () => {
    const voice = TestBed.inject(VoiceRecognitionService);
    voice.listen(context);
    await flush();
    microphone.grants[0].resolve();
    await flush();
    expect(voice.mic()).toBe('listening');
    expect(FakeWorker.last!.messages.map((m) => m.type)).toContain('listen');

    voice.stop();
    await flush();
    expect(voice.mic()).toBe('off');
    expect(microphone.grants[0].track.stop).toHaveBeenCalled();
  });

  it('releases the microphone when stopped while the browser still asks for it', async () => {
    const voice = TestBed.inject(VoiceRecognitionService);
    voice.listen(context);
    await flush();
    expect(voice.mic()).toBe('starting');
    voice.stop();
    await flush();
    // Freigabe kommt erst nach dem Beenden: das Mikrofon darf nicht offen bleiben
    microphone.grants[0].resolve();
    await flush();
    expect(microphone.grants[0].track.stop).toHaveBeenCalled();
    expect(voice.mic()).toBe('off');

    // Und danach geht es wieder
    voice.listen(context);
    await flush();
    microphone.grants[1].resolve();
    await flush();
    expect(voice.mic()).toBe('listening');
  });

  it('never opens the microphone for a hidden page', async () => {
    const voice = TestBed.inject(VoiceRecognitionService);
    voice.visible.set(false);
    voice.listen(context);
    await flush();
    expect(microphone.grants).toHaveLength(0);
    expect(voice.mic()).toBe('off');
  });

  it('reopens the microphone for a new worker after an update of the package', async () => {
    const packages = TestBed.inject(VoicePackageService) as unknown as {
      installed: ReturnType<typeof signal<object>>;
    };
    const voice = TestBed.inject(VoiceRecognitionService);
    voice.listen(context);
    await flush();
    microphone.grants[0].resolve();
    await flush();
    const first = FakeWorker.last!;

    packages.installed.set({ ...packages.installed(), version: 'v2' });
    voice.listen({ ...context, exerciseNames: ['Kreuzheben'] });
    await flush();
    const second = FakeWorker.last!;
    expect(second).not.toBe(first);
    expect(first.terminated).toBe(true);
    // Der neue Worker bekommt einen eigenen Port; der alte Ton geht ins Leere
    microphone.grants[1]?.resolve();
    await flush();
    expect(microphone.grants[0].track.stop).toHaveBeenCalled();
    expect(second.messages.map((m) => m.type)).toEqual(['load', 'port', 'listen']);
    expect(voice.mic()).toBe('listening');
  });

  /** Meldet ein Ereignis des Workers wie nach einer Erkennung. */
  function emit(data: object): void {
    FakeWorker.last!.onmessage?.({ data } as MessageEvent);
  }

  describe('Spracheingabe (#114)', () => {
    it('records up to 60 s with the dictation prompt and hands the text over as dictation only', async () => {
      const device = TestBed.inject(DeviceSettingsService) as unknown as {
        voiceEnabled: ReturnType<typeof signal<boolean>>;
      };
      // Sprachbefehle aus: die Spracheingabe braucht nur das Modell
      device.voiceEnabled.set(false);
      const voice = TestBed.inject(VoiceRecognitionService);
      const texts: string[] = [];
      voice.texts.subscribe((text) => texts.push(`${text.source}:${text.text}`));
      voice.dictate({ language: 'de', exerciseNames: ['Bankdrücken'] });
      await flush();
      microphone.grants[0].resolve();
      await flush();
      expect(voice.mic()).toBe('recording');
      expect(voice.mode()).toBe('dictate');
      const record = FakeWorker.last!.messages.find((m) => m.type === 'record');
      expect(record).toMatchObject({ type: 'record', language: 'de', maxSeconds: 60 });
      expect(record && 'prompt' in record && record.prompt).toContain('Muskelaufbau');
      expect(record && 'prompt' in record && record.prompt).toContain('Bankdrücken');

      voice.endDictation();
      await flush();
      expect(FakeWorker.last!.messages.at(-1)?.type).toBe('stop');
      expect(microphone.grants[0].track.stop).toHaveBeenCalled();
      emit({ type: 'text', text: 'Ich will Muskeln aufbauen', ms: 300, record: true });
      expect(texts).toEqual(['dictate:Ich will Muskeln aufbauen']);
      // Die Anzeige im Training bleibt unberührt
      expect(voice.lastText()).toBeNull();
    });

    it('pauses listening in a workout and resumes it afterwards, keeping the dictated text apart', async () => {
      const voice = TestBed.inject(VoiceRecognitionService);
      const texts: string[] = [];
      voice.texts.subscribe((text) => texts.push(`${text.source}:${text.text}`));
      voice.listen(context);
      await flush();
      microphone.grants[0].resolve();
      await flush();
      expect(voice.mic()).toBe('listening');

      voice.dictate({ language: 'de', exerciseNames: [] });
      await flush();
      expect(voice.mode()).toBe('dictate');
      expect(FakeWorker.last!.messages.at(-1)?.type).toBe('record');
      // Das Training meldet weiter „zuhören“: das wartet, bis die Spracheingabe fertig ist
      voice.listen(context);
      await flush();
      expect(voice.mode()).toBe('dictate');

      voice.endDictation();
      await flush();
      expect(voice.mode()).toBe('listen');
      const types = FakeWorker.last!.messages.map((m) => m.type);
      expect(types.slice(-2)).toEqual(['stop', 'listen']);
      // Der Text der beendeten Aufnahme kommt erst jetzt und gehört zur Spracheingabe, nicht zum Training
      emit({ type: 'text', text: 'Wie viele Sätze?', ms: 200, record: true });
      emit({ type: 'text', text: 'Satz fertig', ms: 200 });
      expect(texts).toEqual(['dictate:Wie viele Sätze?', 'listen:Satz fertig']);
    });

    it('reports an empty result to the dictation only', async () => {
      const voice = TestBed.inject(VoiceRecognitionService);
      const texts: string[] = [];
      voice.texts.subscribe((text) => texts.push(`${text.source}:${text.text}`));
      voice.record(context);
      await flush();
      microphone.grants[0].resolve();
      await flush();
      voice.stop();
      await flush();
      emit({ type: 'text', text: '', ms: 0, record: true });
      expect(texts).toEqual([]);

      voice.dictate({ language: 'de', exerciseNames: [] });
      await flush();
      microphone.grants[1].resolve();
      await flush();
      voice.endDictation();
      await flush();
      emit({ type: 'text', text: '', ms: 0, record: true });
      expect(texts).toEqual(['dictate:']);
    });
  });
});
