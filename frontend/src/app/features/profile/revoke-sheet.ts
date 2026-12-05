import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { Button } from '../../shared/ui/button/button';
import { SheetRef } from '../../shared/ui/sheet/sheet-ref';

export type RevokeChoice = 'keep' | 'purge';

/**
 * Widerruf der Zustimmung zu Gesundheitsangaben (#105, docs/03 B8): wirkt ab dem nächsten Vorschlag, frühere
 * Antworten werden geschwärzt; die Angaben bleiben auf Wunsch oder werden gleich gelöscht („auch löschen“).
 */
@Component({
  selector: 'gp-profile-revoke-sheet',
  imports: [Button, TranslatePipe],
  template: `
    <div class="form">
      <h2 class="title">{{ 'profile.consent.revokeTitle' | translate }}</h2>
      <p class="message">{{ 'profile.consent.revokeMessage' | translate }}</p>
      <button
        gpButton="secondary"
        type="button"
        data-testid="profile-revoke-keep"
        (click)="close('keep')"
      >
        {{ 'profile.consent.keep' | translate }}
      </button>
      <button
        gpButton="danger"
        type="button"
        data-testid="profile-revoke-purge"
        (click)="close('purge')"
      >
        {{ 'profile.consent.purge' | translate }}
      </button>
    </div>
  `,
  styles: `
    .form {
      display: grid;
      gap: var(--gp-space-3);
    }
    .title {
      margin: 0;
      font: var(--gp-text-title-l);
      color: var(--gp-color-text-strong);
    }
    .message {
      margin: 0;
      color: var(--gp-color-text-secondary);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ProfileRevokeSheet {
  private readonly ref = inject<SheetRef<RevokeChoice>>(SheetRef);

  protected close(choice: RevokeChoice): void {
    this.ref.close(choice);
  }
}
