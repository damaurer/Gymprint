import { DOCUMENT, Injectable, computed, inject, signal } from '@angular/core';

/** Ereignis `beforeinstallprompt` (Chromium); nicht in den DOM-Typen enthalten. */
interface InstallPromptEvent extends Event {
  prompt(): Promise<void>;
  readonly userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>;
}

/**
 * Wie die App installiert werden kann (#38, docs/07 1.1):
 * `installed` läuft bereits als App, `prompt` eigener Hinweis (Android, Desktop-Chromium),
 * `ios` Anleitung über „Teilen“, `browser` nur über das Browsermenü.
 */
export type InstallMode = 'installed' | 'prompt' | 'ios' | 'browser';

/** Fängt das Installationsangebot des Browsers ab, damit die App es zum passenden Zeitpunkt zeigt. */
@Injectable({ providedIn: 'root' })
export class InstallService {
  private readonly view = inject(DOCUMENT).defaultView;
  private readonly promptEvent = signal<InstallPromptEvent | null>(null);
  private readonly installed = signal(this.runsStandalone());
  private readonly ios = this.isIos();

  readonly mode = computed<InstallMode>(() => {
    if (this.installed()) return 'installed';
    if (this.promptEvent()) return 'prompt';
    return this.ios ? 'ios' : 'browser';
  });

  constructor() {
    this.view?.addEventListener('beforeinstallprompt', (event) => {
      event.preventDefault();
      this.promptEvent.set(event as InstallPromptEvent);
    });
    this.view?.addEventListener('appinstalled', () => {
      this.promptEvent.set(null);
      this.installed.set(true);
    });
  }

  /** Zeigt den Installationsdialog des Browsers; `true`, wenn der Sportler zugestimmt hat. */
  async install(): Promise<boolean> {
    const event = this.promptEvent();
    if (!event) return false;
    // Das Angebot gilt nur einmal.
    this.promptEvent.set(null);
    await event.prompt();
    const { outcome } = await event.userChoice;
    return outcome === 'accepted';
  }

  private runsStandalone(): boolean {
    const navigator = this.view?.navigator as (Navigator & { standalone?: boolean }) | undefined;
    return (
      navigator?.standalone === true ||
      (this.view?.matchMedia?.('(display-mode: standalone)').matches ?? false)
    );
  }

  /** iPhone, iPod und iPad (iPadOS meldet sich als Mac mit Touch). */
  private isIos(): boolean {
    const navigator = this.view?.navigator;
    if (!navigator) return false;
    return (
      /iPad|iPhone|iPod/.test(navigator.userAgent) ||
      (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)
    );
  }
}
