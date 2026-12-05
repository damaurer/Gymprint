import { Dialog } from '@angular/cdk/dialog';
import { createBlockScrollStrategy, createGlobalPositionStrategy } from '@angular/cdk/overlay';
import { Injector, Type } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { SheetContainer } from './sheet-container';
import { SHEET_DATA, SheetRef } from './sheet-ref';
import { DIALOG_QUERY } from './sheet.service';

export interface OpenedSheet<R> {
  readonly ref: { close(result?: R): void };
  /** Ergebnis beim Schließen, nachdem der Wechsel der Haltepunkte abgemeldet ist. */
  readonly closed: Promise<R | undefined>;
}

/**
 * CDK-Dialog mit der Sheet-Hülle (#35). Nachgeladen über `SheetService` (#258): Dialog, Overlay und Portal sind
 * erst nötig, wenn das erste Sheet aufgeht, und gehören nicht zum ersten Seitenaufbau.
 */
export function openSheet<R, D, C>(
  injector: Injector,
  component: Type<C>,
  options: { label: string; data?: D },
): OpenedSheet<R> {
  const media = matchMedia(DIALOG_QUERY);
  const ref = injector.get(Dialog).open<R, D, C>(component, {
    container: SheetContainer,
    data: options.data,
    // Eigene Griffe für Sheets ohne CDK-Import (sheet-ref.ts); DIALOG_DATA und DialogRef gelten weiter
    providers: (dialogRef) => [
      { provide: SheetRef, useValue: dialogRef },
      { provide: SHEET_DATA, useValue: options.data },
    ],
    ariaLabel: options.label,
    ariaModal: true,
    autoFocus: 'dialog',
    restoreFocus: true,
    closeOnNavigation: false,
    hasBackdrop: true,
    backdropClass: 'gp-sheet-backdrop',
    panelClass: 'gp-sheet-pane',
    positionStrategy: position(injector, media.matches),
    scrollStrategy: createBlockScrollStrategy(injector),
  });
  const onBreakpoint = (event: MediaQueryListEvent) =>
    ref.overlayRef.updatePositionStrategy(position(injector, event.matches));
  media.addEventListener('change', onBreakpoint);
  const closed = firstValueFrom(ref.closed).finally(() =>
    media.removeEventListener('change', onBreakpoint),
  );
  return { ref, closed };
}

function position(injector: Injector, dialog: boolean) {
  const strategy = createGlobalPositionStrategy(injector).centerHorizontally();
  return dialog ? strategy.centerVertically() : strategy.bottom('0');
}
