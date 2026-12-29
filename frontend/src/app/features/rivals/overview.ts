import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { LocaleService } from '../../core/i18n/locale.service';
import { BackStackService } from '../../core/navigation/back-stack.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { SyncService } from '../../core/offline/sync.service';
import {
  ALL_RIVALS_FROM,
  type RivalContact,
  type RivalHistoryEntry,
  rivalState,
} from '../../core/rivals/rival-overview';
import { RivalOverviewService } from '../../core/rivals/rival-overview.service';
import { RivalService } from '../../core/rivals/rival.service';
import { HeaderAction } from '../../layout/header-action';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { RivalAvatar } from './rival-avatar';
import { RivalHistory } from './rival-history';
import { RivalReactionSheet, type RivalReactionSheetData } from './reaction-sheet';

type LoadState = 'loading' | 'ready' | 'offline' | 'failed';

/**
 * Übersicht „Kontrahenten“ unter `/rivals` (#120, docs/04 §5.21, Artboards `Kontrahenten`, `KontrahentenPausiert`,
 * `KontrahentenLeer`): Reihe der Kontrahenten nach letzter Aktivität mit Zustand als Form und Text, darunter der Verlauf
 * der letzten 90 Tage, auch offline aus dem Lese-Cache. Antippen eines Kontrahenten filtert den Verlauf, „Details“ führt
 * zu `/rivals/:id`. Ziel der Pushes: `?event=<id>` hebt die Mitteilung hervor und öffnet das Reaktionsblatt,
 * `?reaction=<id>` hebt die eigene Mitteilung mit dieser Reaktion hervor. Öffnen setzt den Lesestand.
 * Ab Stufe L stehen Kontrahenten links und der Verlauf rechts.
 */
@Component({
  selector: 'gp-rival-overview',
  imports: [Button, HeaderAction, Icon, RivalAvatar, RivalHistory, RouterLink, TranslatePipe],
  template: `
    <a
      *gpHeaderAction
      gpButton="icon"
      [routerLink]="rivals.active() ? '/rivals/connect' : null"
      [attr.aria-disabled]="rivals.active() ? null : 'true'"
      [class.disabled]="!rivals.active()"
      [attr.aria-label]="'rivals.overview.connect' | translate"
      data-testid="rival-overview-connect"
    >
      <gp-icon name="qr-code" />
    </a>
    <h2 class="gp-sr-only">{{ 'rivals.overview.title' | translate }}</h2>

    @if (rivals.status() === 'paused') {
      <p class="band" role="status" data-testid="rival-overview-paused">
        <span
          ><strong>{{ 'rivals.overview.pausedTitle' | translate }}</strong>
          {{ 'rivals.overview.paused' | translate }}</span
        >
        <button gpButton="text" type="button" (click)="resume()">
          {{ 'rivals.overview.resume' | translate }}
        </button>
      </p>
    }

    @if (state() === 'loading' && !contacts()) {
      <p class="hint" role="status">{{ 'rivals.overview.loading' | translate }}</p>
    } @else if (!contacts()) {
      <p class="hint" role="alert" data-testid="rival-overview-unavailable">
        {{
          (state() === 'offline' ? 'rivals.overview.offline' : 'rivals.overview.failed') | translate
        }}
      </p>
    } @else if (contacts()!.rivals.length === 0) {
      <section class="empty" data-testid="rival-overview-empty">
        <div class="empty-art" aria-hidden="true">
          <span class="bubble">{{ selfInitial() }}</span><span class="bubble plus">+</span>
        </div>
        <h3 class="empty-title">{{ 'rivals.overview.emptyTitle' | translate }}</h3>
        <p class="empty-text">{{ 'rivals.overview.empty' | translate }}</p>
        <p class="empty-hint">{{ 'rivals.overview.emptyHint' | translate }}</p>
        <a
          gpButton="primary"
          class="empty-action"
          [routerLink]="rivals.active() ? '/rivals/connect' : '/settings/rivals'"
          data-testid="rival-overview-empty-connect"
        >
          <gp-icon name="qr-code" />{{ 'rivals.overview.connect' | translate }}
        </a>
      </section>
    } @else {
      <div class="layout">
        <section class="people" [attr.aria-label]="'rivals.overview.peopleLabel' | translate">
          <p class="people-title">
            {{
              'rivals.overview.count'
                | translate: { count: contacts()!.rivals.length, max: contacts()!.max }
            }}
          </p>
          <ul class="row" role="list">
            @for (contact of shown(); track contact.id) {
              <li>
                <button
                  type="button"
                  class="person"
                  [class.selected]="filter() === contact.id"
                  [attr.aria-pressed]="filter() === contact.id"
                  data-testid="rival-person"
                  (click)="toggleFilter(contact.id)"
                >
                  <gp-rival-avatar
                    [name]="contact.name ?? '?'"
                    [state]="stateOf(contact)"
                    [muted]="contact.muted"
                  />
                  <span class="first">{{ contact.firstName ?? contact.name }}</span>{{ ' ' }}
                  <span class="state" [class.accent]="stateOf(contact) === 'started'">{{
                    stateText(contact)
                  }}</span>
                </button>
              </li>
            }
            @if (contacts()!.rivals.length >= allFrom) {
              <li>
                <a class="person all" routerLink="/rivals/all" data-testid="rival-overview-all">
                  <span class="all-circle" aria-hidden="true">+{{ hiddenCount() }}</span>
                  <span class="first">{{ 'rivals.overview.all' | translate }}</span>
                </a>
              </li>
            }
          </ul>
        </section>

        <section class="history" [attr.aria-label]="'rivals.overview.historyLabel' | translate">
          @if (filtered(); as person) {
            <p class="filter">
              <span>{{ 'rivals.overview.filtered' | translate: { name: person.firstName } }}</span>
              <a [routerLink]="['/rivals', person.id]" data-testid="rival-overview-details">{{
                'rivals.overview.details' | translate
              }}</a>
              <button gpButton="text" type="button" (click)="filter.set(null)">
                {{ 'rivals.overview.showAll' | translate }}
              </button>
            </p>
          }
          @if (cached()) {
            <p class="hint" role="status" data-testid="rival-overview-cached">
              {{ 'rivals.overview.cached' | translate }}
            </p>
          }
          @if (entries().length === 0) {
            <p class="hint" data-testid="rival-history-empty">
              {{ 'rivals.overview.historyEmpty' | translate }}
            </p>
          } @else {
            <gp-rival-history
              data-testid="rival-history"
              [entries]="entries()"
              [highlighted]="highlighted()"
              [canReact]="rivals.active()"
              (react)="react($event)"
            />
          }
          @if (next() && !cached()) {
            <button gpButton="secondary" type="button" class="more" (click)="loadMore()">
              {{ 'rivals.overview.more' | translate }}
            </button>
          }
        </section>
      </div>
    }
  `,
  styles: `
    @use 'breakpoints' as bp;

    :host {
      display: grid;
      gap: var(--gp-space-4);
      padding: var(--gp-space-4);
    }
    a.disabled {
      pointer-events: none;
      opacity: 0.5;
    }
    .hint {
      margin: 0;
      color: var(--gp-color-text-secondary);
    }
    .band {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: var(--gp-space-3);
      margin: 0;
      padding: var(--gp-space-3) var(--gp-space-4);
      border-radius: var(--gp-radius-l);
      border: 1px solid var(--gp-color-notice);
      background: color-mix(in srgb, var(--gp-color-notice) 14%, var(--gp-color-surface));
    }
    .band strong {
      color: var(--gp-color-notice-text);
    }
    .layout {
      display: grid;
      gap: var(--gp-space-4);
    }
    .people-title {
      display: none;
      margin: 0 0 var(--gp-space-3);
      font: var(--gp-text-label);
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--gp-color-text-secondary);
    }
    .row {
      list-style: none;
      margin: 0;
      padding: var(--gp-space-1) var(--gp-space-1) var(--gp-space-2);
      display: flex;
      gap: var(--gp-space-3);
      overflow-x: auto;
      scroll-snap-type: x proximity;
    }
    .person {
      display: grid;
      justify-items: center;
      gap: var(--gp-space-1);
      min-width: 64px;
      padding: var(--gp-space-1);
      border: 0;
      border-radius: var(--gp-radius-l);
      background: none;
      color: var(--gp-color-text);
      font: var(--gp-text-body-s);
      text-decoration: none;
      cursor: pointer;
      scroll-snap-align: start;
    }
    .person.selected {
      background: color-mix(in srgb, var(--gp-color-action) 14%, transparent);
    }
    .state {
      min-height: 1.2em;
      font: var(--gp-text-label);
      color: var(--gp-color-text-secondary);
    }
    .state.accent {
      color: var(--gp-color-action-text);
    }
    .all-circle {
      display: grid;
      place-items: center;
      width: 52px;
      height: 52px;
      border-radius: var(--gp-radius-full);
      border: 1px dashed var(--gp-color-outline);
      color: var(--gp-color-text-secondary);
    }
    .filter {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--gp-space-3);
      margin: 0 0 var(--gp-space-3);
    }
    .history {
      display: grid;
      gap: var(--gp-space-3);
      align-content: start;
    }
    .more {
      justify-self: center;
    }
    .empty {
      display: grid;
      justify-items: center;
      gap: var(--gp-space-3);
      padding: var(--gp-space-6) var(--gp-space-2);
      text-align: center;
    }
    .empty-art {
      display: flex;
      align-items: center;
      justify-content: center;
      width: 132px;
      height: 132px;
      border-radius: var(--gp-radius-full);
      border: 1px solid var(--gp-color-action);
    }
    .bubble {
      display: grid;
      place-items: center;
      width: 52px;
      height: 52px;
      margin-inline: -6px;
      border-radius: var(--gp-radius-full);
      background: color-mix(in srgb, var(--gp-color-action) 24%, var(--gp-color-surface));
      color: var(--gp-color-action-text);
      font-weight: 700;
    }
    .bubble.plus {
      background: var(--gp-color-surface);
      color: var(--gp-color-text);
    }
    .empty-title {
      margin: 0;
      font: var(--gp-text-title-l);
    }
    .empty-text {
      margin: 0;
      max-width: 36ch;
    }
    .empty-hint {
      margin: 0;
      max-width: 36ch;
      font: var(--gp-text-body-s);
      color: var(--gp-color-text-secondary);
    }
    .empty-action {
      width: 100%;
      max-width: 360px;
    }

    @include bp.from(bp.$large) {
      .layout {
        grid-template-columns: minmax(0, 1fr) minmax(0, 2fr);
        align-items: start;
      }
      .people {
        padding: var(--gp-space-4);
        border-radius: var(--gp-radius-l);
        background: var(--gp-color-surface);
        border: 1px solid var(--gp-color-outline);
      }
      .people-title {
        display: block;
      }
      .row {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(80px, 1fr));
        overflow: visible;
      }
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RivalOverview {
  private readonly locale = inject(LocaleService);
  private readonly connectivity = inject(ConnectivityService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly sheets = inject(SheetService);
  private readonly backStack = inject(BackStackService);
  private readonly translate = inject(TranslateService);
  private readonly sync = inject(SyncService);
  private readonly overview = inject(RivalOverviewService);
  protected readonly rivals = inject(RivalService);

  protected readonly allFrom = ALL_RIVALS_FROM;
  protected readonly state = signal<LoadState>('loading');
  protected readonly contacts = this.overview.contacts;
  protected readonly entries = signal<readonly RivalHistoryEntry[]>([]);
  protected readonly next = signal<string | null>(null);
  protected readonly cached = signal(false);
  protected readonly highlighted = signal<string | null>(null);
  protected readonly filter = signal<string | null>(null);
  private readonly now = signal(new Date());

  /** In der Reihe: bis „Alle“ höchstens so viele wie bis zur Schwelle, danach führt „Alle“ weiter. */
  protected readonly shown = computed(() => {
    const rivals = this.contacts()?.rivals ?? [];
    return rivals.length >= ALL_RIVALS_FROM ? rivals.slice(0, ALL_RIVALS_FROM - 1) : rivals;
  });
  protected readonly hiddenCount = computed(
    () => (this.contacts()?.rivals.length ?? 0) - this.shown().length,
  );
  protected readonly filtered = computed(
    () => this.contacts()?.rivals.find((contact) => contact.id === this.filter()) ?? null,
  );
  protected readonly selfInitial = computed(() =>
    (this.translate.instant('rivals.history.you') as string).slice(0, 1),
  );

  constructor() {
    // Sprache, Verbindung oder Filter geändert: neu laden
    effect(() => {
      this.locale.language();
      this.connectivity.online();
      const filter = this.filter();
      untracked(() => void this.load(filter));
    });
    // Antippen eines Pushes bzw. „Mehr …“, auch bei offener Übersicht (gleiche Route, nur andere Parameter)
    let first = true;
    this.route.queryParamMap.pipe(takeUntilDestroyed()).subscribe((params) => {
      const event = params.get('event');
      this.highlighted.set(event ?? params.get('reaction'));
      if (!first) void this.load(this.filter());
      first = false;
      if (event) this.react(event);
    });
  }

  protected stateOf(contact: RivalContact) {
    return rivalState(contact, this.now());
  }

  /** Zustand als Text unter dem Vornamen (nicht nur über Form und Farbe). */
  protected stateText(contact: RivalContact): string {
    const parts: string[] = [];
    const state = this.stateOf(contact);
    if (state !== 'idle') parts.push(this.translate.instant(`rivals.state.${state}`));
    if (contact.muted) parts.push(this.translate.instant('rivals.state.muted'));
    return parts.join(' · ');
  }

  protected toggleFilter(id: string): void {
    this.filter.update((current) => (current === id ? null : id));
  }

  protected resume(): void {
    void this.rivals.update({ active: true });
  }

  protected react(eventId: string): void {
    const handle = this.sheets.open<void, RivalReactionSheetData>(RivalReactionSheet, {
      label: this.translate.instant('rivals.reaction.title'),
      data: { eventId },
    });
    // Danach abgleichen und neu laden, damit Zurücknehmen und Ändern auch im Verlauf stehen
    void handle.result.then(async () => {
      // Erst das history.back() des Blatts abwarten: Sonst holt es die Adresse mit `event` zurück und das Blatt geht
      // sofort wieder auf
      await this.backStack.beforeNavigation();
      if (this.route.snapshot.queryParamMap.get('event') === eventId) {
        await this.router.navigate([], { queryParams: {}, replaceUrl: true });
      }
      if (!this.connectivity.online()) return;
      await this.sync.sync().catch(() => undefined);
      await this.load(this.filter());
    });
  }

  protected async loadMore(): Promise<void> {
    const before = this.next();
    if (!before) return;
    try {
      const page = await this.overview.history(this.locale.language(), this.filter(), before);
      this.entries.update((entries) => [...entries, ...page.value.entries]);
      this.next.set(page.value.next);
    } catch {
      this.state.set(this.connectivity.online() ? 'failed' : 'offline');
    }
  }

  private async load(filter: string | null): Promise<void> {
    this.now.set(new Date());
    const language = this.locale.language();
    if (this.entries().length === 0) {
      const cached = await this.overview.cachedHistory(language, filter);
      if (cached && this.filter() === filter) {
        this.entries.set(cached.entries);
        this.cached.set(true);
      }
    }
    try {
      const [contacts, page] = await Promise.all([
        this.overview.loadContacts(),
        this.overview.history(language, filter),
      ]);
      if (this.filter() !== filter) return;
      this.entries.set(page.value.entries);
      this.next.set(page.value.next);
      this.cached.set(page.cached || contacts.cached);
      this.state.set('ready');
      // Gesehen: Punkt am Home-Symbol und Zähler verschwinden (auf allen Geräten über den Abgleich)
      if (!page.cached) await this.overview.markRead().catch(() => undefined);
    } catch {
      this.state.set(this.connectivity.online() ? 'failed' : 'offline');
    }
  }
}
