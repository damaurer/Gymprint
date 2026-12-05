import { DOCUMENT } from '@angular/common';
import {
  EnvironmentProviders,
  effect,
  inject,
  provideAppInitializer,
  untracked,
} from '@angular/core';

import { FirstRenderService } from './first-render.service';

/** Ausgabe des Stil-Bundles `fonts` (angular.json, `inject: false`). */
export const FONTS_STYLESHEET = 'fonts.css';

/**
 * Schriften erst nach der ersten Seite (#278, ADR 0114): Inter und Space Grotesk (rund 70 KB) konkurrierten beim
 * ersten Besuch über ein langsames Netz mit main.js und den Bausteinen der Seite, obwohl `font-display: swap` den Text
 * ohnehin zuerst in der Ersatzschrift zeigt. Steuert der Service Worker die Seite, kommen sie aus seinem Speicher und
 * werden sofort eingehängt, damit Wiederkehrende keinen Wechsel der Schrift sehen.
 */
export function provideFonts(): EnvironmentProviders {
  return provideAppInitializer(() => {
    const document = inject(DOCUMENT);
    if (document.querySelector(`link[href="${FONTS_STYLESHEET}"]`)) return;
    const attach = () => {
      const link = document.createElement('link');
      link.rel = 'stylesheet';
      link.href = FONTS_STYLESHEET;
      document.head.appendChild(link);
    };
    if (document.defaultView?.navigator.serviceWorker?.controller) {
      attach();
      return;
    }
    const firstRender = inject(FirstRenderService);
    const watcher = effect(() => {
      if (!firstRender.done()) return;
      untracked(attach);
      watcher.destroy();
    });
  });
}
