import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';

import { Icon } from '../../shared/icon/icon';
import { initials, tone } from '../../shared/ui/avatar/avatar';
import type { RivalState } from '../../core/rivals/rival-overview';

/**
 * Initialen-Kreis eines Kontrahenten (docs/04 §5.21): Ring „in der letzten Stunde gestartet“, Punkt „heute trainiert“,
 * gedämpft „pausiert“, durchgestrichene Glocke „stumm“. Rein dekorativ; den Zustand nennt immer ein Text daneben bzw.
 * darunter, damit er nicht nur über Form und Farbe erkennbar ist.
 */
@Component({
  selector: 'gp-rival-avatar',
  imports: [Icon],
  template: `
    <span class="initials">{{ letters() }}</span>
    @if (state() === 'today') {
      <span class="dot"></span>
    }
    @if (muted()) {
      <span class="muted"><gp-icon name="bell-off" /></span>
    }
  `,
  styles: `
    :host {
      --gp-rival-avatar-size: 52px;
      --gp-rival-avatar-tone: var(--gp-color-action);

      position: relative;
      display: inline-grid;
      flex: none;
      place-items: center;
      width: var(--gp-rival-avatar-size);
      height: var(--gp-rival-avatar-size);
      border-radius: var(--gp-radius-full);
      background: color-mix(in srgb, var(--gp-rival-avatar-tone) 24%, var(--gp-color-surface));
      color: var(--gp-color-text);
    }
    :host(.small) {
      --gp-rival-avatar-size: 32px;
    }
    :host(.large) {
      --gp-rival-avatar-size: 72px;
    }
    .initials {
      font: var(--gp-text-body-s);
      font-family: var(--gp-font-display);
      font-weight: 700;
    }
    :host(.large) .initials {
      font: var(--gp-text-title-m);
      font-family: var(--gp-font-display);
    }
    :host(.tone-1) {
      --gp-rival-avatar-tone: var(--gp-color-ai);
    }
    :host(.tone-2) {
      --gp-rival-avatar-tone: var(--gp-color-ai-working);
    }
    :host(.tone-3) {
      --gp-rival-avatar-tone: var(--gp-color-notice);
    }
    :host(.tone-4) {
      --gp-rival-avatar-tone: var(--gp-chart-2);
    }
    :host(.tone-5) {
      --gp-rival-avatar-tone: var(--gp-color-error);
    }
    :host(.state-started) {
      box-shadow:
        0 0 0 2px var(--gp-color-ground),
        0 0 0 4px var(--gp-color-action);
    }
    :host(.state-paused) {
      background: var(--gp-color-surface);
      color: var(--gp-color-text-secondary);
    }
    .dot {
      position: absolute;
      right: 0;
      bottom: 0;
      width: 12px;
      height: 12px;
      border: 2px solid var(--gp-color-ground);
      border-radius: var(--gp-radius-full);
      background: var(--gp-color-action);
    }
    .muted {
      position: absolute;
      right: -4px;
      bottom: -4px;
      display: grid;
      place-items: center;
      width: 20px;
      height: 20px;
      border-radius: var(--gp-radius-full);
      background: var(--gp-color-surface);
      border: 2px solid var(--gp-color-ground);
      color: var(--gp-color-text-muted);
      --gp-icon-size: 12px;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: {
    'aria-hidden': 'true',
    '[class]': "'tone-' + toneIndex() + ' state-' + state() + ' ' + size()",
  },
})
export class RivalAvatar {
  readonly name = input.required<string>();
  readonly state = input<RivalState>('idle');
  readonly muted = input(false);
  readonly size = input<'small' | 'medium' | 'large'>('medium');

  protected readonly letters = computed(() => initials(this.name()));
  protected readonly toneIndex = computed(() => tone(this.name()));
}
