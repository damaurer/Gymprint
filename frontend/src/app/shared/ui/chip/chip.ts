import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import { Icon } from '../../icon/icon';

/**
 * Chip auf nativem <button> (docs/04 §6): sichtbar 32 px hoch, Trefferfläche 48 px.
 * `selected` setzt aria-pressed und zeigt zusätzlich ein Häkchen (Zustand nie nur über Farbe).
 */
@Component({
  // Attributselektor auf dem nativen Element, damit Rolle, Fokus und Tastatur erhalten bleiben
  // eslint-disable-next-line @angular-eslint/component-selector
  selector: 'button[gpChip]',
  imports: [Icon],
  template: `
    @if (selected()) {
      <gp-icon name="check" class="check" />
    }
    <ng-content />
  `,
  styleUrl: './chip.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: {
    class: 'gp-chip',
    '[attr.aria-pressed]': 'selected()',
    '[class.selected]': 'selected()',
  },
})
export class Chip {
  readonly selected = input(false);
}
