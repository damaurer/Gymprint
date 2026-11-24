import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  afterNextRender,
  signal,
  viewChildren,
} from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { Icon } from '../../shared/icon/icon';
import { ICON_NAMES } from '../../shared/icon/icon-names';
import { Logo } from '../../shared/logo/logo';

type Theme = 'dark' | 'light';

/** Farb-Tokens mit Verwendung, in der Reihenfolge des Artboards „Tokens“. */
const COLORS = [
  'ground',
  'surface',
  'surface-alt',
  'control',
  'text',
  'text-strong',
  'text-secondary',
  'text-muted',
  'action',
  'action-text',
  'on-action',
  'ai',
  'ai-text',
  'ai-working',
  'notice',
  'notice-text',
  'error',
  'error-text',
] as const;

const TYPOGRAPHY = [
  { token: 'text-metric-xl', sample: '62,5', numeric: true },
  { token: 'text-metric-l', sample: '120', numeric: true },
  { token: 'text-metric-m', sample: '18.640', numeric: true },
  { token: 'text-title-l', sample: 'Tag B · Pull', numeric: false },
  { token: 'text-title-m', sample: 'Tag B · Pull', numeric: false },
  { token: 'text-body', sample: null, numeric: false },
  { token: 'text-body-s', sample: null, numeric: false },
  { token: 'text-label', sample: null, numeric: false },
] as const;

/**
 * Musterseite des Designsystems (#32, #33): zeigt alle Tokens, Symbole und das Logo nebeneinander in dunkel und hell.
 * Jede Hälfte setzt data-theme selbst, die Werte kommen also aus derselben Token-Quelle wie die App.
 */
@Component({
  selector: 'gp-design-system',
  imports: [Icon, Logo, TranslatePipe],
  templateUrl: './design-system.html',
  styleUrl: './design-system.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DesignSystem {
  protected readonly themes: readonly Theme[] = ['dark', 'light'];
  protected readonly colors = COLORS;
  protected readonly typography = TYPOGRAPHY;
  protected readonly spaces = [1, 2, 3, 4, 5, 6, 8] as const;
  protected readonly radii = ['s', 'm', 'l', 'xl', 'full'] as const;
  protected readonly icons = ICON_NAMES;

  /** Tatsächliche Werte je Design, aus dem berechneten Stil gelesen (zeigt, was der Browser anwendet). */
  protected readonly values = signal<Record<Theme, Record<string, string>>>({
    dark: {},
    light: {},
  });

  private readonly panels = viewChildren<ElementRef<HTMLElement>>('panel');

  constructor() {
    afterNextRender(() => {
      const values: Record<Theme, Record<string, string>> = { dark: {}, light: {} };
      for (const panel of this.panels()) {
        const element = panel.nativeElement;
        const theme = element.dataset['theme'] as Theme;
        const style = getComputedStyle(element);
        for (const color of COLORS) {
          values[theme][color] = style.getPropertyValue(`--gp-color-${color}`).trim();
        }
      }
      this.values.set(values);
    });
  }
}
