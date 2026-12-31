import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { Icon } from '../../shared/icon/icon';

/**
 * Gym-Chip (#86, Dashboard und Training): Ortssymbol mit dem aktuellen Gym bzw. „Ohne Gym“; Antippen öffnet die
 * Gym-Auswahl. Während einer Bestimmung ein dezenter Ladezustand, bedienbar bleibt er trotzdem.
 */
@Component({
  selector: 'gp-gym-chip',
  imports: [Icon, TranslatePipe],
  template: `
    <button
      type="button"
      class="chip"
      data-testid="gym-chip"
      aria-haspopup="dialog"
      [attr.aria-busy]="busy() || null"
      [attr.aria-label]="
        (name() ? 'gym.chip.label' : 'gym.chip.labelNone') | translate: { name: name() }
      "
      (click)="choose.emit()"
    >
      <gp-icon name="location" [class.pulse]="busy()" />
      <span class="name">{{ name() ?? ('gym.chip.none' | translate) }}</span>
    </button>
  `,
  styles: `
    /* Ein langer Name wird gekürzt und macht die Seite nie breiter als das Display */
    :host {
      display: block;
      min-width: 0;
      max-width: 100%;
    }

    .chip {
      display: inline-flex;
      align-items: center;
      gap: var(--gp-space-1);
      max-width: 100%;
      min-height: var(--gp-touch-min);
      padding: 0 var(--gp-space-3);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-full);
      background: var(--gp-color-surface-alt);
      color: var(--gp-color-text);
      font: var(--gp-text-body-s);
      cursor: pointer;
    }

    gp-icon {
      flex: none;
    }

    .name {
      overflow: hidden;
      white-space: nowrap;
      text-overflow: ellipsis;
    }

    .pulse {
      opacity: 0.5;
    }

    @media (prefers-reduced-motion: no-preference) {
      .pulse {
        animation: gp-gym-chip-pulse 1.2s ease-in-out infinite alternate;
      }
    }

    @keyframes gp-gym-chip-pulse {
      from {
        opacity: 1;
      }
      to {
        opacity: 0.35;
      }
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class GymChip {
  /** Name des aktuellen Gyms; `null` = ohne Gym. */
  readonly name = input<string | null>(null);
  readonly busy = input(false);
  readonly choose = output<void>();
}
