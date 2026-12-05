import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import { Icon } from '../../shared/icon/icon';
import type { IconName } from '../../shared/icon/icon-names';

/** Art eines Kennzeichens; bestimmt Tönung und Symbol (Zustand nie nur über Farbe). */
export type GymBadgeKind =
  'home' | 'favorite' | 'provider' | 'blocked' | 'local' | 'warning' | 'shared';

const ICONS: Record<GymBadgeKind, IconName | null> = {
  home: 'home',
  favorite: 'star',
  provider: 'check',
  blocked: 'blocked',
  local: 'cloud-off',
  warning: 'warning',
  shared: 'share',
};

/** Kleines Kennzeichen an Gyms (#82): „festes Gym“, „Favorit“, „gesperrt“, „wird übertragen“ … */
@Component({
  selector: 'gp-gym-badge',
  imports: [Icon],
  template: `
    @if (icon(); as name) {
      <gp-icon [name]="name" />
    }
    <ng-content />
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
    :host(.home),
    :host(.shared),
    :host(.provider),
    :host(.favorite) {
      background:
        linear-gradient(var(--gp-color-action-tint), var(--gp-color-action-tint)),
        var(--gp-color-surface);
      color: var(--gp-color-action-text);
    }

    :host(.warning),
    :host(.local) {
      background:
        linear-gradient(var(--gp-color-notice-tint), var(--gp-color-notice-tint)),
        var(--gp-color-surface);
      color: var(--gp-color-notice-text);
    }

    :host(.blocked) {
      border: 1px solid var(--gp-color-outline);
      background: var(--gp-color-surface);
      color: var(--gp-color-error-text);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '[class]': 'kind()' },
})
export class GymBadge {
  readonly kind = input.required<GymBadgeKind>();
  protected icon(): IconName | null {
    return ICONS[this.kind()];
  }
}
