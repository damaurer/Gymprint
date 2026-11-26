import { DOCUMENT, Injectable, effect, inject, signal } from '@angular/core';

/** Einstellungen nur dieses Geräts (docs/02 §3.3 `DeviceSetting`); sie gehen nie an den Server. */
export interface DeviceSettings {
  /** Vibration als Rückmeldung (FA-SET-04). */
  readonly vibration: boolean;
  /** Ton am Ende der Pause (FA-WORK-07, #66). */
  readonly restSound: boolean;
  /** Die Frage nach Benachrichtigungen für die Pause wurde schon gestellt oder weggeklickt (#66). */
  readonly notificationsAsked: boolean;
}

const STORAGE_KEY = 'gp.device';

/**
 * Gerätebezogene Einstellungen (#51): Vibration, Ton am Pausenende (#66), später Standortzustimmung, Sprachmodell und „nur im
 * WLAN laden“. Gespeichert im Browser, für alle Personen dieses Geräts gleich, nie synchronisiert
 * (FA-SET-05).
 */
@Injectable({ providedIn: 'root' })
export class DeviceSettingsService {
  private readonly window = inject(DOCUMENT).defaultView;
  private readonly stored = read(this.window);

  readonly vibration = signal(this.stored.vibration ?? true);
  readonly restSound = signal(this.stored.restSound ?? true);
  readonly notificationsAsked = signal(this.stored.notificationsAsked ?? false);

  constructor() {
    effect(() => {
      const value: DeviceSettings = {
        vibration: this.vibration(),
        restSound: this.restSound(),
        notificationsAsked: this.notificationsAsked(),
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
    };
  } catch {
    return {};
  }
}
