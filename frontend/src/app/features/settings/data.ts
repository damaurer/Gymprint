import { ChangeDetectionStrategy, Component, OnInit, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { UserDataService } from '../../core/data/user-data.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { ToastService } from '../../shared/ui/toast/toast.service';

/**
 * „Daten exportieren“ in App und Daten (#52, FA-SET-06): alle eigenen Daten als JSON-Datei. Geht auch ohne
 * Verbindung, dann aus der lokalen Kopie im selben Format; die Seite hält dafür Profil und Einwilligungen aktuell.
 */
@Component({
  selector: 'gp-data-settings',
  imports: [Button, Card, TranslatePipe],
  template: `
    <gp-card>
      <h3 class="title">{{ 'settings.data.title' | translate }}</h3>
      <p class="hint">
        {{
          (connectivity.online() ? 'settings.data.hint' : 'settings.data.hintOffline') | translate
        }}
      </p>
      <button
        gpButton="secondary"
        type="button"
        data-testid="settings-export"
        [disabled]="busy()"
        (click)="exportData()"
      >
        {{ 'settings.data.export' | translate }}
      </button>
    </gp-card>
  `,
  styles: `
    gp-card {
      display: grid;
      justify-items: start;
      gap: var(--gp-space-2);
    }

    .title {
      font: var(--gp-text-title-m);
    }

    .hint {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DataSettings implements OnInit {
  protected readonly connectivity = inject(ConnectivityService);
  private readonly userData = inject(UserDataService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);
  protected readonly busy = signal(false);

  ngOnInit(): void {
    void this.userData.refreshMirror();
  }

  protected async exportData(): Promise<void> {
    this.busy.set(true);
    try {
      const source = await this.userData.exportData();
      this.toast(
        source === 'server'
          ? 'settings.data.done'
          : source === 'device'
            ? 'settings.data.doneOffline'
            : 'settings.data.doneWithoutMirror',
      );
    } catch {
      this.toast('settings.data.failed');
    } finally {
      this.busy.set(false);
    }
  }

  private toast(key: string): void {
    this.toasts.show(this.translate.instant(key) as string);
  }
}
