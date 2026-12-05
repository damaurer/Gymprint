import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { ABUSE_REASONS, ABUSE_TEXT_MAX, type AbuseReason } from '../../core/gyms/gym-history';
import { GymHistoryStore } from '../../core/gyms/gym-history.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { Button } from '../../shared/ui/button/button';
import { Field, Input } from '../../shared/ui/form/field';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

export interface AbuseReportData {
  readonly gymId: string;
  /** Gemeldete Änderung aus dem Verlauf, sonst das Gym. */
  readonly changeId: string | null;
}

/** Antwort des Sheets. */
export type AbuseReportResult = 'sent' | 'failed';

/**
 * Melden (#88, FA-GYM-15) für ein Gym oder eine einzelne Änderung: Grund aus fester Liste, optionaler Text. Die Meldung
 * geht an die Administration (#90); niemand sonst sieht, wer gemeldet hat. Nur online.
 */
@Component({
  selector: 'gp-abuse-report-sheet',
  imports: [Button, Field, Input, TranslatePipe],
  template: `
    <form class="form" novalidate (submit)="$event.preventDefault(); send()">
      <h2 class="title">
        {{ (data.changeId ? 'gyms.report.titleChange' : 'gyms.report.titleGym') | translate }}
      </h2>
      <fieldset class="reasons">
        <legend class="legend">{{ 'gyms.report.reason.label' | translate }}</legend>
        @for (option of reasons; track option) {
          <label class="reason">
            <input
              type="radio"
              name="reason"
              [value]="option"
              [checked]="reason() === option"
              (change)="reason.set(option)"
            />
            <span>{{ 'gyms.report.reason.' + option | translate }}</span>
          </label>
        }
      </fieldset>
      <gp-field
        [label]="'gyms.report.text' | translate"
        [hint]="'gyms.report.textHint' | translate"
      >
        <textarea
          gpInput
          rows="3"
          data-testid="abuse-text"
          [attr.maxlength]="textMax"
          [value]="text()"
          (input)="text.set($any($event.target).value)"
        ></textarea>
      </gp-field>
      <div class="actions">
        <!-- Nur online; nicht über gpOnlineOnly, weil es „disabled“ selbst setzt -->
        <button
          gpButton="primary"
          type="submit"
          data-testid="abuse-send"
          [disabled]="reason() === null || busy() || offline()"
          [attr.aria-describedby]="offline() ? 'abuse-offline' : null"
        >
          {{ 'gyms.report.send' | translate }}
        </button>
        @if (offline()) {
          <p id="abuse-offline" class="offline">{{ 'ui.onlineOnly.reason' | translate }}</p>
        }
        <button gpButton="secondary" type="button" (click)="ref.close()">
          {{ 'gyms.report.cancel' | translate }}
        </button>
      </div>
    </form>
  `,
  styles: `
    .form {
      display: grid;
      gap: var(--gp-space-4);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .reasons {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      border: 0;
    }

    .legend {
      margin-bottom: var(--gp-space-2);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-secondary);
    }

    .reason {
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
      min-height: var(--gp-touch-min);
      padding: var(--gp-space-2) var(--gp-space-3);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
      cursor: pointer;
    }

    .reason input {
      width: 20px;
      height: 20px;
      accent-color: var(--gp-color-action);
    }

    .offline {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .actions {
      display: grid;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AbuseReportSheet {
  protected readonly data = inject<AbuseReportData>(SHEET_DATA);
  protected readonly ref = inject<SheetRef<AbuseReportResult>>(SheetRef);
  private readonly history = inject(GymHistoryStore);
  protected readonly offline = inject(ConnectivityService).offline;

  protected readonly reasons = ABUSE_REASONS;
  protected readonly textMax = ABUSE_TEXT_MAX;
  protected readonly reason = signal<AbuseReason | null>(null);
  protected readonly text = signal('');
  protected readonly busy = signal(false);

  protected async send(): Promise<void> {
    const reason = this.reason();
    if (!reason || this.busy() || this.offline()) return;
    this.busy.set(true);
    try {
      await this.history.report(this.data.gymId, reason, this.text(), this.data.changeId);
      this.ref.close('sent');
    } catch {
      this.ref.close('failed');
    }
  }
}
