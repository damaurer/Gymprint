import { DOCUMENT, DestroyRef, Injectable, computed, effect, inject, signal } from '@angular/core';
import { TranslateService } from '@ngx-translate/core';
import { Observable, Subject, filter } from 'rxjs';

import { FormatService } from '../format/format.service';
import { DeviceSettingsService } from '../settings/device-settings.service';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { ReadAloudService } from './read-aloud.service';
import { VoicePackageService } from './voice-package.service';
import { DICTATION_MAX_SECONDS, VoiceLanguage } from './voice-protocol';
import { VoiceRecognitionService } from './voice-recognition.service';

const MEGABYTE = 1_000_000;
/**
 * So lange wartet die Anzeige höchstens auf den Text nach dem Stopp: Sockel plus Zeit je Sekunde Aufnahme. Ein gerade
 * noch zugelassenes Gerät braucht für 2 s Ton bis zu 3 s (`TOO_SLOW_BENCHMARK_MS`), für 60 s also rund 90 s; ein
 * fester Wert von 60 s verwarf dort lange Aufnahmen als „nichts verstanden“.
 */
const TRANSCRIBE_BASE_MS = 20_000;
const TRANSCRIBE_MS_PER_SECOND = 2_000;
const TICK_MS = 250;

/**
 * Was die Spracheingabe zeigt (#114):
 * - `hidden`: kein Mikrofon (Browser kann es nicht, Server hat kein Modell); `slow`: ausgeblendet mit Hinweis
 * - `missing`: Modell nicht geladen, Antippen bietet den Download an; `downloading`: wird geladen
 * - `idle`, `starting`, `recording`, `transcribing`, `denied` (Hinweis, wo es sich einschalten lässt), `error`
 */
export type DictationView =
  | 'hidden'
  | 'slow'
  | 'missing'
  | 'downloading'
  | 'idle'
  | 'starting'
  | 'recording'
  | 'transcribing'
  | 'denied'
  | 'error';

/** Ein erkannter Text für das Eingabefeld, zu dem er gehört; leer heißt „nichts verstanden“. */
export interface DictationText {
  readonly owner: string;
  readonly text: string;
}

/** Wo gesprochen wird: Sprache, Begriffe des Kontexts für den Anfangskontext. */
export interface DictationContext {
  readonly language: VoiceLanguage;
  readonly terms: readonly string[];
}

/**
 * Spracheingabe in Chat und Erstgespräch (#114, ADR 0087, FA-AI-12, FA-ONB-02, NFA-13): Sprechtaste über
 * {@link VoiceRecognitionService} (außerhalb des Trainings kein durchgehendes Zuhören), höchstens 60 Sekunden.
 * Ton bleibt im Arbeitsspeicher des Sprach-Workers und ist nach der Umwandlung verworfen; hier kommt nur Text an,
 * der ins Eingabefeld geht und nie automatisch gesendet wird. Vor der ersten Abfrage des Browsers erklärt die App,
 * wozu sie das Mikrofon braucht; ohne Modell bietet sie den Download an. Mehrere Eingabefelder (Chat-Panel,
 * Erstgespräch) unterscheiden sich über `owner`.
 */
@Injectable({ providedIn: 'root' })
export class DictationService {
  private readonly window = inject(DOCUMENT).defaultView;
  private readonly recognition = inject(VoiceRecognitionService);
  private readonly packages = inject(VoicePackageService);
  private readonly device = inject(DeviceSettingsService);
  private readonly readAloud = inject(ReadAloudService);
  private readonly confirms = inject(ConfirmService);
  private readonly translate = inject(TranslateService);
  private readonly format = inject(FormatService);

  /** Eingabefeld, dem die laufende bzw. letzte Aufnahme gehört. */
  readonly owner = signal<string | null>(null);
  /** Sekunden seit Beginn der Aufnahme („HÖRT ZU · 0:07“). */
  readonly elapsed = signal(0);
  readonly level = this.recognition.level;

  private readonly phase = signal<'idle' | 'asking' | 'active' | 'transcribing'>('idle');
  /** Die letzte Aufnahme scheiterte (Mikrofon oder Erkennung); der Hinweis bleibt bis zur nächsten. */
  private readonly failed = signal(false);
  private readonly textSubject = new Subject<DictationText>();
  private startedAt = 0;
  private timer: ReturnType<typeof setInterval> | null = null;
  private transcribeTimer: ReturnType<typeof setTimeout> | null = null;

  /** Ansicht des Mikrofons für ein Eingabefeld. */
  readonly view = computed<DictationView>(() => {
    const state = this.packages.state();
    if (!this.recognition.supported || state === 'unavailable') return 'hidden';
    if (!this.packages.installed()) {
      if (state === 'unknown') return 'hidden';
      return state === 'downloading' || state === 'waiting' ? 'downloading' : 'missing';
    }
    if (this.device.voiceTooSlow()) return 'slow';
    const phase = this.phase();
    if (phase === 'transcribing') return 'transcribing';
    const mic = this.recognition.mic();
    if (phase === 'active') {
      if (mic === 'recording' && this.recognition.mode() === 'dictate') return 'recording';
      if (mic === 'denied') return 'denied';
      if (mic === 'error' || this.recognition.engine() === 'error') return 'error';
      return 'starting';
    }
    if (phase === 'asking') return 'starting';
    if (mic === 'denied') return 'denied';
    if (this.failed()) return 'error';
    return 'idle';
  });
  /** Stand des Sprachpakets bekannt: erst dann ist `hidden` endgültig. */
  readonly settled = computed(() => this.packages.state() !== 'unknown');
  /** Fortschritt des Downloads in Prozent, solange er läuft. */
  readonly downloadPercent = computed(() => {
    const progress = this.packages.progress();
    if (!progress?.total) return 0;
    return Math.floor((progress.loaded / progress.total) * 100);
  });

  constructor() {
    this.recognition.texts
      .pipe(filter((text) => text.source === 'dictate'))
      .subscribe((text) => this.finish(text.text));
    // Mikrofon abgelehnt oder Fehler: die Aufnahme ist vorbei, der Hinweis bleibt sichtbar
    effect(() => {
      const mic = this.recognition.mic();
      const broken = mic === 'error' || this.recognition.engine() === 'error';
      if ((mic === 'denied' || broken) && this.phase() === 'active') {
        // Die Erkennung gibt das Mikrofon danach frei (`off`): der Fehler muss hier stehen bleiben
        if (broken) this.failed.set(true);
        this.recognition.endDictation();
        this.stopTimer();
        this.phase.set('idle');
      }
    });
    inject(DestroyRef).onDestroy(() => {
      this.stopTimer();
      this.clearTranscribeTimer();
    });
  }

  /** Erkannte Texte eines Eingabefelds. */
  textsFor(owner: string): Observable<string> {
    return new Observable<string>((subscriber) =>
      this.textSubject
        .pipe(filter((text) => text.owner === owner))
        .subscribe((text) => subscriber.next(text.text)),
    );
  }

  /** Mikrofon antippen: startet die Aufnahme bzw. beendet sie (Stopp-Taste). */
  async toggle(owner: string, context: DictationContext): Promise<void> {
    if (this.phase() === 'active' && this.owner() === owner) this.stop();
    else await this.start(owner, context);
  }

  /** Startet die Aufnahme für ein Eingabefeld; ohne Modell bietet sie stattdessen den Download an. */
  async start(owner: string, context: DictationContext): Promise<void> {
    if (this.phase() !== 'idle') return;
    // Während des Vorlesens wird nicht aufgenommen: eine neue Aufnahme stoppt das Vorlesen
    this.readAloud.stop();
    this.failed.set(false);
    const view = this.view();
    if (view === 'hidden' || view === 'slow' || view === 'downloading') return;
    if (view === 'missing') {
      await this.offerDownload();
      return;
    }
    this.phase.set('asking');
    const explained = await this.explainMicrophone().catch(() => false);
    if (!explained) {
      this.phase.set('idle');
      return;
    }
    this.owner.set(owner);
    this.phase.set('active');
    this.startedAt = Date.now();
    this.elapsed.set(0);
    this.device.vibrate(30);
    this.recognition.dictate({ language: context.language, exerciseNames: context.terms });
    this.timer = setInterval(() => {
      // Bis das Mikrofon läuft, zählt die Zeit nicht
      if (this.view() !== 'recording') {
        this.startedAt = Date.now();
        return;
      }
      const seconds = Math.floor((Date.now() - this.startedAt) / 1000);
      this.elapsed.set(seconds);
      if (seconds >= DICTATION_MAX_SECONDS) this.stop();
    }, TICK_MS);
  }

  /** Beendet die Aufnahme; der Text folgt nach der Umwandlung. */
  stop(): void {
    if (this.phase() !== 'active') return;
    const recording = this.view() === 'recording';
    this.stopTimer();
    this.recognition.endDictation();
    if (!recording) {
      this.phase.set('idle');
      return;
    }
    this.phase.set('transcribing');
    const waitMs = TRANSCRIBE_BASE_MS + this.elapsed() * TRANSCRIBE_MS_PER_SECOND;
    this.transcribeTimer = setTimeout(() => this.finish(''), waitMs);
  }

  /** Bricht ab, ohne auf Text zu warten (Eingabefeld verschwindet). */
  cancel(owner: string): void {
    if (this.owner() !== owner) return;
    if (this.phase() === 'active') {
      this.stopTimer();
      this.recognition.endDictation();
    }
    this.clearTranscribeTimer();
    this.phase.set('idle');
    this.owner.set(null);
  }

  private finish(text: string): void {
    if (this.phase() !== 'transcribing' && this.phase() !== 'active') return;
    this.stopTimer();
    this.clearTranscribeTimer();
    if (this.phase() === 'active') this.recognition.endDictation();
    this.phase.set('idle');
    const owner = this.owner();
    if (owner) this.textSubject.next({ owner, text: text.trim() });
  }

  /**
   * Kurze Erklärung vor der Abfrage des Browsers (einmal je Gerät, nicht bei schon erteilter Erlaubnis); `false`,
   * wenn die Person abbricht.
   */
  private async explainMicrophone(): Promise<boolean> {
    if (this.device.micExplained()) return true;
    if (await this.microphoneGranted()) {
      this.device.micExplained.set(true);
      return true;
    }
    const confirmed = await this.confirms.confirm({
      title: this.t('voiceInput.permission.title'),
      message: this.t('voiceInput.permission.message'),
      confirmLabel: this.t('voiceInput.permission.confirm'),
    });
    if (confirmed) this.device.micExplained.set(true);
    return confirmed;
  }

  private async microphoneGranted(): Promise<boolean> {
    try {
      const status = await this.window?.navigator.permissions?.query({
        name: 'microphone' as PermissionName,
      });
      return status?.state === 'granted';
    } catch {
      return false;
    }
  }

  /** Download des Sprachmodells mit Größe und Hinweis auf WLAN anbieten (wie in den Einstellungen, #73). */
  private async offerDownload(): Promise<void> {
    if (!this.packages.remote()) await this.packages.refresh();
    const size = this.packages.size();
    const confirmed = await this.confirms.confirm({
      title: this.t('voiceInput.download.title'),
      message: this.t(
        this.device.voiceWifiOnly()
          ? 'voiceInput.download.messageWifi'
          : 'voiceInput.download.message',
        { size: size === null ? '…' : this.format.number(size / MEGABYTE, 0) },
      ),
      confirmLabel: this.t('voiceInput.download.confirm'),
    });
    if (confirmed) void this.packages.download();
  }

  private stopTimer(): void {
    if (this.timer !== null) clearInterval(this.timer);
    this.timer = null;
  }

  private clearTranscribeTimer(): void {
    if (this.transcribeTimer !== null) clearTimeout(this.transcribeTimer);
    this.transcribeTimer = null;
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
