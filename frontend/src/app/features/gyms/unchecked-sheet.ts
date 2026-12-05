import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { Button } from '../../shared/ui/button/button';
import { SheetRef } from '../../shared/ui/sheet/sheet-ref';

/** Antwort bei „Fertig“ der Abhakliste. */
export type UncheckedChoice = 'drop' | 'keep';

/** Frage bei „Fertig“ der Abhakliste (#84, FA-GYM-07): nicht abgehakte Geräte weglassen oder „ungeprüft“ behalten? */
@Component({
  selector: 'gp-gym-unchecked-sheet',
  imports: [Button, TranslatePipe],
  template: `
    <h2 class="title">{{ 'gyms.checklist.uncheckedTitle' | translate }}</h2>
    <p class="message">{{ 'gyms.checklist.uncheckedText' | translate }}</p>
    <div class="actions">
      <button gpButton="primary" type="button" (click)="ref.close('drop')">
        {{ 'gyms.checklist.drop' | translate }}
      </button>
      <button gpButton="secondary" type="button" (click)="ref.close('keep')">
        {{ 'gyms.checklist.keep' | translate }}
      </button>
    </div>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-4);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .message {
      color: var(--gp-color-text-secondary);
    }

    .actions {
      display: grid;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class UncheckedSheet {
  protected readonly ref = inject<SheetRef<UncheckedChoice>>(SheetRef);
}
