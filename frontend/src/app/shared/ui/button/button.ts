import { ChangeDetectionStrategy, Component, input } from '@angular/core';

export type ButtonVariant = 'primary' | 'secondary' | 'text' | 'danger' | 'icon';
export type ButtonSize = 'default' | 'training';

/**
 * Schaltfläche auf nativem <button> oder <a> (docs/04 §6). `primary` ist die eine Aktion in der
 * Akzentfarbe, `danger` trägt immer Text, `icon` braucht aria-label (tools/icons.test.mjs prüft das).
 * Trefferfläche mindestens 48 px, `size="training"` 56 px.
 */
@Component({
  // Attributselektor auf dem nativen Element, damit Rolle, Fokus und Tastatur erhalten bleiben
  // eslint-disable-next-line @angular-eslint/component-selector
  selector: 'button[gpButton], a[gpButton]',
  template: '<ng-content />',
  styleUrl: './button.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: {
    class: 'gp-button',
    '[class]': "'gp-button--' + variant() + ' gp-button--' + size()",
  },
})
export class Button {
  /** `<button gpButton>` ohne Wert ist die Hauptaktion. */
  readonly variant = input<ButtonVariant, ButtonVariant | ''>('primary', {
    alias: 'gpButton',
    transform: (value) => value || 'primary',
  });
  readonly size = input<ButtonSize>('default');
}
