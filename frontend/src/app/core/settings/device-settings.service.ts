import { DOCUMENT, Injectable, effect, inject, signal } from '@angular/core';

/** Einstellungen nur dieses Geräts (docs/02 §3.3 `DeviceSetting`); sie gehen nie an den Server. */
export interface DeviceSettings {
  /** Vibration als Rückmeldung (FA-SET-04). */
  readonly vibration: boolean;
  /** Ton am Ende der Pause (FA-WORK-07, #66). */
  readonly restSound: boolean;
  /** Die Frage nach Benachrichtigungen für die Pause wurde schon gestellt oder weggeklickt (#66). */
  readonly notificationsAsked: boolean;
  /** Sprachbefehle auf diesem Gerät (FA-VOICE-09, #73); setzt ein geladenes Sprachmodell voraus. */
  readonly voiceEnabled: boolean;
  /** „Zuhören im Training“ (FA-VOICE-01, Klärung #23 Punkt 4); aus = Sprechtaste auch im Training. */
  readonly voiceListen: boolean;
  /** Sprachmodell nur im WLAN laden (FA-VOICE-06a). */
  readonly voiceWifiOnly: boolean;
  /** Ergebnis der Messung beim Laden: Gerät zu langsam für Sprachbefehle (FA-VOICE-06). */
  readonly voiceTooSlow: boolean;
  /** „Gym-Fragen nach dem Training“ (FA-GYM-11, #87): Karte „Stimmt das noch?“ im Ergebnis. */
  readonly gymQuestions: boolean;
  /** KI-Trainer als rechtes Seitenpanel auf dem Desktop offen (docs/04 §4.3, #101). */
  readonly coachPanel: boolean;
}

const STORAGE_KEY = 'gp.device';

/**
 * Gerätebezogene Einstellungen (#51): Vibration, Ton am Pausenende (#66), Sprachbefehle, Zuhören und „nur im WLAN laden“ (#73),
 * Gym-Fragen nach dem Training (#87), Seitenpanel des KI-Trainers (#101), später Standortzustimmung. Gespeichert im Browser, für alle Personen dieses Geräts gleich, nie synchronisiert
 * (FA-SET-05).
 */
@Injectable({ providedIn: 'root' })
export class DeviceSettingsService {
  private readonly window = inject(DOCUMENT).defaultView;
  private readonly stored = read(this.window);

  readonly vibration = signal(this.stored.vibration ?? true);
  readonly restSound = signal(this.stored.restSound ?? true);
  readonly notificationsAsked = signal(this.stored.notificationsAsked ?? false);
  readonly voiceEnabled = signal(this.stored.voiceEnabled ?? false);
  readonly voiceListen = signal(this.stored.voiceListen ?? true);
  readonly voiceWifiOnly = signal(this.stored.voiceWifiOnly ?? true);
  readonly voiceTooSlow = signal(this.stored.voiceTooSlow ?? false);
  readonly gymQuestions = signal(this.stored.gymQuestions ?? true);
  readonly coachPanel = signal(this.stored.coachPanel ?? false);

  constructor() {
    effect(() => {
      const value: DeviceSettings = {
        vibration: this.vibration(),
        restSound: this.restSound(),
        notificationsAsked: this.notificationsAsked(),
        voiceEnabled: this.voiceEnabled(),
        voiceListen: this.voiceListen(),
        voiceWifiOnly: this.voiceWifiOnly(),
        voiceTooSlow: this.voiceTooSlow(),
        gymQuestions: this.gymQuestions(),
        coachPanel: this.coachPanel(),
      };
      try {
        this.window?.localStorage.setItem(STORAGE_KEY, JSON.stringify(value));
      } catch {
        // Speicher gesperrt (privates Fenster): gilt nur für diese Sitzung.
      }
    });
  }

  /** Vibriert, wenn eingeschaltet und vom Gerät unterstützt. */
  vibrate(pattern: number | number[]): void {
    if (this.vibration()) this.window?.navigator.vibrate?.(pattern);
  }
}

function read(window: Window | null): Partial<DeviceSettings> {
  try {
    const parsed = JSON.parse(window?.localStorage.getItem(STORAGE_KEY) ?? '{}') as Partial<
      Record<keyof DeviceSettings, unknown>
    >;
    const flag = (key: keyof DeviceSettings) =>
      typeof parsed[key] === 'boolean' ? parsed[key] : undefined;
    return {
      vibration: flag('vibration'),
      restSound: flag('restSound'),
      notificationsAsked: flag('notificationsAsked'),
      voiceEnabled: flag('voiceEnabled'),
      voiceListen: flag('voiceListen'),
      voiceWifiOnly: flag('voiceWifiOnly'),
      voiceTooSlow: flag('voiceTooSlow'),
      gymQuestions: flag('gymQuestions'),
      coachPanel: flag('coachPanel'),
    };
  } catch {
    return {};
  }
}
