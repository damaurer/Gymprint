import { DOCUMENT, DestroyRef, Injectable, computed, inject, signal } from '@angular/core';

/**
 * Verbindungszustand (#50, docs/04 §6). Offline ist das Gerät, wenn der Browser es meldet oder der Server zuletzt
 * nicht erreichbar war (WLAN ohne Internet, Server weg); der nächste erfolgreiche Aufruf hebt das wieder auf.
 */
@Injectable({ providedIn: 'root' })
export class ConnectivityService {
  private readonly view = inject(DOCUMENT).defaultView;
  private readonly browserOnline = signal(this.view?.navigator.onLine ?? true);
  private readonly serverReachable = signal(true);

  readonly online = computed(() => this.browserOnline() && this.serverReachable());
  readonly offline = computed(() => !this.online());
  /**
   * Nur die Meldung des Browsers. Wer den Server prüft (Abgleich), fragt diese ab: Bei unerreichbarem Server ist
   * der nächste Versuch die einzige Möglichkeit, das wieder aufzuheben.
   */
  readonly deviceOnline = this.browserOnline.asReadonly();

  constructor() {
    const view = this.view;
    if (!view) return;
    const update = () => {
      this.browserOnline.set(view.navigator.onLine);
      // Neue Verbindung: Der Server bekommt eine neue Chance.
      if (view.navigator.onLine) this.serverReachable.set(true);
    };
    view.addEventListener('online', update);
    view.addEventListener('offline', update);
    inject(DestroyRef).onDestroy(() => {
      view.removeEventListener('online', update);
      view.removeEventListener('offline', update);
    });
  }

  /** Ein Aufruf kam ohne Antwort zurück (Status 0). */
  markUnreachable(): void {
    this.serverReachable.set(false);
  }

  /** Ein Aufruf hat den Server erreicht, egal mit welchem Status. */
  markReachable(): void {
    this.serverReachable.set(true);
  }
}
