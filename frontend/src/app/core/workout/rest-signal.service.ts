import { DOCUMENT, Injectable, inject } from '@angular/core';

import { DeviceSettingsService } from '../settings/device-settings.service';

/** Zwei kurze Töne; ohne Audiodatei, damit nichts geladen werden muss (offline). */
const TONES = [
  { at: 0, frequency: 880 },
  { at: 0.22, frequency: 1175 },
];
const TONE_SECONDS = 0.16;

/**
 * Signal am Ende der Pause (FA-WORK-07, #66): Vibration und Ton, beides auf diesem Gerät abschaltbar. Der Ton läuft
 * über Web Audio; Browser erlauben ihn erst nach einer Bedienung, deshalb weckt `prime()` den Audio-Kontext beim
 * Tippen auf „Satz abschließen“.
 */
@Injectable({ providedIn: 'root' })
export class RestSignalService {
  private readonly window = inject(DOCUMENT).defaultView as
    | (Window & { AudioContext?: typeof AudioContext; webkitAudioContext?: typeof AudioContext })
    | null;
  private readonly device = inject(DeviceSettingsService);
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
    if (this.device.restSound()) this.beep();
  }

  private beep(): void {
    const context = this.audio();
    if (!context) return;
    try {
      const start = context.currentTime;
      for (const tone of TONES) {
        const oscillator = context.createOscillator();
        const gain = context.createGain();
        oscillator.frequency.value = tone.frequency;
        gain.gain.setValueAtTime(0.0001, start + tone.at);
        gain.gain.exponentialRampToValueAtTime(0.3, start + tone.at + 0.02);
        gain.gain.exponentialRampToValueAtTime(0.0001, start + tone.at + TONE_SECONDS);
        oscillator.connect(gain).connect(context.destination);
        oscillator.start(start + tone.at);
        oscillator.stop(start + tone.at + TONE_SECONDS);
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
