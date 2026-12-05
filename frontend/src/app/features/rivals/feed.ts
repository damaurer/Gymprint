import {
  ChangeDetectionStrategy,
  Component,
  effect,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { LocaleService } from '../../core/i18n/locale.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import type { RivalFeedEntry } from '../../core/rivals/rival-events';
import { RivalService } from '../../core/rivals/rival.service';
import { Icon } from '../../shared/icon/icon';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';

type LoadState = 'loading' | 'ready' | 'offline' | 'failed';

/**
 * Einfache Liste der Mitteilungen unter `/rivals` (#118, Ziel der Pushes bis zur Übersicht in #120): Trainingsstart
 * und Bestleistungen der Kontrahenten, neueste zuerst, Texte fertig vom Server. Mitteilungen außerhalb der Ruhezeiten
 * und stummgeschaltete stehen hier genauso wie verspätete. Ein Push öffnet `/rivals?event=<id>` und hebt den Eintrag
 * hervor; ein weiterer Push bei offener Liste lädt sie neu. Nur online, weil die Liste nicht gespiegelt wird.
 */
@Component({
  selector: 'gp-rival-feed',
  imports: [EmptyState, Icon, TranslatePipe],
  template: `
    <h2 class="title">{{ 'rivals.feed.title' | translate }}</h2>
    @switch (state()) {
      @case ('loading') {
        <p class="hint" role="status">{{ 'rivals.feed.loading' | translate }}</p>
      }
      @case ('offline') {
        <gp-empty-state
          icon="cloud-off"
          [title]="'rivals.feed.offlineTitle' | translate"
          [text]="'rivals.feed.offline' | translate"
          data-testid="rival-feed-offline"
        />
      }
      @case ('failed') {
        <p class="hint" role="alert">{{ 'rivals.feed.failed' | translate }}</p>
      }
      @default {
        @if (entries().length === 0) {
          <gp-empty-state
            icon="rivals"
            [title]="'rivals.feed.emptyTitle' | translate"
            [text]="'rivals.feed.empty' | translate"
            data-testid="rival-feed-empty"
          />
        } @else {
          <ul class="entries" role="list" data-testid="rival-feed">
            @for (entry of entries(); track entry.id) {
              <li
                class="entry"
                [class.highlight]="entry.id === highlighted()"
                [attr.aria-current]="entry.id === highlighted() ? 'true' : null"
              >
                <gp-icon [name]="entry.kind === 'record' ? 'trophy' : 'play'" class="kind" />
                <div class="body">
                  <p class="text">
                    <strong>{{ entry.sender }}</strong> {{ entry.text }}
                  </p>
                  <p class="meta">
                    <time [attr.datetime]="entry.occurredAt">{{ when(entry.occurredAt) }}</time>
                    @if (entry.late) {
                      · {{ 'rivals.feed.late' | translate }}
                    }
                  </p>
                </div>
              </li>
            }
          </ul>
        }
      }
    }
  `,
  styles: `
    :host {
      display: block;
      padding: var(--gp-space-4);
    }
    .title {
      margin: 0 0 var(--gp-space-3);
      font: var(--gp-text-title-m);
    }
    .hint,
    .meta {
      color: var(--gp-color-text-secondary);
      margin: 0;
    }
    .entries {
      list-style: none;
      margin: 0;
      padding: 0;
      display: grid;
      gap: var(--gp-space-2);
    }
    .entry {
      display: flex;
      gap: var(--gp-space-3);
      align-items: flex-start;
      padding: var(--gp-space-3);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface);
      border: 1px solid var(--gp-color-outline);
    }
    .entry.highlight {
      border-color: var(--gp-color-action);
    }
    .kind {
      color: var(--gp-color-action);
      flex: none;
    }
    .text {
      margin: 0 0 var(--gp-space-1);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RivalFeed {
  private readonly rivals = inject(RivalService);
  private readonly locale = inject(LocaleService);
  private readonly format = inject(FormatService);
  private readonly connectivity = inject(ConnectivityService);
  private readonly route = inject(ActivatedRoute);

  protected readonly state = signal<LoadState>('loading');
  protected readonly entries = signal<readonly RivalFeedEntry[]>([]);
  protected readonly highlighted = signal<string | null>(null);

  constructor() {
    // Sprache gewechselt oder wieder online: neu laden
    effect(() => {
      this.locale.language();
      const online = this.connectivity.online();
      untracked(() => (online ? void this.load() : this.state.set('offline')));
    });
    // Antippen eines Pushes, während die Liste offen ist: gleiche Route, nur ein anderes `event`
    let first = true;
    this.route.queryParamMap.pipe(takeUntilDestroyed()).subscribe((params) => {
      this.highlighted.set(params.get('event'));
      if (!first && this.connectivity.online()) void this.load();
      first = false;
    });
  }

  protected when(at: string): string {
    return this.format.relative(at);
  }

  private async load(): Promise<void> {
    if (this.state() !== 'ready') this.state.set('loading');
    try {
      this.entries.set(await this.rivals.events(this.locale.language()));
      this.state.set('ready');
    } catch {
      this.state.set(this.connectivity.online() ? 'failed' : 'offline');
    }
  }
}
