import { DOCUMENT, Injectable, inject } from '@angular/core';

/** Ausschnitt der Screen-Wake-Lock-Schnittstelle, den die App nutzt. */
interface WakeLockHandle {
  readonly released: boolean;
  release(): Promise<void>;
}

interface WakeLockApi {
  request(type: 'screen'): Promise<WakeLockHandle>;
}

/**
 * Hält den Bildschirm im Training wach (FA-WORK-08, docs/04 §7), wo das Gerät es kann. Der Browser gibt die Sperre
 * frei, sobald die Seite verborgen ist; beim Zurückkehren holt der Dienst sie neu. Ohne Unterstützung oder bei
 * Ablehnung (Energiesparmodus) passiert nichts.
 */
@Injectable({ providedIn: 'root' })
export class WakeLockService {
  private readonly document = inject(DOCUMENT);
  private handle: WakeLockHandle | null = null;
  private wanted = false;
  private readonly onVisibility = () => {
    if (this.wanted && this.document.visibilityState === 'visible') void this.request();
  };

  /** Bildschirm wach halten, bis `release` gerufen wird. */
  acquire(): void {
    if (this.wanted) return;
    this.wanted = true;
    this.document.addEventListener('visibilitychange', this.onVisibility);
    void this.request();
  }

  release(): void {
    this.wanted = false;
    this.document.removeEventListener('visibilitychange', this.onVisibility);
    const handle = this.handle;
    this.handle = null;
    if (handle && !handle.released) void handle.release().catch(() => undefined);
  }

  private async request(): Promise<void> {
    const api = (this.document.defaultView?.navigator as { wakeLock?: WakeLockApi } | undefined)
      ?.wakeLock;
    if (!api || (this.handle && !this.handle.released)) return;
    try {
      const handle = await api.request('screen');
      if (this.wanted) this.handle = handle;
      else void handle.release().catch(() => undefined);
    } catch {
      // Abgelehnt (z. B. Energiesparmodus) oder nicht sichtbar: das Training läuft trotzdem.
    }
  }
}
