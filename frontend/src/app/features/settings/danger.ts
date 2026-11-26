import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { UserDataService } from '../../core/data/user-data.service';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';
import { ToastService } from '../../shared/ui/toast/toast.service';

/**
 * Gefahrenbereich am Ende der Einstellungen (#52, FA-AUTH-08, docs/04 §5.12): Konto löschen, nur online, mit
 * doppelter Bestätigung über `UserDataService.deleteAccount`.
 */
@Component({
  selector: 'gp-danger-settings',
  imports: [Button, Card, OnlineOnly, TranslatePipe],
  template: `
    <gp-card class="danger">
      <h3 class="title">{{ 'settings.danger.title' | translate }}</h3>
      <p class="hint">{{ 'settings.danger.hint' | translate }}</p>
      <button
        gpButton="danger"
        type="button"
        data-testid="settings-delete-account"
        gpOnlineOnly="settings.danger.offline"
        [disabled]="busy()"
        (click)="deleteAccount()"
      >
        {{ 'settings.danger.action' | translate }}
      </button>
    </gp-card>
  `,
  styles: `
    .danger {
      display: grid;
      justify-items: start;
      gap: var(--gp-space-2);
      border: 1px solid var(--gp-color-error);
    }

    .title {
      font: var(--gp-text-title-m);
      color: var(--gp-color-error-text);
    }

    .hint {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DangerSettings {
  private readonly userData = inject(UserDataService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);
  protected readonly busy = signal(false);

  protected async deleteAccount(): Promise<void> {
    this.busy.set(true);
    try {
      await this.userData.deleteAccount();
    } catch {
      this.toasts.show(this.translate.instant('settings.danger.failed') as string);
    } finally {
      this.busy.set(false);
    }
  }
}
