import { ChangeDetectionStrategy, Component, OnInit, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { LocalStore, type StorageEstimate } from '../../core/offline/local-store.service';
import { PAGE_RELOAD } from '../../core/pwa/pwa-update.service';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';

const MEGABYTE = 1_000_000;

/**
 * Offline-Daten dieses Geräts (#49, unter Einstellungen → Geräte seit #91, FA-SET-09): belegter Platz, dauerhafter
 * Speicher (auf Wunsch anfordern), nicht übertragene Änderungen und „Offline-Daten löschen“. Das Löschen warnt vor
 * Änderungen in der Warteschlange; danach lädt die App die Daten neu vom Server. Deshalb nur online: Ohne Verbindung
 * startet die App ohne lokale Kopie nicht mehr.
 */
@Component({
  selector: 'gp-storage-settings',
  imports: [Button, Card, OnlineOnly, TranslatePipe],
  template: `
    <gp-card>
      <h3 class="title">{{ 'settings.storage.title' | translate }}</h3>
      @if (estimate(); as current) {
        @if (current.usage !== null && current.quota !== null) {
          <p>
            {{
              'settings.storage.usage'
                | translate: { used: megabytes(current.usage), quota: megabytes(current.quota) }
            }}
          </p>
        }
        <p class="hint">
          {{
            (current.persisted || store.persisted()
              ? 'settings.storage.persisted'
              : 'settings.storage.notPersisted'
            ) | translate
          }}
        </p>
        @if (!current.persisted && !store.persisted()) {
          <button
            gpButton="secondary"
            type="button"
            data-testid="settings-storage-persist"
            (click)="persist()"
          >
            {{ 'settings.storage.persist' | translate }}
          </button>
        }
      } @else {
        <p class="hint">{{ 'settings.storage.unknown' | translate }}</p>
      }
      <p class="hint">
        {{
          (store.pendingChanges() > 0 ? 'settings.storage.pending' : 'settings.storage.noPending')
            | translate: { count: store.pendingChanges() }
        }}
      </p>
      <button
        gpButton="danger"
        type="button"
        data-testid="settings-storage-delete"
        gpOnlineOnly="settings.storage.deleteOffline"
        [disabled]="busy()"
        (click)="deleteLocal()"
      >
        {{ 'settings.storage.delete' | translate }}
      </button>
    </gp-card>
  `,
  styles: `
    gp-card {
      display: grid;
      gap: var(--gp-space-2);
      justify-items: start;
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
export class StorageSettings implements OnInit {
  protected readonly store = inject(LocalStore);
  private readonly format = inject(FormatService);
  private readonly confirmService = inject(ConfirmService);
  private readonly translate = inject(TranslateService);
  private readonly reload = inject(PAGE_RELOAD);
  protected readonly estimate = signal<StorageEstimate | null>(null);
  protected readonly busy = signal(false);

  ngOnInit(): void {
    this.store.estimate().then(
      (estimate) => this.estimate.set(estimate),
      () => this.estimate.set(null),
    );
  }

  protected megabytes(bytes: number): string {
    return this.format.number(bytes / MEGABYTE, bytes < 10 * MEGABYTE ? 1 : 0);
  }

  protected async persist(): Promise<void> {
    await this.store.requestPersistent();
  }

  /** Mit Änderungen in der Warteschlange nur nach ausdrücklicher Warnung; die Änderungen gehen dann verloren. */
  protected async deleteLocal(): Promise<void> {
    this.busy.set(true);
    try {
      await this.store.settled();
      const count = await this.store.pendingCount();
      const confirmed = await this.confirmService.confirm({
        title: this.text('settings.storage.deleteTitle'),
        message: this.text(
          count > 0 ? 'settings.storage.deletePendingMessage' : 'settings.storage.deleteMessage',
          { count },
        ),
        confirmLabel: this.text(
          count > 0 ? 'settings.storage.deletePendingConfirm' : 'settings.storage.deleteConfirm',
        ),
        danger: true,
      });
      if (!confirmed) return;
      if (count > 0) await this.store.discardLocalData();
      else if (!(await this.store.deleteLocalData())) return this.deleteLocal();
      // Neu starten: Die App lädt die Daten der Person wieder vom Server
      this.reload();
    } finally {
      this.busy.set(false);
    }
  }

  private text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
