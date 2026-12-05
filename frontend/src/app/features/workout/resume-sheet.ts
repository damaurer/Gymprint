import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { Button } from '../../shared/ui/button/button';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

export interface ResumeSheetData {
  /** Plan des laufenden Trainings; ohne Plan ein freies Training. */
  readonly runningPlan: string | null;
  /** Plan, der gestartet werden sollte. */
  readonly requestedPlan: string;
  /** Erfasste Sätze im laufenden Training. */
  readonly loggedSets: number;
}

export type ResumeChoice = 'resume' | 'discard';

/**
 * FR-01: Es gibt höchstens ein aktives Training. Ein neuer Start fragt, ob das laufende fortgesetzt oder verworfen
 * wird; Verwerfen fragt danach noch einmal nach (der Fortschritt geht verloren).
 */
@Component({
  selector: 'gp-resume-sheet',
  imports: [Button, TranslatePipe],
  template: `
    <h2 class="title">{{ 'workout.resume.title' | translate }}</h2>
    <p class="message">
      {{
        'workout.resume.message'
          | translate
            : {
                running: data.runningPlan ?? ('workout.freeWorkout' | translate),
                requested: data.requestedPlan,
                count: data.loggedSets,
              }
      }}
    </p>
    <div class="actions">
      <button
        gpButton
        size="training"
        type="button"
        data-testid="resume"
        (click)="choose('resume')"
      >
        {{ 'workout.resume.resume' | translate }}
      </button>
      <button gpButton="danger" type="button" data-testid="discard" (click)="choose('discard')">
        {{ 'workout.resume.discard' | translate }}
      </button>
    </div>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-4);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .message {
      margin: 0;
      color: var(--gp-color-text-secondary);
    }

    .actions {
      display: grid;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ResumeSheet {
  protected readonly data = inject<ResumeSheetData>(SHEET_DATA);
  private readonly ref = inject<SheetRef<ResumeChoice>>(SheetRef);

  protected choose(choice: ResumeChoice): void {
    this.ref.close(choice);
  }
}
