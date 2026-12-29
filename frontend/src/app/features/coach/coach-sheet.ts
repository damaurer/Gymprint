import { ChangeDetectionStrategy, Component, inject } from '@angular/core';

import { SheetRef } from '../../shared/ui/sheet/sheet-ref';
import { CoachChat } from './coach-chat';

/**
 * Chat des KI-Trainers als Sheet (ADR 0124): im Vollbild-Training ohne Navigation, damit man fragen kann, ohne das
 * Training zu verlassen. Derselbe {@link CoachChat} wie auf der Seite, fast über die ganze Höhe.
 */
@Component({
  selector: 'gp-coach-sheet',
  imports: [CoachChat],
  template: `<gp-coach-chat variant="sheet" (closePanel)="ref.close()" />`,
  styles: `
    :host {
      display: block;
      height: calc(
        100dvh - 2 *
          var(--gp-space-8) - var(--gp-space-6) - env(safe-area-inset-top) - env(
            safe-area-inset-bottom
          )
      );
    }

    gp-coach-chat {
      height: 100%;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class CoachSheet {
  protected readonly ref = inject(SheetRef);
}
