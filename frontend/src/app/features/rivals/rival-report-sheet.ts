import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { ConnectivityService } from '../../core/offline/connectivity.service';
import { REPORT_REASONS, type RivalReportReason } from '../../core/rivals/rival-overview';
import { Button } from '../../shared/ui/button/button';
import { Chip } from '../../shared/ui/chip/chip';
import { Field, Input } from '../../shared/ui/form/field';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

export interface RivalReportSheetData {
  /** Vorname des Kontrahenten. */
  readonly name: string;
  /** Noch verbunden: dann „Verbindung danach beenden“ (vorausgewählt). */
  readonly connected: boolean;
}

export interface RivalReportChoice {
  readonly reason: RivalReportReason;
  readonly note: string;
  readonly end: boolean;
}

/** Höchstlänge der Beschreibung wie `RivalResource.ReportRequest`. */
export const REPORT_NOTE_MAX = 500;

/**
 * Melden eines Kontrahenten (Artboard `KontrahentMelden`): Anlass als Chip, optional kurz beschreiben, danach die
 * Verbindung beenden (vorausgewählt). Die gemeldete Person erfährt nicht, wer gemeldet hat.
 */
@Component({
  selector: 'gp-rival-report-sheet',
  imports: [Button, Chip, Field, Input, TranslatePipe],
  template: `
    <form class="form" (submit)="$event.preventDefault(); send()">
      <h2 class="title">{{ 'rivals.report.title' | translate: { name: data.name } }}</h2>
      <p class="message">{{ 'rivals.report.message' | translate: { name: data.name } }}</p>
      <div class="reasons" role="group" [attr.aria-label]="'rivals.report.reasonLabel' | translate">
        @for (option of reasons; track option) {
          <button
            gpChip
            type="button"
            [selected]="reason() === option"
            [attr.data-testid]="'rival-report-' + option"
            (click)="reason.set(option)"
          >
            {{ 'rivals.report.reason.' + option | translate }}
          </button>
        }
      </div>
      <gp-field [label]="'rivals.report.note' | translate">
        <textarea
          gpInput
          rows="3"
          [attr.maxlength]="noteMax"
          [value]="note()"
          (input)="note.set($any($event.target).value)"
          data-testid="rival-report-note"
        ></textarea>
      </gp-field>
      @if (data.connected) {
        <label class="check">
          <input
            type="checkbox"
            [checked]="end()"
            (change)="end.set($any($event.target).checked)"
            data-testid="rival-report-end"
          />
          <span>{{ 'rivals.report.end' | translate }}</span>
        </label>
      }
      <!-- Nur online; nicht über gpOnlineOnly, weil es „disabled“ selbst setzt -->
      <button
        gpButton="primary"
        type="submit"
        [disabled]="!reason() || offline()"
        [attr.aria-describedby]="offline() ? 'rival-report-offline' : null"
        data-testid="rival-report-send"
      >
        {{ 'rivals.report.send' | translate }}
      </button>
      @if (offline()) {
        <p id="rival-report-offline" class="message">{{ 'ui.onlineOnly.reason' | translate }}</p>
      }
    </form>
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
    .reasons {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }
    .check {
      display: flex;
      gap: var(--gp-space-2);
      align-items: center;
      min-height: 48px;
    }
    .check input {
      width: 20px;
      height: 20px;
      accent-color: var(--gp-color-action);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RivalReportSheet {
  protected readonly data = inject<RivalReportSheetData>(SHEET_DATA);
  private readonly ref = inject<SheetRef<RivalReportChoice>>(SheetRef);

  protected readonly offline = inject(ConnectivityService).offline;
  protected readonly reasons = REPORT_REASONS;
  protected readonly noteMax = REPORT_NOTE_MAX;
  protected readonly reason = signal<RivalReportReason | null>(null);
  protected readonly note = signal('');
  protected readonly end = signal(true);

  protected send(): void {
    const reason = this.reason();
    if (!reason || this.offline()) return;
    this.ref.close({
      reason,
      note: this.note().slice(0, REPORT_NOTE_MAX),
      end: this.data.connected && this.end(),
    });
  }
}
