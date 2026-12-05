import { ChangeDetectionStrategy, Component } from '@angular/core';

import { InstallHint } from '../../shared/install/install-hint';
import { AccountSettings } from './account';
import { AppearanceSettings } from './appearance';
import { PrivacySettings } from './privacy';

/** Einstellungen (docs/04 §5.12); weitere Teilansichten folgen mit #51. */
@Component({
  selector: 'gp-settings',
  imports: [AccountSettings, AppearanceSettings, InstallHint, PrivacySettings],
  template: `
    <gp-appearance-settings />
    <gp-install-hint showStatus />
    <gp-privacy-settings />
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
