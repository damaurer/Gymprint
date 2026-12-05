import { DOCUMENT, DestroyRef, Injectable, computed, effect, inject, signal } from '@angular/core';
import { Subject } from 'rxjs';

import { DeviceSettingsService } from '../settings/device-settings.service';
import { prefilter } from './prefilter';
import { VoiceMuteService } from './voice-mute.service';
import { VoicePackage } from './voice-package';
import { VoicePackageService } from './voice-package.service';
import {
  DICTATION_MAX_SECONDS,
  TOO_SLOW_BENCHMARK_MS,
  VoiceLanguage,
  VoiceWorkerEvent,
  VoiceWorkerRequest,
  dictationPrompt,
  voicePrompt,
} from './voice-protocol';

/**
 * Zusammenhang einer Erkennung: Sprache und Übungen des laufenden Trainings (Anfangskontext, Vorfilter); bei der
 * Spracheingabe (#114) Begriffe des Kontexts (z. B. Übungen der eigenen Pläne).
 */
export interface VoiceContext {
  readonly language: VoiceLanguage;
  readonly exerciseNames: readonly string[];
}

/** Ein erkannter Text; beim Zuhören nur, was der Vorfilter durchlässt. Ausgewertet im Training (#74). */
export interface VoiceText {
  readonly text: string;
  /** `dictate`: Spracheingabe in Chat oder Erstgespräch (#114), nie ein Befehl. */
  readonly source: 'listen' | 'record' | 'dictate';
  /** Millisekunden vom Sprechende bis zum Text. */
  readonly ms: number;
}

export type VoiceEngineState = 'idle' | 'loading' | 'ready' | 'error';
/**
 * `listening`: Zuhören läuft; `recording`: Sprechtaste gedrückt bzw. Spracheingabe läuft (`mode`); `denied`: Mikrofon
 * nicht freigegeben.
 */
export type VoiceMicState = 'off' | 'starting' | 'listening' | 'recording' | 'denied' | 'error';

interface Capture {
  readonly context: AudioContext;
  readonly stream: MediaStream;
  readonly node: AudioWorkletNode;
  /** Pegel für die Anzeige der Spracheingabe (#114); fehlt, wo der Browser keinen Analyser hat. */
  readonly analyser: AnalyserNode | null;
}

type RequestMode = 'listen' | 'record' | 'dictate';

interface Request {
  readonly mode: RequestMode;
  readonly context: VoiceContext;
}

/** Abstand der Pegelmessung während einer Aufnahme. */
const LEVEL_INTERVAL_MS = 100;

/**
 * Spracherkennung auf dem Gerät (FA-VOICE-01, -01a, -06, NFA-13, #73, ADR 0046). Startet den Sprach-Worker aus dem
 * geladenen Sprachpaket, nimmt das Mikrofon nur während des Zuhörens, der Sprechtaste bzw. der Spracheingabe in Chat
 * und Erstgespräch (#114, ADR 0087) und nur bei sichtbarer Seite, und gibt erkannte Texte über `texts` weiter. Ton geht nur vom AudioWorklet in den Worker, wird nie
 * gespeichert und verlässt das Gerät nie. Beim Zuhören verwirft der Vorfilter alles, was kein Befehl ist, ohne
 * Anzeige.
 */
@Injectable({ providedIn: 'root' })
export class VoiceRecognitionService {
  private readonly document = inject(DOCUMENT);
  private readonly window = this.document.defaultView;
  private readonly packages = inject(VoicePackageService);
  private readonly device = inject(DeviceSettingsService);
  private readonly mute = inject(VoiceMuteService);

  /** Ob der Browser alles mitbringt (Mikrofon, AudioWorklet, Worker, Cache Storage). */
  readonly supported =
    !!this.window?.navigator.mediaDevices?.getUserMedia &&
    typeof this.window.AudioWorkletNode === 'function' &&
    typeof this.window.Worker === 'function' &&
    !!this.window.caches;
  readonly engine = signal<VoiceEngineState>('idle');
  readonly mic = signal<VoiceMicState>('off');
  /** Sprachaktivität erkannt (ruhiges Pulsieren der Mikrofonfläche). */
  readonly speaking = signal(false);
  /** Letzter durchgelassener Text für die Anzeige über der Mikrofonfläche. */
  readonly lastText = signal<VoiceText | null>(null);
  /** Seite sichtbar; verborgen oder gesperrt wird nie zugehört (FA-VOICE-01). */
  readonly visible = signal(this.document.visibilityState !== 'hidden');
  /** Bereit: Sprachbefehle an, Paket geladen, Gerät schnell genug. */
  readonly available = computed(
    () =>
      this.supported &&
      this.device.voiceEnabled() &&
      !!this.packages.installed() &&
      !this.device.voiceTooSlow(),
  );
  /**
   * Spracheingabe in Chat und Erstgespräch möglich (#114): Paket geladen und Gerät schnell genug; anders als
   * Sprachbefehle unabhängig vom Schalter „Sprachbefehle“.
   */
  readonly dictationAvailable = computed(
    () => this.supported && !!this.packages.installed() && !this.device.voiceTooSlow(),
  );
  /** Pegel der laufenden Aufnahme zwischen 0 und 1 (Pegelbalken der Spracheingabe, #114). */
  readonly level = signal(0);

  /** Zuhören im Training per Tippen pausiert (gilt, bis wieder getippt wird). */
  readonly paused = signal(false);
  /** Eine Rückfrage wartet auf „Ja“ oder „Nein“ (#74); der Vorfilter lässt Antworten dann durch. */
  readonly expectsAnswer = signal(false);
  /** Was gerade gewünscht ist: Zuhören, Sprechtaste, Spracheingabe oder nichts. */
  readonly mode = computed(() => this.request()?.mode ?? null);

  private readonly textSubject = new Subject<VoiceText>();
  /** Erkannte Texte (das Training wertet sie aus, #74). */
  readonly texts = this.textSubject.asObservable();

  private worker: Worker | null = null;
  private workerVersion: string | null = null;
  private loading: Promise<boolean> | null = null;
  private capture: Capture | null = null;
  private starting: Promise<void> | null = null;
  private readonly request = signal<Request | null>(null);
  /** Sprechtaste losgelassen bzw. Spracheingabe beendet: der Text dieser Aufnahme kommt erst danach. */
  private pendingRecord: Request | null = null;
  private activeMode: Request | null = null;
  /** Zuhören im Training, das eine Spracheingabe unterbrochen hat; geht danach weiter. */
  private resume: Request | null = null;
  private levelTimer: ReturnType<typeof setInterval> | null = null;

  constructor() {
    const onVisibility = () => this.visible.set(this.document.visibilityState !== 'hidden');
    this.document.addEventListener('visibilitychange', onVisibility);
    // Mikrofon nur, solange gewünscht, sichtbar und verfügbar
    effect(() => {
      const request = this.request();
      const active = !!request && this.visible() && this.allowed(request.mode);
      if (active) void this.startCapture(request);
      else void this.stopCapture();
    });
    effect(() => {
      const muted = this.mute.muted();
      if (muted) this.post({ type: 'mute', ms: muted.ms });
    });
    inject(DestroyRef).onDestroy(() => {
      this.document.removeEventListener('visibilitychange', onVisibility);
      void this.stopCapture();
      this.worker?.terminate();
    });
  }

  /** Durchgehend zuhören (im Training); während einer Spracheingabe erst danach. */
  listen(context: VoiceContext): void {
    const request: Request = { mode: 'listen', context };
    if (this.request()?.mode === 'dictate') this.resume = request;
    else this.request.set(request);
  }

  /** Sprechtaste: aufnehmen bis `stop`; der Text kommt danach ohne Vorfilter. */
  record(context: VoiceContext): void {
    this.resume = null;
    this.request.set({ mode: 'record', context });
  }

  /** Zuhören bzw. Sprechtaste beenden und das Mikrofon freigeben; eine laufende Spracheingabe bleibt. */
  stop(): void {
    if (this.request()?.mode === 'dictate') {
      this.resume = null;
      return;
    }
    this.request.set(null);
  }

  /**
   * Spracheingabe in Chat und Erstgespräch (#114): aufnehmen bis `endDictation`, höchstens 60 s; der Text kommt
   * danach mit `source: 'dictate'` und ohne Vorfilter. Zuhören im Training pausiert so lange.
   */
  dictate(context: VoiceContext): void {
    const current = this.request();
    if (current?.mode === 'listen') this.resume = current;
    this.request.set({ mode: 'dictate', context });
  }

  /** Spracheingabe beenden; ein unterbrochenes Zuhören im Training geht weiter. */
  endDictation(): void {
    if (this.request()?.mode !== 'dictate') return;
    // Der Text kommt nach dem Stopp; er gehört schon jetzt zu dieser Aufnahme
    if (this.activeMode?.mode === 'dictate') this.pendingRecord = this.activeMode;
    const resume = this.resume;
    this.resume = null;
    this.request.set(resume);
  }

  private allowed(mode: RequestMode): boolean {
    return mode === 'dictate' ? this.dictationAvailable() : this.available();
  }

  /**
   * Lädt den Worker aus dem geladenen Paket (einmal je Fassung) und misst die Geschwindigkeit. Ist das Gerät zu
   * langsam, merkt es sich das (FA-VOICE-06); `false`, wenn nichts geladen werden konnte.
   */
  ensureEngine(): Promise<boolean> {
    const pkg = this.packages.installed();
    if (!pkg || !this.supported) return Promise.resolve(false);
    if (this.worker && this.workerVersion === pkg.version && this.engine() === 'ready')
      return Promise.resolve(true);
    this.loading ??= this.load(pkg).finally(() => (this.loading = null));
    return this.loading;
  }

  private load(pkg: VoicePackage): Promise<boolean> {
    this.worker?.terminate();
    // Der Port des Mikrofons gehörte dem alten Worker: neu öffnen, damit der neue Worker Ton bekommt
    void this.release();
    this.engine.set('loading');
    const worker = new Worker(pkg.worker, { type: 'module', name: 'gp-voice' });
    this.worker = worker;
    this.workerVersion = pkg.version;
    return new Promise<boolean>((resolve) => {
      worker.onmessage = ({ data }: MessageEvent<VoiceWorkerEvent>) => {
        if (data.type === 'ready') {
          this.device.voiceTooSlow.set(data.benchmarkMs > TOO_SLOW_BENCHMARK_MS);
          this.engine.set('ready');
          resolve(true);
        } else if (data.type === 'error' && this.engine() === 'loading') {
          this.engine.set('error');
          resolve(false);
        } else {
          this.onEvent(data);
        }
      };
      worker.onerror = () => {
        this.engine.set('error');
        resolve(false);
      };
      this.post({
        type: 'load',
        modelPath: pkg.modelPath,
        whisper: pkg.whisper,
        whisperDtype: pkg.whisperDtype,
        vad: pkg.vad,
        ortMjs: pkg.ortMjs,
        ortWasm: pkg.ortWasm,
      });
    });
  }

  private onEvent(event: VoiceWorkerEvent): void {
    let request = this.request();
    // Text einer beendeten Aufnahme gehört zu ihr, auch wenn inzwischen wieder zugehört wird
    if (event.type === 'text' && (event.record || !request) && this.pendingRecord) {
      request = this.pendingRecord;
      this.pendingRecord = null;
    }
    if (event.type === 'speech') {
      this.speaking.set(event.active);
    } else if (event.type === 'text' && request) {
      // Leer (zu kurze Aufnahme) zählt nur für die Spracheingabe, die sonst auf ein Ergebnis wartet
      if (!event.text && request.mode !== 'dictate') return;
      // Zuhören: was kein möglicher Befehl ist, wird hier verworfen, ohne Anzeige und ohne Weitergabe
      if (
        request.mode === 'listen' &&
        !prefilter(event.text, { ...request.context, expectsAnswer: this.expectsAnswer() })
      )
        return;
      const text: VoiceText = { text: event.text, source: request.mode, ms: event.ms };
      // Die Anzeige über der Mikrofonfläche gehört dem Training, nicht der Spracheingabe
      if (request.mode !== 'dictate') this.lastText.set(text);
      this.textSubject.next(text);
    }
  }

  private async startCapture(request: Request): Promise<void> {
    await this.starting;
    if (this.request() !== request) return;
    const run = this.openCapture(request);
    this.starting = run;
    await run;
  }

  private async openCapture(request: Request): Promise<void> {
    if (!(await this.ensureEngine())) {
      this.mic.set('error');
      return;
    }
    // Inzwischen zu langsam gemessen, beendet, geändert oder verborgen
    if (this.request() !== request || !this.allowed(request.mode) || !this.visible()) return;
    const pkg = this.packages.installed();
    if (!pkg) return;
    if (!this.capture) {
      this.mic.set('starting');
      try {
        this.capture = await this.openMicrophone(pkg.worklet);
      } catch (error) {
        this.mic.set(
          error instanceof DOMException && error.name === 'NotAllowedError' ? 'denied' : 'error',
        );
        return;
      }
    }
    if (this.request() !== request || !this.visible()) {
      // Nicht `stopCapture`: das wartet auf `starting`, also auf diesen Lauf selbst, und gäbe das Mikrofon nie frei
      await this.release();
      return;
    }
    // Wechsel ohne Freigabe des Mikrofons (Spracheingabe ↔ Zuhören): die beendete Aufnahme erst noch erkennen
    const previous = this.activeMode;
    if (previous && previous.mode !== 'listen' && previous !== request) {
      this.pendingRecord = previous;
      this.post({ type: 'stop' });
    }
    const language = request.context.language;
    if (request.mode === 'dictate') {
      const prompt = dictationPrompt(language, request.context.exerciseNames);
      this.post({ type: 'record', language, prompt, maxSeconds: DICTATION_MAX_SECONDS });
    } else {
      const prompt = voicePrompt(language, request.context.exerciseNames);
      this.post({ type: request.mode, language, prompt });
    }
    this.activeMode = request;
    this.mic.set(request.mode === 'listen' ? 'listening' : 'recording');
    if (request.mode !== 'listen') this.measureLevel();
  }

  /** Pegel aus dem Analyser, nur während einer Aufnahme; nur eine Zahl, kein Ton wird festgehalten. */
  private measureLevel(): void {
    this.stopLevel();
    const analyser = this.capture?.analyser;
    if (!analyser) return;
    const samples = new Float32Array(analyser.fftSize);
    this.levelTimer = setInterval(() => {
      analyser.getFloatTimeDomainData(samples);
      let sum = 0;
      for (const value of samples) sum += value * value;
      // Effektivwert, gespreizt: normales Sprechen liegt bei rund 0,05 bis 0,2
      this.level.set(Math.min(1, Math.sqrt(sum / samples.length) * 6));
    }, LEVEL_INTERVAL_MS);
  }

  private stopLevel(): void {
    if (this.levelTimer !== null) clearInterval(this.levelTimer);
    this.levelTimer = null;
    this.level.set(0);
  }

  private async openMicrophone(worklet: string): Promise<Capture> {
    const media = this.window!.navigator.mediaDevices;
    const stream = await media.getUserMedia({
      audio: {
        channelCount: 1,
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      },
    });
    const context = new AudioContext();
    try {
      await context.audioWorklet.addModule(worklet);
      const source = context.createMediaStreamSource(stream);
      const node = new AudioWorkletNode(context, 'gp-voice-capture', { numberOfOutputs: 1 });
      const channel = new MessageChannel();
      node.port.postMessage({ port: channel.port1 }, [channel.port1]);
      this.post({ type: 'port', port: channel.port2 }, [channel.port2]);
      // Stumm an den Ausgang, damit der Browser den Knoten verarbeitet
      const silent = context.createGain();
      silent.gain.value = 0;
      source.connect(node).connect(silent).connect(context.destination);
      const analyser =
        typeof context.createAnalyser === 'function' ? context.createAnalyser() : null;
      if (analyser) {
        analyser.fftSize = 1024;
        source.connect(analyser);
      }
      return { context, stream, node, analyser };
    } catch (error) {
      stream.getTracks().forEach((track) => track.stop());
      void context.close();
      throw error;
    }
  }

  private async stopCapture(): Promise<void> {
    await this.starting;
    await this.release();
  }

  /** Gibt das Mikrofon frei, ohne auf einen laufenden Start zu warten. */
  private async release(): Promise<void> {
    const active = this.activeMode;
    if (active && active.mode !== 'listen' && this.request() !== active)
      this.pendingRecord = active;
    this.activeMode = null;
    this.post({ type: 'stop' });
    this.stopLevel();
    this.speaking.set(false);
    const capture = this.capture;
    this.capture = null;
    if (capture) {
      capture.node.disconnect();
      capture.stream.getTracks().forEach((track) => track.stop());
      await capture.context.close().catch(() => undefined);
    }
    if (this.mic() !== 'denied') this.mic.set('off');
  }

  private post(message: VoiceWorkerRequest, transfer: Transferable[] = []): void {
    this.worker?.postMessage(message, transfer);
  }
}
