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
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { LocaleService } from '../../core/i18n/locale.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { SyncService } from '../../core/offline/sync.service';
import type { RivalFeedEntry } from '../../core/rivals/rival-events';
import { RivalService } from '../../core/rivals/rival.service';
import { RivalReactionService } from '../../core/rivals/rival-reaction.service';
import { reactionLabel } from '../../core/rivals/rival-reactions';
import { Icon } from '../../shared/icon/icon';
import type { IconName } from '../../shared/icon/icon-names';
import { Button } from '../../shared/ui/button/button';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';
import { RivalReactionSheet, type RivalReactionSheetData } from './reaction-sheet';

type LoadState = 'loading' | 'ready' | 'offline' | 'failed';

/**
 * Einfache Liste der Mitteilungen unter `/rivals` (#118, Ziel der Pushes bis zur Übersicht in #120): Trainingsstart
 * und Bestleistungen der Kontrahenten, neueste zuerst, Texte fertig vom Server. Mitteilungen außerhalb der Ruhezeiten
 * und stummgeschaltete stehen hier genauso wie verspätete. Ein Push öffnet `/rivals?event=<id>` und hebt den Eintrag
 * hervor und öffnet das Reaktionsblatt (#119, auch dort, wo die Benachrichtigung keine Schaltflächen hat); ein weiterer
 * Push bei offener Liste lädt sie neu. Eine Reaktion öffnet `/rivals?reaction=<id>`. Reaktionen der Kontrahenten auf
 * eigene Mitteilungen stehen mit im Verlauf, ohne „Reagieren“. Nur online, weil die Liste nicht gespiegelt wird; die
 * eigene Reaktion folgt dem lokalen Stand.
 */
@Component({
  selector: 'gp-rival-feed',
  imports: [Button, EmptyState, Icon, TranslatePipe],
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
                [attr.data-kind]="entry.kind"
                [attr.aria-current]="entry.id === highlighted() ? 'true' : null"
              >
                <gp-icon [name]="icon(entry.kind)" class="kind" />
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
                  @if (entry.kind !== 'reaction') {
                    @if (ownReaction(entry); as own) {
                      <p class="reaction" data-testid="rival-feed-reaction">
                        {{ 'rivals.feed.yourReaction' | translate: { text: own } }}
                      </p>
                    }
                  }
                </div>
                @if (entry.kind !== 'reaction') {
                  <button
                    gpButton="secondary"
                    type="button"
                    class="react"
                    [disabled]="!rivals.active()"
                    [attr.aria-label]="'rivals.feed.reactTo' | translate: { name: entry.sender }"
                    data-testid="rival-feed-react"
                    (click)="react(entry.id)"
                  >
                    {{ 'rivals.feed.react' | translate }}
                  </button>
                }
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
    .body {
      flex: 1;
      min-width: 0;
    }
    .reaction {
      margin: var(--gp-space-1) 0 0;
      font: var(--gp-text-body-s);
    }
    .react {
      flex: none;
      align-self: center;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RivalFeed {
  private readonly locale = inject(LocaleService);
  private readonly format = inject(FormatService);
  private readonly connectivity = inject(ConnectivityService);
  private readonly route = inject(ActivatedRoute);
  private readonly sheets = inject(SheetService);
  private readonly translate = inject(TranslateService);
  private readonly reactions = inject(RivalReactionService);
  private readonly sync = inject(SyncService);
  protected readonly rivals = inject(RivalService);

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
    // Antippen eines Pushes bzw. „Mehr …“, auch bei offener Liste (gleiche Route, nur andere Parameter): Eintrag
    // hervorheben, zu einer Mitteilung gleich das Reaktionsblatt (docs/07 11.15)
    let first = true;
    this.route.queryParamMap.pipe(takeUntilDestroyed()).subscribe((params) => {
      const event = params.get('event');
      this.highlighted.set(event ?? params.get('reaction'));
      if (!first && this.connectivity.online()) void this.load();
      first = false;
      if (event) this.react(event);
    });
  }

  protected when(at: string): string {
    return this.format.relative(at);
  }

  protected icon(kind: RivalFeedEntry['kind']): IconName {
    return kind === 'record' ? 'trophy' : kind === 'reaction' ? 'star' : 'play';
  }

  /** Eigene Reaktion: lokaler Stand vor dem Stand des Servers (offline gewählt, noch nicht neu geladen). */
  protected ownReaction(entry: RivalFeedEntry): string | null {
    const chosen = this.reactions.chosen();
    if (!chosen.has(entry.id)) return entry.reaction ? reactionLabel(entry.reaction) : null;
    const templateId = chosen.get(entry.id);
    // Hier zurückgenommen (auch offline): nicht mehr die Reaktion aus dem letzten Laden zeigen
    if (!templateId) return null;
    if (entry.reaction?.templateId === templateId) return reactionLabel(entry.reaction);
    const cached = this.reactions.cachedOption(entry.id, templateId);
    return cached ? reactionLabel(cached) : this.translate.instant('rivals.feed.reacted');
  }

  protected react(eventId: string): void {
    const handle = this.sheets.open<void, RivalReactionSheetData>(RivalReactionSheet, {
      label: this.translate.instant('rivals.reaction.title'),
      data: { eventId },
    });
    // Danach abgleichen und neu laden, damit Zurücknehmen und Ändern auch im Verlauf stehen
    void handle.result.then(async () => {
      if (!this.connectivity.online()) return;
      await this.sync.sync().catch(() => undefined);
      await this.load();
    });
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
