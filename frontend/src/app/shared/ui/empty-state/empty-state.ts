import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import { Icon } from '../../icon/icon';
import { IconName } from '../../icon/icon-names';

/**
 * Leerer Zustand (docs/04 §6): Symbol, Titel, ein Satz und genau eine Aktion, die weiterhilft.
 * Die Aktion kommt als Inhalt mit dem Attribut gpEmptyAction.
 */
@Component({
  selector: 'gp-empty-state',
  imports: [Icon],
  template: `
    @if (icon(); as icon) {
      <span class="badge"><gp-icon [name]="icon" /></span>
    }
    <h2 class="title">{{ title() }}</h2>
    <p class="text">{{ text() }}</p>
    <ng-content select="[gpEmptyAction]" />
  `,
  styles: `
    :host {
      display: grid;
      justify-items: center;
      gap: var(--gp-space-3);
      padding: var(--gp-space-8) var(--gp-space-4);
      text-align: center;
    }

    .badge {
      display: grid;
      place-items: center;
      width: var(--gp-mic-min);
      height: var(--gp-mic-min);
      border-radius: var(--gp-radius-full);
      background: var(--gp-color-action-tint);
      color: var(--gp-color-action-text);
      --gp-icon-size: 28px;
    }

    .title {
      font: var(--gp-text-title-m);
    }

    .text {
      max-width: 32rem;
      color: var(--gp-color-text-secondary);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class EmptyState {
  readonly title = input.required<string>();
  readonly text = input.required<string>();
  readonly icon = input<IconName>();
}
