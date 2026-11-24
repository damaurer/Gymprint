import { ChangeDetectionStrategy, Component } from '@angular/core';

import { InstallHint } from '../../shared/install/install-hint';
import { AppearanceSettings } from './appearance';

/** Einstellungen (docs/04 §5.12); weitere Teilansichten folgen mit #51. */
@Component({
  selector: 'gp-settings',
  imports: [AppearanceSettings, InstallHint],
  template: `
    <gp-appearance-settings />
    <gp-install-hint showStatus />
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-4);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Settings {}
