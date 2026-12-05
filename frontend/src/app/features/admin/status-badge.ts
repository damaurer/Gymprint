import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

/**
 * Zustand eines Dienstes (UP, DOWN, OUT_OF_SERVICE, UNKNOWN, DEGRADED für eingeschränkt, z. B. Photon, #81) als Punkt und Text, nie nur über Farbe
 * (Artboard Admin, „Herstellerquellen“).
 */
@Component({
  selector: 'gp-status-badge',
  imports: [TranslatePipe],
  template: `<span class="dot" aria-hidden="true"></span>{{ label() | translate }}`,
  styles: `
    :host {
      display: inline-flex;
      align-items: center;
      gap: var(--gp-space-2);
      font-weight: 600;
    }

    .dot {
      width: 8px;
      height: 8px;
      border-radius: var(--gp-radius-full);
      background: currentColor;
    }

    :host(.up) {
      color: var(--gp-color-action-text);
    }

    :host(.warn) {
      color: var(--gp-color-notice-text);
    }

    :host(.down) {
      color: var(--gp-color-error-text);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '[class]': 'tone()' },
})
export class StatusBadge {
  readonly status = input.required<string>();

  protected readonly tone = computed(() => {
    switch (this.status()) {
      case 'UP':
        return 'up';
      case 'DOWN':
        return 'down';
      default:
        return 'warn';
    }
  });

  protected readonly label = computed(() => {
    const known = ['UP', 'DOWN', 'OUT_OF_SERVICE', 'UNKNOWN', 'DEGRADED'];
    return known.includes(this.status()) ? `admin.status.${this.status()}` : this.status();
  });
}
