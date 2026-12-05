import { ChangeDetectionStrategy, Component } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { PushSettings } from './push';
import { StorageSettings } from './storage';

/**
 * Einstellungen → Geräte (#91, FA-SET-09, FA-NOTI-05): Benachrichtigungen dieses Geräts und aller Geräte der Person,
 * Offline-Daten dieses Geräts.
 */
@Component({
  selector: 'gp-devices',
  imports: [PushSettings, StorageSettings, TranslatePipe],
  template: `
    <section class="group" aria-labelledby="devices-push">
      <h2 id="devices-push" class="group-title">
        {{ 'settings.devices.groups.push' | translate }}
      </h2>
      <gp-push-settings />
    </section>
    <section class="group" aria-labelledby="devices-storage">
      <h2 id="devices-storage" class="group-title">
        {{ 'settings.devices.groups.storage' | translate }}
      </h2>
      <gp-storage-settings />
    </section>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-6);
      max-width: 720px;
    }

    .group {
      display: grid;
      gap: var(--gp-space-3);
    }

    .group-title {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Devices {}
