import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { type LibraryExercise, originBadge } from '../../core/exercises/exercise-library';
import { Icon } from '../../shared/icon/icon';

/**
 * Textkennzeichen der Herkunft (docs/04 §5.9): „geprüft“ mit Häkchen, „eigen“ umrandet, sonst Herkunft und
 * „ungeprüft“ als Text in Hinweisfarbe. Der Zustand steht immer im Text, die Farbe ist nur Zusatz.
 */
@Component({
  selector: 'gp-origin-badge',
  imports: [Icon, TranslatePipe],
  template: `
    @if (badge() === 'reviewed') {
      <gp-icon name="check" />
    }
    {{ 'exercises.badge.' + badge() | translate }}
  `,
  styles: `
    :host {
      display: inline-flex;
      flex: none;
      align-items: center;
      gap: var(--gp-space-1);
      padding: 2px var(--gp-space-2);
      border-radius: var(--gp-radius-full);
      background: var(--gp-color-surface-alt);
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-label);
      white-space: nowrap;
      --gp-icon-size: 14px;
    }

    /* Tönungen über der Fläche, damit der Kontrast auf jedem Untergrund reicht */
    :host(.reviewed) {
      background:
        linear-gradient(var(--gp-color-action-tint), var(--gp-color-action-tint)),
        var(--gp-color-surface);
      color: var(--gp-color-action-text);
    }

    :host(.own) {
      border: 1px solid var(--gp-color-outline);
      background: var(--gp-color-surface);
      color: var(--gp-color-text);
    }

    :host(.member),
    :host(.agent) {
      background:
        linear-gradient(var(--gp-color-notice-tint), var(--gp-color-notice-tint)),
        var(--gp-color-surface);
      color: var(--gp-color-notice-text);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '[class]': 'badge()' },
})
export class OriginBadge {
  readonly exercise =
    input.required<Pick<LibraryExercise, 'origin' | 'reviewStatus' | 'visibility'>>();
  protected readonly badge = computed(() => originBadge(this.exercise()));
}
