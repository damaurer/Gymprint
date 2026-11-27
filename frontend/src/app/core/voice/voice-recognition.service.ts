import { DOCUMENT, DestroyRef, Injectable, computed, effect, inject, signal } from '@angular/core';
import { Subject } from 'rxjs';

import { DeviceSettingsService } from '../settings/device-settings.service';
import { prefilter } from './prefilter';
import { VoiceMuteService } from './voice-mute.service';
import { VoicePackage } from './voice-package';
import { VoicePackageService } from './voice-package.service';
import {
  TOO_SLOW_BENCHMARK_MS,
  VoiceLanguage,
  VoiceWorkerEvent,
  VoiceWorkerRequest,
  voicePrompt,
} from './voice-protocol';

/** Zusammenhang einer Erkennung: Sprache und Übungen des laufenden Trainings (Anfangskontext, Vorfilter). */
export interface VoiceContext {
  readonly language: VoiceLanguage;
  readonly exerciseNames: readonly string[];
}

/** Ein erkannter Text; beim Zuhören nur, was der Vorfilter durchlässt. Ausgewertet im Training (#74). */
export interface VoiceText {
  readonly text: string;
  readonly source: 'listen' | 'record';
  /** Millisekunden vom Sprechende bis zum Text. */
  readonly ms: number;
}

export type VoiceEngineState = 'idle' | 'loading' | 'ready' | 'error';
/** `listening`: Zuhören läuft; `recording`: Sprechtaste gedrückt; `denied`: Mikrofon nicht freigegeben. */
export type VoiceMicState = 'off' | 'starting' | 'listening' | 'recording' | 'denied' | 'error';

interface Capture {
  readonly context: AudioContext;
  readonly stream: MediaStream;
  readonly node: AudioWorkletNode;
}

interface Request {
  readonly mode: 'listen' | 'record';
  readonly context: VoiceContext;
}

/**
 * Spracherkennung auf dem Gerät (FA-VOICE-01, -01a, -06, NFA-13, #73, ADR 0046). Startet den Sprach-Worker aus dem
 * geladenen Sprachpaket, nimmt das Mikrofon nur während des Zuhörens bzw. der Sprechtaste und nur bei sichtbarer
 * Seite, und gibt erkannte Texte über `texts` weiter. Ton geht nur vom AudioWorklet in den Worker, wird nie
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

  /** Zuhören im Training per Tippen pausiert (gilt, bis wieder getippt wird). */
  readonly paused = signal(false);
  /** Eine Rückfrage wartet auf „Ja“ oder „Nein“ (#74); der Vorfilter lässt Antworten dann durch. */
  readonly expectsAnswer = signal(false);
  /** Was gerade gewünscht ist: Zuhören, Sprechtaste oder nichts. */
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
  /** Sprechtaste losgelassen: der Text dieser Aufnahme kommt erst nach `stop`. */
  private pendingRecord: Request | null = null;
  private activeMode: Request | null = null;

  constructor() {
    const onVisibility = () => this.visible.set(this.document.visibilityState !== 'hidden');
    this.document.addEventListener('visibilitychange', onVisibility);
    // Mikrofon nur, solange gewünscht, sichtbar und verfügbar
    effect(() => {
      const request = this.request();
      const active = !!request && this.visible() && this.available();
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

  /** Durchgehend zuhören (im Training). */
  listen(context: VoiceContext): void {
    this.request.set({ mode: 'listen', context });
  }

  /** Sprechtaste: aufnehmen bis `stop`; der Text kommt danach ohne Vorfilter. */
  record(context: VoiceContext): void {
    this.request.set({ mode: 'record', context });
  }

  /** Zuhören bzw. Aufnahme beenden und das Mikrofon freigeben. */
  stop(): void {
    this.request.set(null);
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
    if (event.type === 'text' && !request && this.pendingRecord) {
      request = this.pendingRecord;
      this.pendingRecord = null;
    }
    if (event.type === 'speech') {
      this.speaking.set(event.active);
    } else if (event.type === 'text' && request) {
      // Zuhören: was kein möglicher Befehl ist, wird hier verworfen, ohne Anzeige und ohne Weitergabe
      if (
        request.mode === 'listen' &&
        !prefilter(event.text, { ...request.context, expectsAnswer: this.expectsAnswer() })
      )
        return;
      const text: VoiceText = { text: event.text, source: request.mode, ms: event.ms };
      this.lastText.set(text);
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
    if (this.request() !== request || !this.available() || !this.visible()) return;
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
    const prompt = voicePrompt(request.context.language, request.context.exerciseNames);
    this.post({ type: request.mode, language: request.context.language, prompt });
    this.activeMode = request;
    this.mic.set(request.mode === 'listen' ? 'listening' : 'recording');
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
      return { context, stream, node };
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
    if (this.activeMode?.mode === 'record' && !this.request()) this.pendingRecord = this.activeMode;
    this.activeMode = null;
    this.post({ type: 'stop' });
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
