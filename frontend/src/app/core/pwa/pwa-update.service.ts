import {
  DOCUMENT,
  DestroyRef,
  Injectable,
  InjectionToken,
  inject,
  isDevMode,
  signal,
} from '@angular/core';

/** Ob die App einen Service Worker registriert; im Entwicklungsserver (`pnpm start`) nicht. */
export const SERVICE_WORKER_ENABLED = new InjectionToken<boolean>('SERVICE_WORKER_ENABLED', {
  factory: () => !isDevMode(),
});

/** Lädt die Seite nach dem Wechsel auf die neue Version neu (in Tests ersetzbar). */
export const PAGE_RELOAD = new InjectionToken<() => void>('PAGE_RELOAD', {
  factory: () => {
    const location = inject(DOCUMENT).defaultView?.location;
    return () => location?.reload();
  },
});

/**
 * Hook vor dem Aktivieren einer neuen Version. Er sichert z. B. die Warteschlange (#49) und
 * bereitet lokale Migrationen vor. Wirft er, bleibt die alte Version aktiv.
 */
export type BeforeActivateHook = () => Promise<void> | void;

/** Stündlich nach einer neuen Version fragen, zusätzlich beim Start und beim Zurückkehren. */
export const UPDATE_CHECK_INTERVAL_MS = 60 * 60 * 1000;

/**
 * Service Worker und Updates (#38, ADR 0013). Eine neue Version wartet, bis der Sportler sie
 * über den Hinweis in der Statuszeile bestätigt; vorher laufen alle Hooks aus `beforeActivate`.
 */
@Injectable({ providedIn: 'root' })
export class PwaUpdateService {
  private readonly document = inject(DOCUMENT);
  private readonly enabled = inject(SERVICE_WORKER_ENABLED);
  private readonly reload = inject(PAGE_RELOAD);
  private readonly destroyRef = inject(DestroyRef);
  private readonly hooks = new Set<BeforeActivateHook>();
  private registration: ServiceWorkerRegistration | null = null;
  private activating = false;
  /** Ein anderer Tab hat eine neue Version aktiviert; diese Seite läuft noch mit der alten. */
  private switchedElsewhere = false;

  /** Eine neue Version ist installiert und wartet auf Bestätigung. */
  readonly available = signal(false);

  private get container(): ServiceWorkerContainer | undefined {
    return this.document.defaultView?.navigator.serviceWorker;
  }

  /** Registriert `/sw.js` und beginnt die regelmäßige Prüfung; ohne Unterstützung nichts. */
  async start(): Promise<void> {
    const container = this.container;
    if (!this.enabled || !container || this.registration) return;
    // Erst nach dem Laden: Der Vorab-Cache soll nicht mit dem ersten Bild um die Leitung konkurrieren.
    await this.loaded();
    try {
      this.registration = await container.register('/sw.js', {
        scope: '/',
        updateViaCache: 'none',
      });
    } catch {
      // Ohne Service Worker läuft die App weiter, nur nicht offline.
      return;
    }
    this.watch(this.registration);
    const initial = container.controller;
    container.addEventListener('controllerchange', () => {
      // Nur nach Bestätigung neu laden; die erste Installation übernimmt die Seite still.
      if (this.activating) {
        this.reload();
      } else if (initial && container.controller !== initial) {
        // Ein anderer Tab hat gewechselt. Die alten Dateien sind aus dem Cache entfernt; der Hinweis bleibt, damit
        // auch diese Seite nach ihren eigenen Sicherungen neu lädt.
        this.switchedElsewhere = true;
        this.available.set(true);
      }
    });

    const view = this.document.defaultView;
    const timer = view?.setInterval(() => void this.check(), UPDATE_CHECK_INTERVAL_MS);
    const onVisible = () => {
      if (this.document.visibilityState === 'visible') void this.check();
    };
    this.document.addEventListener('visibilitychange', onVisible);
    this.destroyRef.onDestroy(() => {
      view?.clearInterval(timer);
      this.document.removeEventListener('visibilitychange', onVisible);
    });
  }

  private loaded(): Promise<void> {
    const view = this.document.defaultView;
    if (!view || this.document.readyState === 'complete') return Promise.resolve();
    return new Promise((resolve) => view.addEventListener('load', () => resolve(), { once: true }));
  }

  /** Fragt beim Server nach einer neuen Version. */
  async check(): Promise<void> {
    try {
      await this.registration?.update();
    } catch {
      // Offline oder Server nicht erreichbar: beim nächsten Anlass erneut.
    }
  }

  /** Meldet einen Hook für den Wechsel an; die Rückgabe meldet ihn wieder ab. */
  beforeActivate(hook: BeforeActivateHook): () => void {
    this.hooks.add(hook);
    return () => this.hooks.delete(hook);
  }

  /**
   * Aktiviert die wartende Version nach allen Hooks und lädt die Seite neu.
   * `false`, wenn keine Version wartet oder ein Hook den Wechsel verhindert hat.
   */
  async activate(): Promise<boolean> {
    if (!this.registration?.waiting && !this.switchedElsewhere) return false;
    try {
      for (const hook of this.hooks) await hook();
    } catch {
      return false;
    }
    // Erst nach den Hooks nachsehen: Währenddessen kann ein anderer Tab die Version aktiviert haben.
    const waiting = this.registration?.waiting;
    if (waiting) {
      this.activating = true;
      waiting.postMessage({ type: 'SKIP_WAITING' });
    } else {
      this.reload();
    }
    return true;
  }

  private watch(registration: ServiceWorkerRegistration): void {
    const markIfWaiting = () => {
      // Ohne aktive Version ist es die erste Installation, kein Update. Nicht auf `controller`
      // verlassen: WebKit meldet ihn beim ersten Besuch teils schon vor der Aktivierung.
      if (registration.waiting && registration.active) this.available.set(true);
    };
    markIfWaiting();
    registration.addEventListener('updatefound', () => {
      const installing = registration.installing;
      installing?.addEventListener('statechange', () => {
        if (installing.state === 'installed') markIfWaiting();
      });
    });
  }
}
