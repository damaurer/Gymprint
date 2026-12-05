import { ChangeDetectionStrategy, Component } from '@angular/core';

import { AppearanceSettings } from './appearance';

/** Einstellungen (docs/04 §5.12); weitere Teilansichten folgen mit #51. */
@Component({
  selector: 'gp-settings',
  imports: [AppearanceSettings],
  template: `<gp-appearance-settings />`,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Settings {}
