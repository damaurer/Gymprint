import { ChangeDetectionStrategy, Component, OnInit, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { LocalStore, type StorageEstimate } from '../../core/offline/local-store.service';
import { Card } from '../../shared/ui/card/card';

const MEGABYTE = 1_000_000;

/** Speicher auf diesem Gerät (#49): belegter Platz, dauerhafter Speicher und nicht übertragene Änderungen. */
@Component({
  selector: 'gp-storage-settings',
  imports: [Card, TranslatePipe],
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
            (current.persisted ? 'settings.storage.persisted' : 'settings.storage.notPersisted')
              | translate
          }}
        </p>
      } @else {
        <p class="hint">{{ 'settings.storage.unknown' | translate }}</p>
      }
      <p class="hint">
        {{
          (store.pendingChanges() > 0 ? 'settings.storage.pending' : 'settings.storage.noPending')
            | translate: { count: store.pendingChanges() }
        }}
      </p>
    </gp-card>
  `,
  styles: `
    gp-card {
      display: grid;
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
export class StorageSettings implements OnInit {
  protected readonly store = inject(LocalStore);
  private readonly format = inject(FormatService);
  protected readonly estimate = signal<StorageEstimate | null>(null);

  ngOnInit(): void {
    this.store.estimate().then(
      (estimate) => this.estimate.set(estimate),
      () => this.estimate.set(null),
    );
  }

  protected megabytes(bytes: number): string {
    return this.format.number(bytes / MEGABYTE, bytes < 10 * MEGABYTE ? 1 : 0);
  }
}
