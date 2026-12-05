import { ChangeDetectionStrategy, Component } from '@angular/core';

import { InstallHint } from '../../shared/install/install-hint';
import { AccountSettings } from './account';
import { AppearanceSettings } from './appearance';

/** Einstellungen (docs/04 §5.12); weitere Teilansichten folgen mit #51. */
@Component({
  selector: 'gp-settings',
  imports: [AccountSettings, AppearanceSettings, InstallHint],
  template: `
    <gp-appearance-settings />
    <gp-install-hint showStatus />
    <gp-account-settings />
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
