import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { Button } from '../../shared/ui/button/button';
import { Field, Input } from '../../shared/ui/form/field';
import { BAN_DURATIONS, type BanDuration, banUntil } from './moderation-sheets';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

/** Wie auf dem Server (`RivalAdminService.MAX_REASON`). */
export const RIVAL_REASON_MAX = 500;

export interface RivalExcludeData {
  /** Nummer der Person, schon formatiert („4.812“). */
  readonly number: string;
}

export interface RivalExcludeResult {
  readonly reason: string;
  /** ISO-Zeitpunkt oder `null` für dauerhaft. */
  readonly until: string | null;
}

/**
 * Person vom Kontrahenten-Modus ausschließen (#121, FA-RIVAL-21): Grund und Dauer (7, 30, 90 Tage oder dauerhaft).
 * Kontrahenten sehen danach nur „pausiert“.
 */
@Component({
  selector: 'gp-rival-exclude-sheet',
  imports: [Button, Field, Input, TranslatePipe],
  template: `
    <form class="sheet" (submit)="$event.preventDefault(); save()">
      <h2 class="title">{{ 'admin.rivalReports.exclude.title' | translate }}</h2>
      <p class="hint">
        {{ 'admin.rivalReports.exclude.hint' | translate: { number: data.number } }}
      </p>
      <gp-field
        [label]="'admin.rivalReports.exclude.reason' | translate"
        [required]="true"
        [error]="
          showError() && !reason().trim()
            ? ('admin.rivalReports.exclude.reasonMissing' | translate)
            : null
        "
      >
        <textarea
          gpInput
          rows="3"
          data-testid="rival-exclude-reason"
          [attr.maxlength]="reasonMax"
          [value]="reason()"
          (input)="reason.set($any($event.target).value)"
        ></textarea>
      </gp-field>
      <gp-field [label]="'admin.rivalReports.exclude.duration' | translate">
        <select
          gpInput
          data-testid="rival-exclude-duration"
          (change)="duration.set($any($event.target).value)"
        >
          @for (option of durations; track option) {
            <option [value]="option" [selected]="duration() === option">
              {{ 'admin.moderation.ban.durations.' + option | translate }}
            </option>
          }
        </select>
      </gp-field>
      <div class="buttons">
        <button gpButton="danger" type="submit" data-testid="rival-exclude-save">
          {{ 'admin.rivalReports.exclude.save' | translate }}
        </button>
        <button gpButton="secondary" type="button" (click)="ref.close()">
          {{ 'admin.moderation.cancel' | translate }}
        </button>
      </div>
    </form>
  `,
  styleUrl: './admin-sheet.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RivalExcludeSheet {
  protected readonly ref = inject<SheetRef<RivalExcludeResult>>(SheetRef);
  protected readonly data = inject<RivalExcludeData>(SHEET_DATA);
  protected readonly durations = BAN_DURATIONS;
  protected readonly reasonMax = RIVAL_REASON_MAX;
  protected readonly reason = signal('');
  protected readonly duration = signal<BanDuration>('30');
  protected readonly showError = signal(false);

  protected save(): void {
    const reason = this.reason().trim();
    if (!reason) {
      this.showError.set(true);
      return;
    }
    this.ref.close({ reason, until: banUntil(this.duration()) });
  }
}

/** Meldung mit Ergebnis schließen (#121); das Ergebnis ist Pflicht. */
@Component({
  selector: 'gp-rival-close-sheet',
  imports: [Button, Field, Input, TranslatePipe],
  template: `
    <form class="sheet" (submit)="$event.preventDefault(); save()">
      <h2 class="title">{{ 'admin.rivalReports.close.title' | translate }}</h2>
      <gp-field
        [label]="'admin.rivalReports.close.result' | translate"
        [required]="true"
        [hint]="'admin.rivalReports.close.hint' | translate"
        [error]="
          showError() && !result().trim()
            ? ('admin.rivalReports.close.resultMissing' | translate)
            : null
        "
      >
        <textarea
          gpInput
          rows="3"
          data-testid="rival-close-result"
          [attr.maxlength]="reasonMax"
          [value]="result()"
          (input)="result.set($any($event.target).value)"
        ></textarea>
      </gp-field>
      <div class="buttons">
        <button gpButton="primary" type="submit" data-testid="rival-close-save">
          {{ 'admin.rivalReports.close.save' | translate }}
        </button>
        <button gpButton="secondary" type="button" (click)="ref.close()">
          {{ 'admin.moderation.cancel' | translate }}
        </button>
      </div>
    </form>
  `,
  styleUrl: './admin-sheet.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RivalCloseSheet {
  protected readonly ref = inject<SheetRef<string>>(SheetRef);
  protected readonly reasonMax = RIVAL_REASON_MAX;
  protected readonly result = signal('');
  protected readonly showError = signal(false);

  protected save(): void {
    const result = this.result().trim();
    if (!result) {
      this.showError.set(true);
      return;
    }
    this.ref.close(result);
  }
}
