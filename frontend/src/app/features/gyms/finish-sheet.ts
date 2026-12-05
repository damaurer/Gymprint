import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { Button } from '../../shared/ui/button/button';
import { SheetRef } from '../../shared/ui/sheet/sheet-ref';

/** Antwort am Ende des Anlegens. */
export type FinishChoice = 'home' | 'favorite' | 'skip';

/** Frage am Ende von „Gym anlegen“ (#82): „Als festes Gym hinterlegen?“ bzw. „Zu Favoriten?“. */
@Component({
  selector: 'gp-gym-finish-sheet',
  imports: [Button, TranslatePipe],
  template: `
    <h2 class="title">{{ 'gyms.new.finishTitle' | translate }}</h2>
    <p class="message">{{ 'gyms.new.finishText' | translate }}</p>
    <div class="actions">
      <button gpButton="primary" type="button" (click)="ref.close('home')">
        {{ 'gyms.new.finishHome' | translate }}
      </button>
      <button gpButton="secondary" type="button" (click)="ref.close('favorite')">
        {{ 'gyms.new.finishFavorite' | translate }}
      </button>
      <button gpButton="text" type="button" (click)="ref.close('skip')">
        {{ 'gyms.new.finishSkip' | translate }}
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
export class FinishSheet {
  protected readonly ref = inject<SheetRef<FinishChoice>>(SheetRef);
}
