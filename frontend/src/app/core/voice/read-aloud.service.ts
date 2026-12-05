import { DOCUMENT, Injectable, inject, signal } from '@angular/core';

import { DeviceSettingsService } from '../settings/device-settings.service';
import { speakableText, speechParts } from './read-aloud';
import { VoiceMuteService } from './voice-mute.service';
import type { VoiceLanguage } from './voice-protocol';
import { VoiceRecognitionService } from './voice-recognition.service';

/** Geschätzte Sprechdauer je Zeichen und Sockel; so lange wertet die Erkennung nichts aus (wie bei den Ansagen). */
const SPEECH_MS_PER_CHAR = 75;
const SPEECH_BASE_MS = 600;

/**
 * „Antworten vorlesen“ in Chat und Erstgespräch (FA-ONB-17, #114, ADR 0087): liest fertige Antworten des Trainers
 * über die Sprachausgabe des Browsers vor (wie die Ansagen aus #113), ohne Markdown-Zeichen und nie Token für Token.
 * Eine neue Eingabe oder Aufnahme stoppt das Vorlesen (`stop`); der Schalter gilt je Gerät.
 */
@Injectable({ providedIn: 'root' })
export class ReadAloudService {
  private readonly window = inject(DOCUMENT).defaultView;
  private readonly device = inject(DeviceSettingsService);
  private readonly mute = inject(VoiceMuteService);
  private readonly recognition = inject(VoiceRecognitionService);

  /** Schalter „Antworten vorlesen“ (je Gerät). */
  readonly enabled = this.device.readAnswers;
  /** Ob der Browser vorlesen kann; sonst fehlt der Schalter. */
  readonly supported =
    !!this.window?.speechSynthesis &&
    typeof (this.window as { SpeechSynthesisUtterance?: unknown }).SpeechSynthesisUtterance ===
      'function';
  /** Gerade wird vorgelesen. */
  readonly reading = signal(false);
  private run = 0;

  /** Liest eine fertige Antwort vor, wenn eingeschaltet; ein laufendes Vorlesen endet vorher. */
  read(markdown: string, language: VoiceLanguage): void {
    if (!this.enabled() || !this.supported) return;
    // Während einer Spracheingabe (z. B. im Erstgespräch, während die Antwort im Chat-Panel fertig wird) wird nicht
    // vorgelesen: die Stummschaltung verwürfe sonst das Gesagte, und das Mikrofon nähme die eigene Stimme auf
    if (this.recognition.mode() === 'dictate') return;
    const parts = speechParts(speakableText(markdown));
    if (!parts.length) return;
    this.stop();
    const synthesis = this.window!.speechSynthesis;
    const Utterance = (
      this.window as unknown as { SpeechSynthesisUtterance: typeof SpeechSynthesisUtterance }
    ).SpeechSynthesisUtterance;
    const run = ++this.run;
    try {
      parts.forEach((part, index) => {
        const utterance = new Utterance(part);
        utterance.lang = language === 'de' ? 'de-DE' : 'en-US';
        if (index === parts.length - 1) {
          const done = () => {
            if (this.run === run) this.reading.set(false);
          };
          utterance.onend = done;
          utterance.onerror = done;
        }
        synthesis.speak(utterance);
      });
      this.reading.set(true);
      // Die eigene Stimme ist kein Befehl: Zuhören im Training wertet so lange nichts aus
      const length = parts.reduce((sum, part) => sum + part.length, 0);
      this.mute.muteFor(SPEECH_BASE_MS + length * SPEECH_MS_PER_CHAR);
    } catch {
      this.reading.set(false);
    }
  }

  /** Beendet das Vorlesen (neue Eingabe, Aufnahme, Schalter aus). */
  stop(): void {
    this.run++;
    if (!this.reading()) return;
    this.reading.set(false);
    this.mute.unmute();
    try {
      this.window?.speechSynthesis.cancel();
    } catch {
      // nichts zu beenden
    }
  }

  toggle(): void {
    const next = !this.enabled();
    this.enabled.set(next);
    if (!next) this.stop();
  }
}
