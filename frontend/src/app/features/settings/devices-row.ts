import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';

import { PushService } from '../../core/notifications/push.service';
import { LocalStore } from '../../core/offline/local-store.service';
import { Icon } from '../../shared/icon/icon';
import { Card } from '../../shared/ui/card/card';

/**
 * Zeile „Geräte“ in der Gruppe „App und Daten“ (#91): Benachrichtigungen dieses Geräts und nicht übertragene
 * Änderungen als Kurzstand (die Warteschlange bleibt so auf der Einstellungsseite sichtbar, #49).
 */
@Component({
  selector: 'gp-devices-row',
  imports: [Card, Icon, RouterLink, TranslatePipe],
  template: `
    <gp-card>
      <a class="row" routerLink="/settings/devices" data-testid="settings-devices">
        <span class="text">
          <span class="label">{{ 'settings.devices.title' | translate }}</span>
          <span class="hint">{{ hint() | translate }}</span>
          <span class="hint">
            {{
              (store.pendingChanges() > 0
                ? 'settings.storage.pending'
                : 'settings.storage.noPending'
              ) | translate: { count: store.pendingChanges() }
            }}
          </span>
        </span>
        <gp-icon name="chevron-right" />
      </a>
    </gp-card>
  `,
  styles: `
    .row {
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
      min-height: var(--gp-touch-min);
      color: var(--gp-color-text);
      text-decoration: none;
    }

    .text {
      display: grid;
      flex: 1;
    }

    .hint {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    gp-icon {
      color: var(--gp-color-text-muted);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DevicesRow {
  private readonly push = inject(PushService);
  protected readonly store = inject(LocalStore);

  protected readonly hint = computed(() =>
    this.push.status() === 'on' ? 'settings.devices.rowOn' : 'settings.devices.rowOff',
  );
}
