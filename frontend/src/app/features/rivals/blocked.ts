import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import type { RivalBlocked } from '../../core/rivals/rival-overview';
import { RivalOverviewService } from '../../core/rivals/rival-overview.service';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { Button } from '../../shared/ui/button/button';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';
import { ToastService } from '../../shared/ui/toast/toast.service';

type LoadState = 'loading' | 'ready' | 'offline' | 'failed';

/**
 * Blockierte Personen unter `/rivals/blocked` (#120, FA-RIVAL-18, Einstellungen → Kontrahenten): Name und seit wann;
 * „Freigeben“ hebt die Sperre auf, verbunden wird danach nur wieder persönlich per Code. Nur online.
 */
@Component({
  selector: 'gp-rival-blocked',
  imports: [Button, OnlineOnly, TranslatePipe],
  template: `
    <h2 class="title">{{ 'rivals.blocked.title' | translate }}</h2>
    <p class="hint">{{ 'rivals.blocked.intro' | translate }}</p>
    @switch (state()) {
      @case ('loading') {
        <p class="hint" role="status">{{ 'rivals.overview.loading' | translate }}</p>
      }
      @case ('offline') {
        <p class="hint" role="alert">{{ 'rivals.blocked.offline' | translate }}</p>
      }
      @case ('failed') {
        <p class="hint" role="alert">{{ 'rivals.overview.failed' | translate }}</p>
      }
      @default {
        @if (people().length === 0) {
          <p class="hint" data-testid="rival-blocked-empty">
            {{ 'rivals.blocked.empty' | translate }}
          </p>
        } @else {
          <ul class="list" role="list">
            @for (person of people(); track person.id) {
              <li class="row" data-testid="rival-blocked-row">
                <span class="text">
                  <span class="name">{{ person.name }}</span>
                  <span class="since">{{
                    'rivals.blocked.since'
                      | translate: { date: format.date(person.blockedAt, 'long') }
                  }}</span>
                </span>
                <button
                  gpButton="secondary"
                  gpOnlineOnly
                  type="button"
                  [attr.aria-label]="
                    'rivals.blocked.unblockName' | translate: { name: person.name }
                  "
                  data-testid="rival-blocked-unblock"
                  (click)="unblock(person)"
                >
                  {{ 'rivals.blocked.unblock' | translate }}
                </button>
              </li>
            }
          </ul>
        }
      }
    }
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
      padding: var(--gp-space-4);
      max-width: 720px;
    }
    .title {
      margin: 0;
      font: var(--gp-text-title-l);
      color: var(--gp-color-text-strong);
    }
    .hint {
      margin: 0;
      color: var(--gp-color-text-secondary);
    }
    .list {
      list-style: none;
      margin: 0;
      padding: 0;
      display: grid;
    }
    .row {
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
      min-height: 64px;
      border-bottom: 1px solid var(--gp-color-outline);
    }
    .text {
      display: grid;
      flex: 1;
      min-width: 0;
    }
    .name {
      font-weight: 600;
    }
    .since {
      font: var(--gp-text-body-s);
      color: var(--gp-color-text-secondary);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RivalBlockedList {
  protected readonly format = inject(FormatService);
  private readonly overview = inject(RivalOverviewService);
  private readonly connectivity = inject(ConnectivityService);
  private readonly confirm = inject(ConfirmService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);

  protected readonly state = signal<LoadState>('loading');
  protected readonly people = signal<readonly RivalBlocked[]>([]);

  constructor() {
    void this.load();
  }

  protected async unblock(person: RivalBlocked): Promise<void> {
    const ok = await this.confirm.confirm({
      title: this.translate.instant('rivals.blocked.confirmTitle', { name: person.name }),
      message: this.translate.instant('rivals.blocked.confirmMessage', { name: person.name }),
      confirmLabel: this.translate.instant('rivals.blocked.unblock'),
    });
    if (!ok) return;
    try {
      await this.overview.unblock(person.id);
      this.people.update((people) => people.filter((candidate) => candidate.id !== person.id));
      this.toasts.show(this.translate.instant('rivals.blocked.done', { name: person.name }));
    } catch {
      this.toasts.show(this.translate.instant('rivals.detail.failed'));
    }
  }

  private async load(): Promise<void> {
    try {
      this.people.set(await this.overview.blocked());
      this.state.set('ready');
    } catch {
      this.state.set(this.connectivity.online() ? 'failed' : 'offline');
    }
  }
}
