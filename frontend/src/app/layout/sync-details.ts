import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { FormatService } from '../core/format/format.service';
import { CONFLICT_PRESENTERS } from '../core/offline/conflict-presenter';
import { ConnectivityService } from '../core/offline/connectivity.service';
import type { ConflictEntry } from '../core/offline/local-db';
import { LocalStore } from '../core/offline/local-store.service';
import { SyncService } from '../core/offline/sync.service';
import { Button } from '../shared/ui/button/button';
import { ConflictService } from '../shared/ui/conflict/conflict';
import { List } from '../shared/ui/list/list';
import { OnlineOnly } from '../shared/ui/online-only/online-only';

/**
 * Details zur Statuszeile (#50, docs/04 §4.1): Verbindung, letzter Abgleich, ausstehende Änderungen und
 * Konflikte; „Jetzt abgleichen“ nur online.
 */
@Component({
  selector: 'gp-sync-details',
  imports: [Button, List, OnlineOnly, TranslatePipe],
  template: `
    <h2 class="title">{{ 'shell.sync.title' | translate }}</h2>
    <p class="state">
      @if (offline()) {
        {{ 'shell.sync.offline' | translate }}
      } @else if (sync.syncing()) {
        {{ 'shell.sync.running' | translate }}
      } @else if (lastSync(); as last) {
        {{ 'shell.sync.last' | translate: { when: last } }}
      } @else {
        {{ 'shell.sync.never' | translate }}
      }
    </p>
    @if (sync.failed() && !offline()) {
      <p class="notice">{{ 'shell.sync.failed' | translate }}</p>
    }
    <p>
      {{
        (pending() > 0 ? 'shell.sync.pending' : 'shell.sync.noPending')
          | translate: { count: pending() }
      }}
    </p>

    @if (sync.conflicts().length > 0) {
      <h3 class="subtitle">{{ 'shell.sync.conflicts' | translate }}</h3>
      <ul gpList>
        @for (conflict of sync.conflicts(); track conflict.id) {
          <li>
            <span class="text">{{ describe(conflict) }}</span>
            @if (conflict.kind === 'conflict') {
              <button gpButton="secondary" type="button" (click)="choose(conflict)">
                {{ 'shell.sync.choose' | translate }}
              </button>
            } @else {
              <button gpButton="secondary" type="button" (click)="dismiss(conflict)">
                {{ 'shell.sync.dismiss' | translate }}
              </button>
            }
          </li>
        }
      </ul>
    }

    <button
      gpButton="primary"
      type="button"
      gpOnlineOnly="shell.sync.offlineReason"
      [disabled]="sync.syncing()"
      (click)="sync.sync()"
    >
      {{ 'shell.sync.now' | translate }}
    </button>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .subtitle {
      font: var(--gp-text-title-m);
    }

    .state {
      color: var(--gp-color-text-secondary);
    }

    .notice {
      color: var(--gp-color-notice-text);
    }

    .text {
      flex: 1;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SyncDetails {
  protected readonly sync = inject(SyncService);
  protected readonly offline = inject(ConnectivityService).offline;
  protected readonly pending = inject(LocalStore).pendingChanges;
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);
  private readonly conflictSheet = inject(ConflictService);
  private readonly presenters = inject(CONFLICT_PRESENTERS);

  protected readonly lastSync = computed(() => {
    const last = this.sync.lastSync();
    return last ? this.format.relative(last) : null;
  });

  protected describe(conflict: ConflictEntry): string {
    switch (conflict.kind) {
      case 'conflict':
        return this.text('shell.sync.kind.conflict');
      case 'discarded':
        return this.text(
          conflict.discardedFields?.length
            ? 'shell.sync.kind.olderFields'
            : 'shell.sync.kind.deleted',
        );
      default:
        return conflict.errorKey && this.translate.instant(conflict.errorKey) !== conflict.errorKey
          ? this.text('shell.sync.kind.rejectedWith', {
              reason: this.translate.instant(conflict.errorKey) as string,
            })
          : this.text('shell.sync.kind.rejected');
    }
  }

  protected async choose(conflict: ConflictEntry): Promise<void> {
    const presenter = this.presenters.find((item) => item.entity === conflict.entity);
    const fields = Object.keys(conflict.local ?? {}).map((field) => ({
      label: presenter ? presenter.label(field) : field,
      local: (presenter?.display ?? display)(field, conflict.local?.[field]),
      server: (presenter?.display ?? display)(field, conflict.server?.[field]),
    }));
    const choice = await this.conflictSheet.choose({
      title: this.text('shell.sync.kind.conflict'),
      message: this.text('shell.sync.conflictMessage'),
      fields,
    });
    if (choice) await this.sync.resolve(conflict.id, choice);
  }

  protected dismiss(conflict: ConflictEntry): Promise<void> {
    return this.sync.resolve(conflict.id);
  }

  private text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}

function display(_field: string, value: unknown): string {
  if (value === undefined || value === null || value === '') return '–';
  return typeof value === 'string' ? value : JSON.stringify(value);
}
