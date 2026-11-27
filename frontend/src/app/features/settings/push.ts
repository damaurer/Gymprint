import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  computed,
  inject,
  signal,
} from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { PushDevice, PushService } from '../../core/notifications/push.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { InstallHint } from '../../shared/install/install-hint';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { List } from '../../shared/ui/list/list';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';
import { ToastService } from '../../shared/ui/toast/toast.service';

/** Schritte je Anleitung bei blockierter Erlaubnis (`settings.devices.blocked.<guide>.<n>`). */
const GUIDE_STEPS = 3;

/**
 * Benachrichtigungen unter Einstellungen → Geräte (#91, FA-NOTI-05/-06, FA-SET-09, docs/07 10.1): Zustand auf
 * diesem Gerät mit „Aktivieren“ (kurze Erklärung vorab), Anleitung bei blockierter Erlaubnis, Installationshinweis auf
 * iOS, „Test senden“ und alle Geräte mit Benachrichtigungen, je Gerät entfernbar. Die Liste braucht eine Verbindung.
 */
@Component({
  selector: 'gp-push-settings',
  imports: [Button, Card, Icon, InstallHint, List, OnlineOnly, TranslatePipe],
  template: `
    @let state = push.status();
    <gp-card class="device" data-testid="push-status">
      <h3 class="title">{{ 'settings.devices.push.title' | translate }}</h3>
      @switch (state) {
        @case ('on') {
          <p class="status">
            <gp-icon name="bell" />
            {{ 'settings.devices.push.on' | translate }}
          </p>
          <div class="actions">
            <button
              gpButton
              type="button"
              data-testid="push-test"
              gpOnlineOnly
              [disabled]="busy() || offline()"
              (click)="sendTest()"
            >
              {{ 'settings.devices.push.test' | translate }}
            </button>
            <button
              gpButton="secondary"
              type="button"
              gpOnlineOnly
              [disabled]="busy() || offline()"
              (click)="disable()"
            >
              {{ 'settings.devices.push.disable' | translate }}
            </button>
          </div>
        }
        @case ('off') {
          <p class="hint">{{ 'settings.devices.push.explain' | translate }}</p>
          <button
            gpButton
            type="button"
            data-testid="push-enable"
            gpOnlineOnly
            [disabled]="busy() || offline()"
            (click)="enable()"
          >
            <gp-icon name="bell" />
            {{ 'settings.devices.push.enable' | translate }}
          </button>
        }
        @case ('blocked') {
          <p class="status">
            <gp-icon name="bell-off" />
            {{ 'settings.devices.push.blocked' | translate }}
          </p>
          <ol class="steps" data-testid="push-blocked-steps">
            @for (step of steps(); track step) {
              <li>{{ step | translate }}</li>
            }
          </ol>
        }
        @case ('ios-install') {
          <p class="hint">{{ 'settings.devices.push.iosInstall' | translate }}</p>
        }
        @case ('unavailable') {
          <p class="hint">{{ 'settings.devices.push.unavailable' | translate }}</p>
        }
        @default {
          <p class="hint">{{ 'settings.devices.push.unsupported' | translate }}</p>
        }
      }
    </gp-card>
    @if (state === 'ios-install') {
      <gp-install-hint />
    }

    <gp-card class="list">
      <h3 class="title">{{ 'settings.devices.list.title' | translate }}</h3>
      @if (offline()) {
        <p class="hint">{{ 'settings.devices.list.offline' | translate }}</p>
      } @else if (devices(); as list) {
        @if (list.length === 0) {
          <p class="hint">{{ 'settings.devices.list.empty' | translate }}</p>
        } @else {
          <ul gpList data-testid="push-devices">
            @for (device of list; track device.id) {
              <li>
                <span class="text">
                  <span class="label">
                    {{ device.deviceLabel || ('settings.devices.list.unnamed' | translate) }}
                    @if (device.current) {
                      <span class="current">{{ 'settings.devices.list.current' | translate }}</span>
                    }
                  </span>
                  <span class="hint">{{ lastDelivery(device) }}</span>
                </span>
                <button
                  gpButton="icon"
                  type="button"
                  [attr.aria-label]="
                    'settings.devices.list.remove'
                      | translate
                        : {
                            device:
                              device.deviceLabel || ('settings.devices.list.unnamed' | translate),
                          }
                  "
                  [disabled]="busy()"
                  (click)="remove(device)"
                >
                  <gp-icon name="trash" />
                </button>
              </li>
            }
          </ul>
        }
      } @else if (failed()) {
        <p class="hint">{{ 'settings.devices.list.failed' | translate }}</p>
      }
    </gp-card>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
    }

    gp-card {
      display: grid;
      gap: var(--gp-space-3);
      justify-items: start;
    }

    gp-card.list {
      justify-items: stretch;
    }

    .title {
      font: var(--gp-text-title-m);
    }

    .status {
      display: flex;
      align-items: center;
      gap: var(--gp-space-2);
    }

    .actions {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }

    .steps {
      display: grid;
      gap: var(--gp-space-2);
      padding-inline-start: var(--gp-space-5);
    }

    .text {
      display: grid;
      flex: 1;
    }

    .hint {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .current {
      margin-inline-start: var(--gp-space-2);
      color: var(--gp-color-action-text);
      font: var(--gp-text-label);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PushSettings implements OnInit {
  protected readonly push = inject(PushService);
  private readonly format = inject(FormatService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);
  protected readonly offline = inject(ConnectivityService).offline;

  protected readonly busy = signal(false);
  protected readonly devices = signal<PushDevice[] | null>(null);
  protected readonly failed = signal(false);

  protected readonly steps = computed(() =>
    Array.from(
      { length: GUIDE_STEPS },
      (_, index) => `settings.devices.blocked.${this.push.guide}.${index + 1}`,
    ),
  );

  async ngOnInit(): Promise<void> {
    await this.push.refresh();
    await this.load();
  }

  protected async enable(): Promise<void> {
    await this.run(async () => {
      const status = await this.push.enable();
      if (status === 'on') this.toast('settings.devices.push.enabled');
    });
  }

  protected async disable(): Promise<void> {
    await this.run(() => this.push.disable());
  }

  protected async sendTest(): Promise<void> {
    await this.run(async () => {
      const count = await this.push.sendTest();
      this.toast('settings.devices.push.testSent', { count });
    }, false);
  }

  protected async remove(device: PushDevice): Promise<void> {
    await this.run(() => this.push.remove(device.id));
  }

  protected lastDelivery(device: PushDevice): string {
    return device.lastSuccessAt
      ? (this.translate.instant('settings.devices.list.lastDelivery', {
          when: this.format.relative(device.lastSuccessAt),
        }) as string)
      : (this.translate.instant('settings.devices.list.noDelivery') as string);
  }

  private async load(): Promise<void> {
    if (this.offline()) return;
    try {
      this.devices.set(await this.push.devices());
      this.failed.set(false);
    } catch {
      this.failed.set(true);
    }
  }

  private async run(action: () => Promise<unknown>, reload = true): Promise<void> {
    this.busy.set(true);
    try {
      await action();
      if (reload) await this.load();
    } catch {
      this.toast('settings.devices.failed');
    } finally {
      this.busy.set(false);
    }
  }

  private toast(key: string, params?: Record<string, unknown>): void {
    this.toasts.show(this.translate.instant(key, params) as string);
  }
}
