import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';
import { RivalAvatar } from './rival-avatar';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

export interface RivalEndSheetData {
  readonly mode: 'end' | 'block';
  /** Vorname des Kontrahenten. */
  readonly name: string;
  readonly fullName: string;
}

/**
 * Rückfrage vor „Verbindung beenden“ bzw. „Blockieren“ (FA-RIVAL-18, Artboards `KontrahentBeenden`,
 * `KontrahentBlockieren`): nennt die Folgen; die andere Seite erfährt nichts davon. Ergebnis `true` heißt bestätigt.
 */
@Component({
  selector: 'gp-rival-end-sheet',
  imports: [Button, Icon, OnlineOnly, RivalAvatar, TranslatePipe],
  template: `
    <div class="form">
      <gp-rival-avatar class="avatar" [name]="data.fullName" size="large" />
      <h2 class="title">
        {{ 'rivals.end.' + data.mode + '.title' | translate: { name: data.name } }}
      </h2>
      <p class="message">
        {{ 'rivals.end.' + data.mode + '.message' | translate: { name: data.name } }}
      </p>
      <ul class="effects" role="list">
        <li><gp-icon name="trash" />{{ 'rivals.end.history' | translate }}</li>
        <li>
          @if (data.mode === 'end') {
            <gp-icon name="qr-code" />{{ 'rivals.end.end.again' | translate }}
          } @else {
            <gp-icon name="blocked" />{{ 'rivals.end.block.undo' | translate }}
          }
        </li>
      </ul>
      <button
        gpButton="danger"
        gpOnlineOnly
        type="button"
        data-testid="rival-end-confirm"
        (click)="ref.close(true)"
      >
        {{ 'rivals.end.' + data.mode + '.confirm' | translate }}
      </button>
      <button gpButton="text" type="button" (click)="ref.close(false)">
        {{ 'rivals.end.cancel' | translate }}
      </button>
    </div>
  `,
  styles: `
    .form {
      display: grid;
      gap: var(--gp-space-3);
    }
    .avatar {
      justify-self: center;
    }
    .title {
      margin: 0;
      font: var(--gp-text-title-l);
      color: var(--gp-color-text-strong);
      text-align: center;
    }
    .message {
      margin: 0;
      color: var(--gp-color-text-secondary);
      text-align: center;
    }
    .effects {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0 0 var(--gp-space-2);
      padding: 0;
      list-style: none;
    }
    .effects li {
      display: flex;
      gap: var(--gp-space-2);
      align-items: center;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RivalEndSheet {
  protected readonly data = inject<RivalEndSheetData>(SHEET_DATA);
  protected readonly ref = inject<SheetRef<boolean>>(SheetRef);
}
