import { DOCUMENT, Injectable, inject } from '@angular/core';

import { DeviceSettingsService } from '../settings/device-settings.service';
import { VoiceMuteService } from '../voice/voice-mute.service';

interface Tone {
  readonly at: number;
  readonly frequency: number;
  readonly seconds?: number;
}

/** Kurze, unterscheidbare Töne ohne Audiodatei, damit nichts geladen werden muss (offline). */
const REST_END: readonly Tone[] = [
  { at: 0, frequency: 880 },
  { at: 0.22, frequency: 1175 },
];
/** Timer gestartet: ein kurzer Ton. */
const START: readonly Tone[] = [{ at: 0, frequency: 880, seconds: 0.1 }];
/** Ankündigung 3 Sekunden vor dem Wechsel: drei leise Klicks im Sekundenabstand. */
const WARNING: readonly Tone[] = [
  { at: 0, frequency: 660, seconds: 0.06 },
  { at: 1, frequency: 660, seconds: 0.06 },
  { at: 2, frequency: 660, seconds: 0.06 },
];
/** Arbeit beginnt: aufsteigend; Pause beginnt: absteigend. */
const WORK: readonly Tone[] = [
  { at: 0, frequency: 660 },
  { at: 0.18, frequency: 990 },
];
const REST: readonly Tone[] = [
  { at: 0, frequency: 990 },
  { at: 0.18, frequency: 660 },
];
/** Ende des Timers: drei Töne aufwärts. */
const END: readonly Tone[] = [
  { at: 0, frequency: 880 },
  { at: 0.2, frequency: 1175 },
  { at: 0.4, frequency: 1568, seconds: 0.3 },
];
const TONE_SECONDS = 0.16;

/**
 * Signale im Training: Ende der Pause (FA-WORK-07, #66) und die Timer von Halten, Intervall und Ausdauer (#69: Start,
 * Ankündigung 3 Sekunden vor dem Phasenwechsel, Wechsel zu Arbeit bzw. Pause, Ende). Vibration und Ton sind auf diesem
 * Gerät abschaltbar. Der Ton läuft über Web Audio und damit über die Lautstärke des Geräts; Browser (vor allem iOS)
 * erlauben ihn erst nach einer Bedienung, deshalb weckt `prime()` den Audio-Kontext beim Tippen auf „Satz
 * abschließen“ bzw. „Start“.
 */
@Injectable({ providedIn: 'root' })
export class RestSignalService {
  private readonly window = inject(DOCUMENT).defaultView as
    | (Window & { AudioContext?: typeof AudioContext; webkitAudioContext?: typeof AudioContext })
    | null;
  private readonly device = inject(DeviceSettingsService);
  private readonly voiceMute = inject(VoiceMuteService);
  private context: AudioContext | null = null;

  /** Im Rahmen einer Bedienung aufrufen, damit der Ton später spielen darf. */
  prime(): void {
    if (!this.device.restSound()) return;
    const context = this.audio();
    if (context?.state === 'suspended') void context.resume().catch(() => undefined);
  }

  /** Pause vorbei: lange Vibration und Ton. */
  restEnded(): void {
    this.device.vibrate([200, 100, 200]);
    this.play(REST_END);
  }

  /** Timer gestartet. */
  timerStarted(): void {
    this.device.vibrate(40);
    this.play(START);
  }

  /** Ankündigung: In 3 Sekunden wechselt die Phase bzw. endet der Timer. */
  phaseWarning(): void {
    this.play(WARNING);
  }

  /** Neue Phase eines Intervalls; Arbeit und Pause klingen und vibrieren verschieden. */
  phaseChanged(phase: 'work' | 'rest'): void {
    this.device.vibrate(phase === 'work' ? [150, 80, 150] : 300);
    this.play(phase === 'work' ? WORK : REST);
  }

  /** Timer zu Ende (Halten rückwärts, Intervall) bzw. Ziel erreicht (Ausdauer). */
  timerEnded(): void {
    this.device.vibrate([200, 100, 200, 100, 200]);
    this.play(END);
  }

  private play(tones: readonly Tone[]): void {
    if (!this.device.restSound()) return;
    // Während eigener Töne wertet die Spracherkennung nichts aus (#73)
    const end = Math.max(...tones.map((tone) => tone.at + (tone.seconds ?? TONE_SECONDS)));
    this.voiceMute.muteFor(end * 1000);
    this.beep(tones);
  }

  private beep(tones: readonly Tone[]): void {
    const context = this.audio();
    if (!context) return;
    try {
      const start = context.currentTime;
      for (const tone of tones) {
        const length = tone.seconds ?? TONE_SECONDS;
        const oscillator = context.createOscillator();
        const gain = context.createGain();
        oscillator.frequency.value = tone.frequency;
        gain.gain.setValueAtTime(0.0001, start + tone.at);
        gain.gain.exponentialRampToValueAtTime(0.3, start + tone.at + 0.02);
        gain.gain.exponentialRampToValueAtTime(0.0001, start + tone.at + length);
        oscillator.connect(gain).connect(context.destination);
        oscillator.start(start + tone.at);
        oscillator.stop(start + tone.at + length);
      }
    } catch {
      // Kein Ton möglich: Vibration und Anzeige genügen
    }
  }

  private audio(): AudioContext | null {
    if (this.context) return this.context;
    const Context = this.window?.AudioContext ?? this.window?.webkitAudioContext;
    if (!Context) return null;
    try {
      this.context = new Context();
    } catch {
      return null;
    }
    return this.context;
  }
}
