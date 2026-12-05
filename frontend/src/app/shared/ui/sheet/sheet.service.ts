import { DestroyRef, Injectable, Injector, Type, effect, inject, untracked } from '@angular/core';
import { NavigationStart, Router } from '@angular/router';
import { filter } from 'rxjs';

import { BackStackService } from '../../../core/navigation/back-stack.service';
import { FirstRenderService } from '../../../core/performance/first-render.service';

export interface SheetOptions<D> {
  /** Name des Sheets für Screenreader (übersetzt), z. B. der Titel. */
  readonly label: string;
  readonly data?: D;
}

export interface SheetHandle<R> {
  /** Ergebnis beim Schließen; undefined bei Abbruch (Esc, Griff, Wischen, Zurück, Hintergrund). */
  readonly result: Promise<R | undefined>;
  close(result?: R): void;
}

/** Ab Stufe L (docs/04 §3, §4.2) wird das Sheet ein zentrierter Dialog. */
export const DIALOG_QUERY = '(min-width: 900px)';

type SheetOpener = typeof import('./sheet-opener');
let opener: Promise<SheetOpener> | undefined;

/**
 * Lädt Dialog, Overlay und Sheet-Hülle (`sheet-opener`) einmal nach (#258). Der Rahmen ruft das nach der ersten
 * Seite im Leerlauf auf, damit das erste Sheet ohne Wartezeit aufgeht.
 */
export function loadSheetOpener(): Promise<SheetOpener> {
  opener ??= import('./sheet-opener').catch((error: unknown) => {
    opener = undefined;
    throw error;
  });
  return opener;
}

interface Closable {
  close(result?: unknown): void;
}

/**
 * Öffnet Komponenten als Bottom Sheet bzw. ab 900 px als Dialog (#35). Inhalt bekommt die Daten über
 * DIALOG_DATA und schließt mit DialogRef.close(ergebnis). Jedes Sheet steht im BackStackService,
 * damit die Zurück-Geste zuerst das Sheet schließt. Der CDK-Dialog selbst wird beim ersten Öffnen nachgeladen
 * (`loadSheetOpener`, #258); bis dahin gilt ein Schließen als Abbruch, bevor das Sheet erscheint.
 */
@Injectable({ providedIn: 'root' })
export class SheetService {
  private readonly injector = inject(Injector);
  private readonly backStack = inject(BackStackService);
  private readonly openRefs = new Set<Closable>();
  private navigating = false;

  constructor() {
    // Eine Navigation schließt offene Sheets, ohne die Historie anzufassen (das würde die Navigation umkehren).
    const router = inject(Router, { optional: true });
    const subscription = router?.events
      .pipe(filter((event) => event instanceof NavigationStart))
      .subscribe((event) => {
        if (event.navigationTrigger === 'popstate') return;
        this.navigating = true;
        [...this.openRefs].forEach((ref) => ref.close());
        this.navigating = false;
      });
    inject(DestroyRef).onDestroy(() => subscription?.unsubscribe());
    // Nach der ersten Seite im Leerlauf vorladen, damit das erste Sheet sofort aufgeht
    const firstRender = inject(FirstRenderService);
    effect(() => {
      if (firstRender.done()) untracked(() => void loadSheetOpener().catch(() => undefined));
    });
  }

  open<R = unknown, D = unknown, C = unknown>(
    component: Type<C>,
    options: SheetOptions<D>,
  ): SheetHandle<R> {
    let target: Closable | undefined;
    let cancelled = false;
    let early: R | undefined;
    // Bis der Dialog geladen ist, merkt sich das Schließen nur das Ergebnis
    const pending: Closable = {
      close: (value?: unknown) => {
        if (target) return target.close(value);
        cancelled = true;
        early = value as R | undefined;
      },
    };
    this.openRefs.add(pending);
    const entry = this.backStack.push(() => pending.close());
    const result = loadSheetOpener()
      .then(({ openSheet }) => {
        if (cancelled) return early;
        const sheet = openSheet<R, D, C>(this.injector, component, options);
        target = sheet.ref as Closable;
        return sheet.closed;
      })
      // Ohne nachladbaren Dialog (offline ohne Vorab-Cache) bleibt es beim Abbruch
      .catch(() => undefined)
      .finally(() => {
        this.openRefs.delete(pending);
        this.backStack.release(entry, { restoreHistory: !this.navigating });
      });
    return { result, close: (value?: R) => pending.close(value) };
  }
}
