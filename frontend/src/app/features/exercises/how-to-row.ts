import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import type { ExerciseMediaSubject } from '../../core/exercises/exercise-media';
import { Button } from '../../shared/ui/button/button';
import { ExerciseMediaView } from './exercise-media';

/**
 * Ausführung neben der aktuellen Übung im Training und in der Einstellung einer Planübung auf dem Smartphone (ADR 0118): kleiner Clip links, daneben die
 * Schaltfläche für die große Ansicht mit Beschreibung (`HowToSheet`).
 */
@Component({
  selector: 'gp-how-to-row',
  imports: [Button, ExerciseMediaView, TranslatePipe],
  template: `
    <gp-exercise-media [exercise]="exercise()" [name]="name()" [compact]="true" />
    <button
      gpButton="secondary"
      type="button"
      data-testid="how-to-open"
      [attr.aria-label]="'workout.howToOpen' | translate: { name: name() }"
      (click)="opened.emit()"
    >
      {{ 'workout.howToShow' | translate }}
    </button>
  `,
  styles: `
    /* Zugeklapptes Foldable (unter etwa 350 px): Schaltfläche unter den Clip statt über den Rand */
    :host {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--gp-space-3);
      margin-bottom: var(--gp-space-2);
    }

    /* Umbruch erst, wenn das längste Wort nicht mehr neben den Clip passt; vorher bricht der Text in der Schaltfläche um */
    button {
      flex: 1 1 8.5rem;
      max-width: max-content;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class HowToRow {
  /** Übung für die Animation (Slug, Bewegungsmuster, Gerät). */
  readonly exercise = input.required<ExerciseMediaSubject>();
  /** Name der Übung für Screenreader. */
  readonly name = input.required<string>();
  /** Große Ansicht öffnen. */
  readonly opened = output();
}
