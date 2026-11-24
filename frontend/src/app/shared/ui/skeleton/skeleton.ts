import { ChangeDetectionStrategy, Component, input } from '@angular/core';

/**
 * Platzhalter beim Laden in der Form des Inhalts (docs/04 §6). Für Screenreader verborgen; der
 * umgebende Bereich setzt aria-busy und nennt den Ladezustand bei Bedarf als Text.
 * Der Schimmer folgt --gp-motion-flow und steht bei „Bewegung reduzieren“ still.
 */
@Component({
  selector: 'gp-skeleton',
  template: '',
  styles: `
    :host {
      display: block;
      width: var(--gp-skeleton-width, 100%);
      height: var(--gp-skeleton-height, 16px);
      border-radius: var(--gp-radius-s);
      background: linear-gradient(
        90deg,
        var(--gp-color-control) 0%,
        var(--gp-color-surface-alt) 50%,
        var(--gp-color-control) 100%
      );
      background-size: 200% 100%;
      animation: gp-flow var(--gp-motion-flow);
    }

    :host(.text) {
      height: 1em;
      border-radius: var(--gp-radius-s);
    }

    :host(.circle) {
      width: var(--gp-skeleton-width, var(--gp-touch-min));
      height: var(--gp-skeleton-width, var(--gp-touch-min));
      border-radius: var(--gp-radius-full);
    }

    :host(.card) {
      height: var(--gp-skeleton-height, 120px);
      border-radius: var(--gp-radius-l);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: {
    'aria-hidden': 'true',
    '[class]': 'shape()',
    '[style.--gp-skeleton-width]': 'width()',
    '[style.--gp-skeleton-height]': 'height()',
  },
})
export class Skeleton {
  readonly shape = input<'text' | 'block' | 'circle' | 'card'>('text');
  readonly width = input<string>();
  readonly height = input<string>();
}
