import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

export type RivalRevokeChoice = 'revoke' | 'pause';

export interface RivalRevokeData {
  /** Zahl der Verbindungen, wenn bekannt (online). */
  readonly connections: number | null;
}

/**
 * Widerruf der Einwilligung (#115, E-71, Artboard `EinwilligungWiderrufen`): nennt die Folgen und bietet statt des
 * Widerrufs „Nur pausieren“ an. Widerrufen ist endgültig; Blockierungen bleiben.
 */
@Component({
  selector: 'gp-rival-revoke-sheet',
  imports: [Button, Icon, TranslatePipe],
  template: `
    <div class="form">
      <h2 class="title">{{ 'settings.rivals.revokeSheet.title' | translate }}</h2>
      <p class="message">{{ 'settings.rivals.revokeSheet.message' | translate }}</p>
      <ul class="effects" role="list">
        <li>
          <gp-icon name="warning" />
          @if (data.connections) {
            {{
              'settings.rivals.revokeSheet.connectionsCount'
                | translate: { count: data.connections }
            }}
          } @else {
            {{ 'settings.rivals.revokeSheet.connections' | translate }}
          }
        </li>
        <li><gp-icon name="trash" />{{ 'settings.rivals.revokeSheet.messages' | translate }}</li>
        <li><gp-icon name="blocked" />{{ 'settings.rivals.revokeSheet.blocks' | translate }}</li>
        <li>
          <gp-icon name="shield-check" />{{ 'settings.rivals.revokeSheet.newConsent' | translate }}
        </li>
      </ul>
      <button
        gpButton="danger"
        type="button"
        data-testid="rival-revoke-confirm"
        (click)="ref.close('revoke')"
      >
        {{ 'settings.rivals.revokeSheet.confirm' | translate }}
      </button>
      <button
        gpButton="secondary"
        type="button"
        data-testid="rival-revoke-pause"
        (click)="ref.close('pause')"
      >
        {{ 'settings.rivals.revokeSheet.pause' | translate }}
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
    .effects {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }
    .effects li {
      display: flex;
      gap: var(--gp-space-2);
      align-items: flex-start;
      color: var(--gp-color-text);
    }
    .effects gp-icon {
      flex: none;
      color: var(--gp-color-error-text);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RivalRevokeSheet {
  protected readonly ref = inject<SheetRef<RivalRevokeChoice>>(SheetRef);
  protected readonly data = inject<RivalRevokeData>(SHEET_DATA);
}
