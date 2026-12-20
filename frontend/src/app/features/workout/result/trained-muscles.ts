import { ChangeDetectionStrategy, Component, computed, inject, input } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { FormatService } from '../../../core/format/format.service';
import {
  bodyMapHighlights,
  type MuscleRole,
  type TrainedMuscle,
} from '../../../core/workout/trained-muscles';
import { BodyMap } from '../../../shared/body-map/body-map';

/**
 * Inhalt der Karte „Trainierte Muskeln“ im Ergebnis (ADR 0121): Körperkarte von vorn und hinten, darunter dieselben
 * Muskeln als Text, getrennt nach Hauptmuskeln und mitbeteiligten, je mit den Sätzen. Die Überschriften der Listen
 * tragen die Farbe der Karte und sind damit zugleich die Legende.
 */
@Component({
  selector: 'gp-trained-muscles',
  imports: [BodyMap, TranslatePipe],
  template: `
    <div class="layout">
      <gp-body-map class="map" [highlights]="highlights()" />
      <div class="lists">
        @for (part of parts(); track part.role) {
          <div class="part" [attr.data-testid]="'trained-muscles-' + part.role">
            <h3 class="part-title">
              <span class="swatch" [class.secondary]="part.role === 'secondary'"></span>
              {{ 'workout.result.muscles.' + part.role | translate }}
            </h3>
            <ul class="list" role="list">
              @for (muscle of part.muscles; track muscle.group) {
                <li class="muscle" data-testid="trained-muscle">
                  <span class="name">{{
                    'exercises.value.muscleGroup.' + muscle.group | translate
                  }}</span>
                  {{ ' '
                  }}<span class="sets gp-num">{{
                    (muscle.sets === 1
                      ? 'workout.result.muscles.set'
                      : 'workout.result.muscles.sets'
                    ) | translate: { count: format.number(muscle.sets) }
                  }}</span>
                </li>
              }
            </ul>
          </div>
        }
      </div>
    </div>
  `,
  styles: `
    :host {
      display: block;
      container-type: inline-size;
    }

    .layout {
      display: grid;
      gap: var(--gp-space-4);
      grid-template-columns: minmax(0, 1fr);
    }

    @container (min-width: 26rem) {
      .layout {
        grid-template-columns: minmax(0, 3fr) minmax(0, 2fr);
        align-items: center;
      }
    }

    .lists {
      display: grid;
      gap: var(--gp-space-4);
    }

    .part {
      display: grid;
      gap: var(--gp-space-2);
    }

    .part-title {
      display: flex;
      align-items: center;
      gap: var(--gp-space-2);
      margin: 0;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
      font-weight: 600;
    }

    .swatch {
      flex: none;
      width: 0.75rem;
      height: 0.75rem;
      border-radius: var(--gp-radius-full);
      background: var(--gp-body-primary);
    }

    .swatch.secondary {
      background: var(--gp-body-secondary);
    }

    .list {
      display: grid;
      gap: var(--gp-space-1);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .muscle {
      display: flex;
      justify-content: space-between;
      gap: var(--gp-space-3);
      color: var(--gp-color-text);
      font: var(--gp-text-body);
    }

    .sets {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
      white-space: nowrap;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class TrainedMuscles {
  readonly muscles = input.required<readonly TrainedMuscle[]>();

  protected readonly format = inject(FormatService);
  protected readonly highlights = computed(() => bodyMapHighlights(this.muscles()));
  protected readonly parts = computed(() =>
    (['primary', 'secondary'] as const satisfies readonly MuscleRole[])
      .map((role) => ({
        role,
        muscles: this.muscles().filter((muscle) => muscle.role === role),
      }))
      .filter((part) => part.muscles.length > 0),
  );
}
