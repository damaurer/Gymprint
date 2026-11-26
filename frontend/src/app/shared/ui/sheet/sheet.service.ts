import { Dialog, DialogRef } from '@angular/cdk/dialog';
import { createBlockScrollStrategy, createGlobalPositionStrategy } from '@angular/cdk/overlay';
import { DestroyRef, Injectable, Injector, Type, inject } from '@angular/core';
import { NavigationStart, Router } from '@angular/router';
import { firstValueFrom, filter } from 'rxjs';

import { BackStackService } from '../../../core/navigation/back-stack.service';
import { SheetContainer } from './sheet-container';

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

/**
 * Öffnet Komponenten als Bottom Sheet bzw. ab 900 px als Dialog (#35). Inhalt bekommt die Daten über
 * DIALOG_DATA und schließt mit DialogRef.close(ergebnis). Jedes Sheet steht im BackStackService,
 * damit die Zurück-Geste zuerst das Sheet schließt.
 */
@Injectable({ providedIn: 'root' })
export class SheetService {
  private readonly dialog = inject(Dialog);
  private readonly injector = inject(Injector);
  private readonly backStack = inject(BackStackService);
  private readonly openRefs = new Set<DialogRef<unknown>>();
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
  }

  open<R = unknown, D = unknown, C = unknown>(
    component: Type<C>,
    options: SheetOptions<D>,
  ): SheetHandle<R> {
    const media = matchMedia(DIALOG_QUERY);
    const ref = this.dialog.open<R, D, C>(component, {
      container: SheetContainer,
      data: options.data,
      ariaLabel: options.label,
      ariaModal: true,
      autoFocus: 'dialog',
      restoreFocus: true,
      closeOnNavigation: false,
      hasBackdrop: true,
      backdropClass: 'gp-sheet-backdrop',
      panelClass: 'gp-sheet-pane',
      positionStrategy: this.position(media.matches),
      scrollStrategy: createBlockScrollStrategy(this.injector),
    });
    this.openRefs.add(ref as DialogRef<unknown>);

    const onBreakpoint = (event: MediaQueryListEvent) =>
      ref.overlayRef.updatePositionStrategy(this.position(event.matches));
    media.addEventListener('change', onBreakpoint);

    const entry = this.backStack.push(() => ref.close());
    const result = firstValueFrom(ref.closed).finally(() => {
      media.removeEventListener('change', onBreakpoint);
      this.openRefs.delete(ref as DialogRef<unknown>);
      this.backStack.release(entry, { restoreHistory: !this.navigating });
    });
    return { result, close: (value?: R) => ref.close(value) };
  }

  private position(dialog: boolean) {
    const strategy = createGlobalPositionStrategy(this.injector).centerHorizontally();
    return dialog ? strategy.centerVertically() : strategy.bottom('0');
  }
}
