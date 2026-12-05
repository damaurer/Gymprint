import { DOCUMENT } from '@angular/common';
import { Injectable, inject, signal } from '@angular/core';
import {
  NavigationCancel,
  NavigationEnd,
  NavigationError,
  NavigationSkipped,
  Router,
} from '@angular/router';

/** Spätestens dann gilt der Start als erledigt, auch wenn die erste Navigation hängt. */
export const FIRST_RENDER_FALLBACK_MS = 6000;
/** Höchstens so lange wartet der Browser auf eine ruhige Phase nach der ersten Seite. */
const IDLE_TIMEOUT_MS = 1500;

/**
 * Erste Seite ist da (#258, ADR 0099): wahr nach dem Ende der ersten Navigation und einer ruhigen Phase des Browsers.
 * Große Abzüge im Hintergrund (z. B. die Übungsbibliothek, #55) warten darauf, damit sie beim ersten Besuch über ein
 * langsames Netz nicht mit den Bausteinen der Seite um die Leitung konkurrieren.
 */
@Injectable({ providedIn: 'root' })
export class FirstRenderService {
  private readonly view = inject(DOCUMENT).defaultView;
  private readonly doneState = signal(false);
  readonly done = this.doneState.asReadonly();

  constructor() {
    const router = inject(Router);
    const fallback = setTimeout(() => this.doneState.set(true), FIRST_RENDER_FALLBACK_MS);
    const subscription = router.events.subscribe((event) => {
      if (
        event instanceof NavigationEnd ||
        event instanceof NavigationCancel ||
        event instanceof NavigationError ||
        event instanceof NavigationSkipped
      ) {
        subscription.unsubscribe();
        clearTimeout(fallback);
        this.afterIdle(() => this.doneState.set(true));
      }
    });
    // Ohne Navigation beim Start (z. B. im Komponententest) zählt die erste vollständige
    if (router.navigated) {
      subscription.unsubscribe();
      clearTimeout(fallback);
      this.doneState.set(true);
    }
  }

  private afterIdle(callback: () => void): void {
    const idle = this.view?.requestIdleCallback?.bind(this.view);
    if (idle) idle(() => callback(), { timeout: IDLE_TIMEOUT_MS });
    else setTimeout(callback, 0);
  }
}
