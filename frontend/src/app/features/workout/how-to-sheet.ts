import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import type { ExerciseMediaSubject } from '../../core/exercises/exercise-media';
import { SHEET_DATA } from '../../shared/ui/sheet/sheet-ref';
import { ExerciseMediaView } from '../exercises/exercise-media';

export interface HowToSheetData {
  /** Übung für die Animation (Slug, Bewegungsmuster, Gerät). */
  readonly exercise: ExerciseMediaSubject & { readonly movementPattern: string };
  /** Name der Übung als Titel. */
  readonly name: string;
  /** Beschreibung in der Sprache der Person, sonst `null`. */
  readonly description: string | null;
}

/**
 * Ausführung einer Übung im Training (ADR 0118): die Animation groß und darunter die Beschreibung, ohne das Training zu
 * verlassen. Öffnet sich aus dem kleinen Clip neben der aktuellen Übung.
 */
@Component({
  selector: 'gp-how-to-sheet',
  imports: [ExerciseMediaView, TranslatePipe],
  template: `
    <h2 class="title">{{ data.name }}</h2>
    <gp-exercise-media [exercise]="data.exercise" [name]="data.name" />
    @if (data.description; as description) {
      <section class="text">
        <h3 class="label">{{ 'workout.howTo' | translate }}</h3>
        <p class="description" data-testid="how-to-description">{{ description }}</p>
      </section>
    }
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .text {
      display: grid;
      gap: var(--gp-space-1);
    }

    .label {
      font: var(--gp-text-label);
      color: var(--gp-color-text-secondary);
    }

    .description {
      margin: 0;
      font: var(--gp-text-body);
      white-space: pre-line;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class HowToSheet {
  protected readonly data = inject<HowToSheetData>(SHEET_DATA);
}
