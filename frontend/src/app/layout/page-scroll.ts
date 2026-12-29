import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { NavigationEnd, NavigationStart, Router } from '@angular/router';

/** So lange wartet das Wiederherstellen auf Inhalte, die erst nach dem Seitenwechsel erscheinen. */
const RESTORE_MS = 2_000;

/**
 * Scrollstand der Seiten, wenn statt des Dokuments ein Element scrollt (Bottom-Navigation, ADR 0011): Dafür sorgt sonst
 * der Browser. Eine neue Seite beginnt oben, Zurück und Vor stellen den vorigen Stand wieder her. Ändern sich nur
 * Parameter der Adresse, bleibt der Stand.
 */
export function keepPageScroll(scroller: () => HTMLElement | undefined): void {
  const router = inject(Router);
  const positions = new Map<number, number>();
  let current = 0;
  let path = pathOf(router.url);
  let restored: number | undefined;
  let stop: () => void = () => undefined;

  router.events.pipe(takeUntilDestroyed()).subscribe((event) => {
    if (event instanceof NavigationStart) {
      stop();
      positions.set(current, scroller()?.scrollTop ?? 0);
      restored = event.restoredState?.navigationId;
    }
    if (event instanceof NavigationEnd) {
      current = event.id;
      const next = pathOf(event.urlAfterRedirects);
      const changed = next !== path;
      path = next;
      const element = scroller();
      if (!changed || !element) return;
      stop = scrollWhenReady(element, restored === undefined ? 0 : (positions.get(restored) ?? 0));
    }
  });
  inject(DestroyRef).onDestroy(() => stop());
}

/** Setzt den Stand sofort und erneut, solange der Inhalt noch wächst; eine Berührung oder das Rad beendet das. */
function scrollWhenReady(element: HTMLElement, top: number): () => void {
  element.scrollTop = top;
  if (top === 0 || typeof ResizeObserver === 'undefined') return () => undefined;
  const apply = () => {
    element.scrollTop = top;
    if (Math.abs(element.scrollTop - top) <= 1) stop();
  };
  const observer = new ResizeObserver(apply);
  const timer = setTimeout(() => stop(), RESTORE_MS);
  const stop = () => {
    observer.disconnect();
    clearTimeout(timer);
    for (const type of ['touchstart', 'wheel', 'keydown']) element.removeEventListener(type, stop);
  };
  for (const type of ['touchstart', 'wheel', 'keydown'])
    element.addEventListener(type, stop, { passive: true });
  for (const child of Array.from(element.children)) observer.observe(child);
  return stop;
}

function pathOf(url: string): string {
  return url.split(/[?#]/, 1)[0];
}
