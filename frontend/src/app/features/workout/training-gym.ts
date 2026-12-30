import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import type { GymNotice } from '../../core/workout/workout-gym';
import { Button } from '../../shared/ui/button/button';
import { GymChip } from '../gym-choice/gym-chip';

/**
 * Gym im Training (#86): Gym-Chip zum Wechseln (prüft danach erneut) und der Hinweis `TrainingHinweis` vor dem ersten
 * Satz: „2 Übungen sind in diesem Gym nicht möglich“ mit „Ersatz ansehen“ bzw. „Ohne Gym: Ausführbarkeit nicht
 * geprüft“ mit „Gym wählen“ und „Verstanden“ (FA-GYM-26/27). Weicht das Gym vom Gym des Programms ab, nennt ein
 * Hinweis das Gym des Programms (FA-GYM-29, #109). Steht in der Kopfzeile über die ganze Breite.
 */
@Component({
  selector: 'gp-training-gym',
  imports: [Button, GymChip, TranslatePipe],
  template: `
    <gp-gym-chip [name]="name()" [busy]="busy()" (choose)="changeGym.emit()" />
    @if (programGym(); as programGym) {
      <p class="program-gym" role="note" data-testid="training-program-gym">
        {{ 'gym.check.otherProgramGym' | translate: { gym: programGym } }}
      </p>
    }
    @if (notice(); as notice) {
      <div class="notice" role="note" data-testid="training-notice" [attr.data-kind]="notice.kind">
        @if (notice.kind === 'withoutGym') {
          <p class="title">{{ 'gym.check.withoutTitle' | translate }}</p>
          <p class="text">{{ 'gym.check.withoutText' | translate }}</p>
          <div class="actions">
            <button
              gpButton="secondary"
              type="button"
              data-testid="notice-choose-gym"
              (click)="changeGym.emit()"
            >
              {{ 'gym.check.chooseGym' | translate }}
            </button>
            <button
              gpButton="text"
              type="button"
              data-testid="notice-ok"
              (click)="acknowledge.emit()"
            >
              {{ 'gym.check.understood' | translate }}
            </button>
          </div>
        } @else {
          <p class="title">
            {{
              (notice.indices.length === 1 ? 'gym.check.missingOne' : 'gym.check.missing')
                | translate: { count: notice.indices.length }
            }}
          </p>
          <div class="actions">
            <button
              gpButton="secondary"
              type="button"
              data-testid="notice-replacements"
              aria-haspopup="dialog"
              (click)="review.emit()"
            >
              {{ 'gym.check.review' | translate }}
            </button>
            <button
              gpButton="text"
              type="button"
              data-testid="notice-ok"
              (click)="acknowledge.emit()"
            >
              {{ 'gym.check.later' | translate }}
            </button>
          </div>
        }
      </div>
    }
  `,
  styles: `
    :host {
      grid-column: 1 / -1;
      display: grid;
      grid-template-columns: minmax(0, 1fr);
      justify-items: start;
      gap: var(--gp-space-2);
      min-width: 0;
    }

    .program-gym {
      margin: 0;
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    .notice {
      display: grid;
      gap: var(--gp-space-1);
      width: 100%;
      padding: var(--gp-space-3) var(--gp-space-4);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface);
    }

    .title {
      margin: 0;
      font: var(--gp-text-title-m);
    }

    .text {
      margin: 0;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .actions {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
      margin-top: var(--gp-space-1);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class TrainingGym {
  readonly name = input<string | null>(null);
  readonly busy = input(false);
  readonly notice = input<GymNotice | null>(null);
  /** Name des Programm-Gyms, wenn das Training in einem anderen Gym läuft (FA-GYM-29); sonst leer. */
  readonly programGym = input<string | null>(null);
  readonly changeGym = output<void>();
  readonly review = output<void>();
  readonly acknowledge = output<void>();
}
