import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { PrivacyNotice } from '../../core/privacy/privacy';
import { Button } from '../../shared/ui/button/button';
import { PrivacyNoticeView } from './privacy-notice-view';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

/** Volltext der Hinweise als Sheet über der Abfrage (docs/04 §5.2). */
@Component({
  selector: 'gp-privacy-notice-sheet',
  imports: [Button, PrivacyNoticeView, TranslatePipe],
  template: `
    <gp-privacy-notice [notice]="notice" headingLevel="2" />
    <button gpButton="secondary" type="button" class="close" (click)="ref.close()">
      {{ 'privacy.consent.closeNotice' | translate }}
    </button>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-5);
    }

    .close {
      justify-self: start;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PrivacyNoticeSheet {
  protected readonly notice = inject<PrivacyNotice>(SHEET_DATA);
  protected readonly ref = inject(SheetRef);
}
