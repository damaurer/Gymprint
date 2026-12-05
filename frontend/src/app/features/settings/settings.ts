import { ChangeDetectionStrategy, Component } from '@angular/core';

import { InstallHint } from '../../shared/install/install-hint';
import { AccountSettings } from './account';
import { AppearanceSettings } from './appearance';
import { InvitationSettings } from './invitations';
import { PrivacySettings } from './privacy';
import { StorageSettings } from './storage';

/** Einstellungen (docs/04 §5.12); weitere Teilansichten folgen mit #51. */
@Component({
  selector: 'gp-settings',
  imports: [
    AccountSettings,
    AppearanceSettings,
    InstallHint,
    InvitationSettings,
    PrivacySettings,
    StorageSettings,
  ],
  template: `
    <gp-appearance-settings />
    <gp-install-hint showStatus />
    <gp-privacy-settings />
    <gp-invitation-settings />
    <gp-storage-settings />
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
