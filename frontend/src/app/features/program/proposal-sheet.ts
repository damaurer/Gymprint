import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import type { ProposalGyms } from '../../core/program/program';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { Button } from '../../shared/ui/button/button';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

/** Wert für „Ohne Gym“ in der Auswahl. */
export const WITHOUT_GYM = 'none';

/** Antwort des Sheets: ein Gym oder ausdrücklich keines (E-24). */
export interface ProposalSheetChoice {
  readonly gymId: string | null;
  readonly withoutGym: boolean;
}

/**
 * Gym bestätigen vor „Programm erstellen lassen“ (#107, FR-23): festes Gym, Standorte des Anbieters (meistgenutzter
 * vorbelegt) und mitgenutzte Homegyms; ohne Gym verbreitete Geräte mit Hinweis (E-24). Nur online.
 */
@Component({
  selector: 'gp-program-proposal-sheet',
  imports: [Button, TranslatePipe],
  template: `
    <form class="form" novalidate (submit)="$event.preventDefault(); confirm()">
      <h2 class="title">{{ 'programProposal.sheet.title' | translate }}</h2>
      <p class="hint">{{ 'programProposal.sheet.text' | translate }}</p>
      <fieldset class="gyms" data-testid="program-proposal-gyms">
        <legend class="legend">{{ 'programProposal.sheet.gym' | translate }}</legend>
        @for (option of data.options; track option.gymId) {
          <label class="gym">
            <input
              type="radio"
              name="gym"
              [value]="option.gymId"
              [checked]="choice() === option.gymId"
              (change)="choice.set(option.gymId)"
            />
            <span class="text">
              <span class="name">{{ option.name }}</span>
              <span class="meta">
                {{ 'programProposal.sheet.source.' + option.source | translate }}
                @if (option.city) {
                  · {{ option.city }}
                }
              </span>
            </span>
          </label>
        }
        <label class="gym">
          <input
            type="radio"
            name="gym"
            data-testid="program-proposal-without-gym"
            [value]="without"
            [checked]="choice() === without"
            (change)="choice.set(without)"
          />
          <span class="text">
            <span class="name">{{ 'programProposal.sheet.none' | translate }}</span>
          </span>
        </label>
      </fieldset>
      @if (choice() === without) {
        <p class="hint" data-testid="program-proposal-none-hint">
          {{ 'programProposal.sheet.noneHint' | translate }}
        </p>
      }
      <div class="actions">
        <button
          gpButton="primary"
          type="submit"
          data-testid="program-proposal-confirm"
          [disabled]="offline()"
          [attr.aria-describedby]="offline() ? 'proposal-offline' : null"
        >
          {{ 'programProposal.sheet.confirm' | translate }}
        </button>
        @if (offline()) {
          <p id="proposal-offline" class="hint">{{ 'ui.onlineOnly.reason' | translate }}</p>
        }
        <button gpButton="secondary" type="button" (click)="ref.close()">
          {{ 'programProposal.sheet.cancel' | translate }}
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
      margin: 0;
      font: var(--gp-text-title-l);
      color: var(--gp-color-text-strong);
    }
    .hint {
      margin: 0;
      font: var(--gp-text-body-s);
      color: var(--gp-color-text-secondary);
    }
    .gyms {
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
    .gym {
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
      min-height: var(--gp-touch-min);
      padding: var(--gp-space-2) var(--gp-space-3);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
      cursor: pointer;
    }
    .gym input {
      flex: none;
      width: 20px;
      height: 20px;
      accent-color: var(--gp-color-action);
    }
    .text {
      display: grid;
    }
    .name {
      font: var(--gp-text-body-m);
      color: var(--gp-color-text-strong);
    }
    .meta {
      font: var(--gp-text-body-s);
      color: var(--gp-color-text-secondary);
    }
    .actions {
      display: grid;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ProgramProposalSheet {
  protected readonly data = inject<ProposalGyms>(SHEET_DATA);
  protected readonly ref = inject<SheetRef<ProposalSheetChoice>>(SheetRef);
  protected readonly offline = inject(ConnectivityService).offline;
  protected readonly without = WITHOUT_GYM;

  protected readonly choice = signal<string>(this.data.defaultGymId ?? WITHOUT_GYM);

  protected confirm(): void {
    const choice = this.choice();
    this.ref.close(
      choice === WITHOUT_GYM
        ? { gymId: null, withoutGym: true }
        : { gymId: choice, withoutGym: false },
    );
  }
}
