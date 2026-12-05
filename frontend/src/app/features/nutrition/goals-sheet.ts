import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { GOAL_LIMITS, type NutritionGoals } from '../../core/nutrition/nutrition';
import { Button } from '../../shared/ui/button/button';
import { NumberInput } from '../../shared/ui/number-input/number-input';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

const STEPS: Readonly<Record<keyof NutritionGoals, number>> = {
  kcal: 50,
  proteinG: 5,
  carbsG: 5,
  fatG: 5,
  waterMl: 250,
};

/**
 * Tagesziele als Bottom Sheet (#93, FA-NUTR-05), geöffnet über das Menü der Kopfzeile: Kalorien, Protein,
 * Kohlenhydrate, Fett und Wasser. Neue Ziele gelten ab heute; vergangene Tage behalten ihre.
 */
@Component({
  selector: 'gp-nutrition-goals-sheet',
  imports: [Button, NumberInput, TranslatePipe],
  template: `
    <form class="form" novalidate (submit)="$event.preventDefault(); save()">
      <h2 class="title">{{ 'nutrition.goals.title' | translate }}</h2>
      <p class="hint">{{ 'nutrition.goals.hint' | translate }}</p>
      @for (field of fields; track field) {
        <gp-number-input
          [label]="'nutrition.goals.' + field | translate"
          [unit]="'nutrition.unit.' + field | translate"
          [step]="steps[field]"
          [min]="limits[field].min"
          [max]="limits[field].max"
          [value]="values()[field]"
          (valueChange)="set(field, $event)"
        />
      }
      <button gpButton type="submit" size="training" data-testid="nutrition-goals-save">
        {{ 'nutrition.goals.save' | translate }}
      </button>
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
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class NutritionGoalsSheet {
  private readonly ref = inject<SheetRef<NutritionGoals>>(SheetRef);
  protected readonly fields = ['kcal', 'proteinG', 'carbsG', 'fatG', 'waterMl'] as const;
  protected readonly steps = STEPS;
  protected readonly limits = GOAL_LIMITS;
  protected readonly values = signal<NutritionGoals>(inject<NutritionGoals>(SHEET_DATA));

  protected set(field: keyof NutritionGoals, value: number): void {
    this.values.update((values) => ({ ...values, [field]: Math.round(value) }));
  }

  protected save(): void {
    this.ref.close(this.values());
  }
}
