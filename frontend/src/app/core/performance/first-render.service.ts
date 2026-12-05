import { DOCUMENT } from '@angular/common';
import { DestroyRef, Injectable, effect, inject, signal } from '@angular/core';
import {
  NavigationCancel,
  NavigationEnd,
  NavigationError,
  NavigationSkipped,
  Router,
} from '@angular/router';

import { NetworkActivity } from './network-activity';

/** Spätestens dann gilt der Start als erledigt, auch wenn die erste Navigation hängt. */
export const FIRST_RENDER_FALLBACK_MS = 6000;
/** So lange darf nach der ersten Navigation keine Anfrage offen sein (Daten der ersten Seite sind da). */
export const NETWORK_QUIET_MS = 300;
/** Höchstens so lange wartet der Browser auf eine ruhige Phase nach der ersten Seite. */
const IDLE_TIMEOUT_MS = 1500;

/**
 * Erste Seite ist da (#258, #278, ADR 0099, ADR 0114): wahr nach dem Ende der ersten Navigation, wenn danach
 * `NETWORK_QUIET_MS` lang keine Anfrage über `HttpClient` offen war (die Seite hat ihre Daten), und einer ruhigen Phase
 * des Browsers. Große Abzüge im Hintergrund (Übungsbibliothek #55, Training, Sheets, Schriften) warten darauf, damit sie
 * beim ersten Besuch über ein langsames Netz nicht mit Bausteinen und Daten der Seite um die Leitung konkurrieren.
 * Spätestens nach `FIRST_RENDER_FALLBACK_MS` gilt der Start als erledigt.
 */
@Injectable({ providedIn: 'root' })
export class FirstRenderService {
  private readonly view = inject(DOCUMENT).defaultView;
  private readonly activity = inject(NetworkActivity);
  private readonly doneState = signal(false);
  private readonly navigated = signal(false);
  readonly done = this.doneState.asReadonly();
  private finishDone: () => void = () => undefined;
  /** Erfüllt sich mit `done`, für Aufrufer außerhalb von Signalen. */
  readonly whenDone = new Promise<void>((resolve) => (this.finishDone = resolve));

  constructor() {
    const router = inject(Router);
    const fallback = setTimeout(() => this.finish(), FIRST_RENDER_FALLBACK_MS);
    inject(DestroyRef).onDestroy(() => clearTimeout(fallback));
    // Ohne Navigation beim Start (z. B. im Komponententest) zählt die erste vollständige
    if (router.navigated) {
      clearTimeout(fallback);
      this.finish();
      return;
    }
    const subscription = router.events.subscribe((event) => {
      if (
        event instanceof NavigationEnd ||
        event instanceof NavigationCancel ||
        event instanceof NavigationError ||
        event instanceof NavigationSkipped
      ) {
        subscription.unsubscribe();
        this.navigated.set(true);
      }
    });
    effect((onCleanup) => {
      if (!this.navigated() || this.doneState() || this.activity.pending() > 0) return;
      const quiet = setTimeout(
        () =>
          this.afterIdle(() => {
            clearTimeout(fallback);
            this.finish();
          }),
        NETWORK_QUIET_MS,
      );
      onCleanup(() => clearTimeout(quiet));
    });
  }

  private finish(): void {
    this.doneState.set(true);
    this.finishDone();
  }

  private afterIdle(callback: () => void): void {
    const idle = this.view?.requestIdleCallback?.bind(this.view);
    if (idle) idle(() => callback(), { timeout: IDLE_TIMEOUT_MS });
    else setTimeout(callback, 0);
  }
}
