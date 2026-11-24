import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';

import { ICON_SPRITE_VERSION, IconName } from './icon-names';

/**
 * Symbol aus dem lokalen Sprite (#33). Mit `label` ist es ein Bild mit Namen für Screenreader,
 * ohne `label` rein dekorativ (aria-hidden). Eine Schaltfläche nur mit Symbol braucht entweder
 * `label` hier oder aria-label an der Schaltfläche; tools/icon-buttons.test.mjs prüft das.
 * Farbe über currentColor, Größe über --gp-icon-size, Strichstärke über --gp-icon-stroke.
 */
@Component({
  selector: 'gp-icon',
  template: `<svg aria-hidden="true" focusable="false"><use [attr.href]="href()" /></svg>`,
  styleUrl: './icon.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: {
    '[attr.role]': "label() ? 'img' : null",
    '[attr.aria-label]': 'label() || null',
    '[attr.aria-hidden]': "label() ? null : 'true'",
  },
})
export class Icon {
  readonly name = input.required<IconName>();
  readonly label = input<string>();

  protected readonly href = computed(
    () => `/icons/sprite.svg?v=${ICON_SPRITE_VERSION}#${this.name()}`,
  );
}
