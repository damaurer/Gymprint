import { ChangeDetectionStrategy, Component, input } from '@angular/core';

/**
 * Bildmarke „Der Abdruck“ aus dem Artboard „Logo“ (#33): vier Bögen, runde Enden, Strich 1/14 der Breite.
 * `compact` zeigt die Variante mit drei Bögen für 16 px. Farbe über currentColor; das Leuchten gehört
 * zur App, nicht zur Marke, und kommt bei Bedarf von außen (z. B. --gp-glow-text als filter).
 * Mit `decorative` ist die Marke für Screenreader verborgen, sonst heißt sie „Gymprint“ (Markenname).
 */
@Component({
  selector: 'gp-logo',
  template: `
    <svg viewBox="0 0 28 28" aria-hidden="true" focusable="false">
      @if (compact()) {
        <path d="M3 12a12 12 0 0 1 22 0" />
        <path d="M7 18a7 7 0 0 1 14 0v2" />
        <path d="M14 18v6" />
      } @else {
        <path d="M3 12a12 12 0 0 1 22 0" />
        <path d="M6 17a8 8 0 0 1 16 0v2" />
        <path d="M10 20v-2a4 4 0 0 1 8 0v4" />
        <path d="M14 18v6" />
      }
    </svg>
  `,
  styles: `
    :host {
      display: inline-flex;
      flex: none;
      width: var(--gp-logo-size, 28px);
      height: var(--gp-logo-size, 28px);
    }

    svg {
      width: 100%;
      height: 100%;
      fill: none;
      stroke: currentColor;
      stroke-width: 2;
      stroke-linecap: round;
    }

    :host(.compact) svg {
      stroke-width: 3;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: {
    '[class.compact]': 'compact()',
    '[attr.role]': "decorative() ? null : 'img'",
    '[attr.aria-label]': "decorative() ? null : 'Gymprint'",
    '[attr.aria-hidden]': "decorative() ? 'true' : null",
  },
})
export class Logo {
  readonly compact = input(false);
  readonly decorative = input(false);
}
