import { DOCUMENT, Injectable, inject } from '@angular/core';

import { DeviceSettingsService } from '../settings/device-settings.service';
import { VoiceMuteService } from './voice-mute.service';
import type { VoiceLanguage } from './voice-protocol';

/** Geschätzte Sprechdauer je Zeichen und Sockel; so lange wertet die Erkennung nichts aus. */
const SPEECH_MS_PER_CHAR = 75;
const SPEECH_BASE_MS = 600;

/**
 * Hörbare Rückmeldung auf Sprachbefehle (FA-VOICE-03, docs/02 §4.3a Rückmeldung, #74) und Ansagen im Training
 * (FA-VOICE-07, #113; Kopfhörer gehen, weil der Browser über die normale Audioausgabe spricht): kurze Ansage über die
 * Sprachausgabe des Browsers (ohne Netz, wo der Browser lokale Stimmen hat), Vibration. Ton und Vibration folgen den
 * Einstellungen dieses Geräts. Während der Ansage hört die Erkennung nicht hin, damit die App sich nicht selbst hört.
 */
@Injectable({ providedIn: 'root' })
export class VoiceFeedbackService {
  private readonly window = inject(DOCUMENT).defaultView;
  private readonly device = inject(DeviceSettingsService);
  private readonly mute = inject(VoiceMuteService);

  /** Ein Befehl ist ausgeführt: kurze Vibration und Ansage des Ergebnisses (abschaltbar, FA-VOICE-07). */
  confirm(text: string, language: VoiceLanguage): void {
    this.device.vibrate(40);
    if (this.device.announceConfirm()) this.speak(text, language);
  }

  /**
   * Ansage ohne Befehl (Pausenende, nächster Satz, FA-VOICE-07, #113); ob sie gewünscht ist, prüft der Aufrufer
   * über die Einstellung des Anlasses.
   */
  announce(text: string, language: VoiceLanguage): void {
    this.speak(text, language);
  }

  /** Rückfrage oder „Nicht verstanden“: doppelte Vibration und Ansage. */
  ask(text: string, language: VoiceLanguage): void {
    this.device.vibrate([60, 60, 60]);
    this.speak(text, language);
  }

  private speak(text: string, language: VoiceLanguage): void {
    const synthesis = this.window?.speechSynthesis;
    const Utterance = (
      this.window as { SpeechSynthesisUtterance?: typeof SpeechSynthesisUtterance }
    )?.SpeechSynthesisUtterance;
    if (!this.device.restSound() || !synthesis || !Utterance || !text) return;
    try {
      synthesis.cancel();
      const utterance = new Utterance(text);
      utterance.lang = language === 'de' ? 'de-DE' : 'en-US';
      utterance.rate = 1.1;
      this.mute.muteFor(SPEECH_BASE_MS + text.length * SPEECH_MS_PER_CHAR);
      synthesis.speak(utterance);
    } catch {
      // Keine Sprachausgabe: Anzeige und Vibration genügen
    }
  }
}
