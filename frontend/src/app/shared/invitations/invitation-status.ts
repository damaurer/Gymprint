import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { InvitationStatus } from '../../core/invitations/invitation';

/** Status einer Einladung als Punkt und Text, nie nur über Farbe (#46). */
@Component({
  selector: 'gp-invitation-status',
  imports: [TranslatePipe],
  template: `<span class="dot" aria-hidden="true"></span
    >{{ 'invitations.status.' + status() | translate }}`,
  styles: `
    :host {
      display: inline-flex;
      align-items: center;
      gap: var(--gp-space-2);
      font-weight: 600;
      /* Tabellenzellen brechen sonst mitten im Wort um („Angenomme-n“) */
      white-space: nowrap;
    }

    .dot {
      width: 8px;
      height: 8px;
      border-radius: var(--gp-radius-full);
      background: currentColor;
    }

    :host(.OPEN) {
      color: var(--gp-color-notice-text);
    }

    :host(.ACCEPTED) {
      color: var(--gp-color-action-text);
    }

    :host(.EXPIRED),
    :host(.REVOKED) {
      color: var(--gp-color-text-muted);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '[class]': 'status()' },
})
export class InvitationStatusBadge {
  readonly status = input.required<InvitationStatus>();
}
