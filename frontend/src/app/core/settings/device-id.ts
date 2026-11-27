import { DOCUMENT, InjectionToken, inject } from '@angular/core';

/** Schlüssel der Gerätekennung im Browser; gilt für alle Personen und Tabs dieses Browsers. */
export const DEVICE_ID_KEY = 'gp.deviceId';

/**
 * Kennung dieses Geräts (#72, docs/02 §3.3 „Gerätekennung“ des aktiven Trainings): zufällig beim ersten Bedarf, danach
 * im Browser gespeichert. Sie dient nur dazu, das Gerät zu erkennen, auf dem ein Training läuft (FA-WORK-11), und
 * verrät nichts über das Gerät. Ohne Speicher (privates Fenster) gilt sie für diese Sitzung.
 */
export const DEVICE_ID = new InjectionToken<string>('DEVICE_ID', {
  providedIn: 'root',
  factory: () => deviceId(inject(DOCUMENT).defaultView),
});

export function deviceId(window: Window | null): string {
  try {
    const stored = window?.localStorage.getItem(DEVICE_ID_KEY);
    if (stored) return stored;
    const created = crypto.randomUUID();
    window?.localStorage.setItem(DEVICE_ID_KEY, created);
    return created;
  } catch {
    return crypto.randomUUID();
  }
}
