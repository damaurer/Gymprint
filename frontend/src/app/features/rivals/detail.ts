import { HttpErrorResponse } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { map } from 'rxjs';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { LocaleService } from '../../core/i18n/locale.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { SyncService } from '../../core/offline/sync.service';
import {
  type RivalContact,
  type RivalHistoryEntry,
  type RivalWeek,
  rivalState,
} from '../../core/rivals/rival-overview';
import { RivalOverviewService } from '../../core/rivals/rival-overview.service';
import { RivalService } from '../../core/rivals/rival.service';
import { ChartRank } from '../../shared/charts/chart-rank';
import type { RankItem } from '../../shared/charts/chart';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { Switch } from '../../shared/ui/form/switch';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { RivalAvatar } from './rival-avatar';
import { RivalEndSheet, type RivalEndSheetData } from './rival-end-sheet';
import { RivalHistory } from './rival-history';
import {
  type RivalReportChoice,
  RivalReportSheet,
  type RivalReportSheetData,
} from './rival-report-sheet';
import { RivalReactionSheet, type RivalReactionSheetData } from './reaction-sheet';

type LoadState = 'loading' | 'ready' | 'offline' | 'missing' | 'failed';

/**
 * Ein Kontrahent unter `/rivals/:id` (#120, FA-RIVAL-17, -18, -25, Artboard `KontrahentDetail`): verbunden seit,
 * letzter Start, Vergleich dieser Woche (Trainings und Bestleistungen, nur online), gemeinsamer Verlauf, Stummschalten
 * (auch offline, über die Warteschlange), Melden, Verbindung beenden und Blockieren (nur online). Offline stehen Kopf
 * und Verlauf aus dem Lese-Cache. Nicht (mehr) verbunden: Hinweis und zurück zur Übersicht.
 */
@Component({
  selector: 'gp-rival-detail',
  imports: [
    Button,
    Card,
    ChartRank,
    Icon,
    RivalAvatar,
    RivalHistory,
    RouterLink,
    Switch,
    TranslatePipe,
  ],
  template: `
    @if (contact(); as rival) {
      <header class="head">
        <gp-rival-avatar
          [name]="rival.name ?? '?'"
          [state]="state()"
          [muted]="rival.muted"
          size="large"
        />
        <h2 class="name">{{ rival.name }}</h2>
        <p class="since">
          {{ 'rivals.detail.since' | translate: { date: format.date(rival.connectedAt, 'long') } }}
        </p>
        @if (rival.paused) {
          <p class="last">{{ 'rivals.state.paused' | translate }}</p>
        } @else if (rival.lastStartedAt) {
          <p class="last" [class.accent]="state() === 'started'" data-testid="rival-detail-last">
            {{
              'rivals.detail.started' | translate: { time: format.relative(rival.lastStartedAt) }
            }}
            @if (rival.lastStartedPlan) {
              · {{ rival.lastStartedPlan }}
            }
          </p>
        }
      </header>

      @if (week(); as w) {
        <gp-card class="week" data-testid="rival-detail-week">
          <h3 class="section">{{ 'rivals.detail.week' | translate }}</h3>
          <gp-chart-rank
            [label]="'rivals.detail.weekWorkouts' | translate"
            [summary]="weekSummary(w, rival)"
            [categoryLabel]="'rivals.detail.person' | translate"
            [items]="weekItems(w, rival)"
          />
          <p class="records">
            {{
              'rivals.detail.weekRecords'
                | translate: { mine: w.mineRecords, theirs: w.theirRecords, name: first(rival) }
            }}
          </p>
        </gp-card>
      }

      <section class="history" [attr.aria-label]="'rivals.overview.historyLabel' | translate">
        <h3 class="section">{{ 'rivals.detail.history' | translate }}</h3>
        @if (cached()) {
          <p class="hint" role="status">{{ 'rivals.overview.cached' | translate }}</p>
        }
        @if (entries().length === 0) {
          <p class="hint" data-testid="rival-history-empty">
            {{ 'rivals.overview.historyEmpty' | translate }}
          </p>
        } @else {
          <gp-rival-history
            data-testid="rival-history"
            [entries]="entries()"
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

      <gp-card class="rows">
        <gp-switch
          data-testid="rival-detail-mute"
          [label]="'rivals.detail.mute' | translate"
          [hint]="'rivals.detail.muteHint' | translate: { name: first(rival) }"
          [value]="rival.muted"
          (valueChange)="mute(rival, $event)"
        />
        <button type="button" class="row" data-testid="rival-detail-report" (click)="report(rival)">
          <span>{{ 'rivals.detail.report' | translate }}</span>
          <gp-icon name="chevron-right" />
        </button>
      </gp-card>

      <gp-card class="rows danger">
        <button
          type="button"
          class="row"
          data-testid="rival-detail-end"
          [disabled]="busy()"
          (click)="end(rival, 'end')"
        >
          <span>{{ 'rivals.detail.end' | translate }}</span>
          <gp-icon name="chevron-right" />
        </button>
        <button
          type="button"
          class="row"
          data-testid="rival-detail-block"
          [disabled]="busy()"
          (click)="end(rival, 'block')"
        >
          <span class="text">
            <span>{{ 'rivals.detail.block' | translate }}</span>
            <span class="hint">{{
              'rivals.detail.blockHint' | translate: { name: first(rival) }
            }}</span>
          </span>
          <gp-icon name="chevron-right" />
        </button>
      </gp-card>
    } @else {
      @switch (loadState()) {
        @case ('loading') {
          <p class="hint" role="status">{{ 'rivals.overview.loading' | translate }}</p>
        }
        @case ('missing') {
          <p class="hint" role="alert" data-testid="rival-detail-missing">
            {{ 'rivals.detail.missing' | translate }}
          </p>
          <a gpButton="secondary" routerLink="/rivals">{{ 'rivals.detail.back' | translate }}</a>
        }
        @default {
          <p class="hint" role="alert">
            {{
              (loadState() === 'offline' ? 'rivals.overview.offline' : 'rivals.overview.failed')
                | translate
            }}
          </p>
        }
      }
    }
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-4);
      padding: var(--gp-space-4);
      max-width: 720px;
    }
    .head {
      display: grid;
      justify-items: center;
      gap: var(--gp-space-1);
      text-align: center;
    }
    .name {
      margin: var(--gp-space-2) 0 0;
      font: var(--gp-text-title-l);
      color: var(--gp-color-text-strong);
    }
    .since,
    .last,
    .hint {
      margin: 0;
      color: var(--gp-color-text-secondary);
    }
    .last.accent {
      color: var(--gp-color-action-text);
    }
    .section {
      margin: 0 0 var(--gp-space-2);
      font: var(--gp-text-label);
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--gp-color-text-secondary);
    }
    .records {
      margin: var(--gp-space-2) 0 0;
      font: var(--gp-text-body-s);
      color: var(--gp-color-text-secondary);
    }
    .history {
      display: grid;
      gap: var(--gp-space-3);
    }
    .more {
      justify-self: center;
    }
    .rows {
      display: grid;
      gap: var(--gp-space-1);
    }
    .row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: var(--gp-space-3);
      min-height: 48px;
      padding: 0;
      border: 0;
      background: none;
      color: var(--gp-color-text);
      font: inherit;
      text-align: start;
      cursor: pointer;
    }
    .row:disabled {
      opacity: 0.5;
      cursor: default;
    }
    .row .text {
      display: grid;
    }
    .row .hint {
      font: var(--gp-text-body-s);
    }
    .danger .row {
      color: var(--gp-color-error);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RivalDetail {
  private readonly route = inject(ActivatedRoute);
  /** Route-Parameter `:id` (Profil-ID des Kontrahenten). */
  protected readonly id = toSignal(
    this.route.paramMap.pipe(map((params) => params.get('id') ?? '')),
    {
      initialValue: this.route.snapshot.paramMap.get('id') ?? '',
    },
  );

  protected readonly format = inject(FormatService);
  private readonly locale = inject(LocaleService);
  private readonly connectivity = inject(ConnectivityService);
  private readonly router = inject(Router);
  private readonly sheets = inject(SheetService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);
  private readonly sync = inject(SyncService);
  private readonly overview = inject(RivalOverviewService);
  protected readonly rivals = inject(RivalService);

  protected readonly loadState = signal<LoadState>('loading');
  protected readonly week = signal<RivalWeek | null>(null);
  protected readonly entries = signal<readonly RivalHistoryEntry[]>([]);
  protected readonly next = signal<string | null>(null);
  protected readonly cached = signal(false);
  protected readonly busy = signal(false);
  private readonly fetched = signal<RivalContact | null>(null);

  /** Kopf aus der Übersicht (mit lokalem Stand der Stummschaltung), sonst aus der Antwort des Servers. */
  protected readonly contact = computed(() => {
    const listed = this.overview.contacts()?.rivals.find((rival) => rival.id === this.id());
    if (listed) return listed;
    const fetched = this.fetched();
    if (!fetched) return null;
    const muted = this.overview.mutes().get(fetched.id);
    return muted === undefined ? fetched : { ...fetched, muted };
  });
  protected readonly state = computed(() => {
    const contact = this.contact();
    return contact ? rivalState(contact, new Date()) : 'idle';
  });

  constructor() {
    effect(() => {
      const id = this.id();
      this.locale.language();
      this.connectivity.online();
      untracked(() => void this.load(id));
    });
  }

  protected first(contact: RivalContact): string {
    return contact.firstName ?? contact.name ?? '';
  }

  protected weekItems(week: RivalWeek, contact: RivalContact): RankItem[] {
    return [
      {
        key: 'mine',
        label: this.translate.instant('rivals.history.you'),
        value: week.mineWorkouts,
      },
      { key: 'theirs', label: this.first(contact), value: week.theirWorkouts },
    ];
  }

  protected weekSummary(week: RivalWeek, contact: RivalContact): string {
    return this.translate.instant('rivals.detail.weekSummary', {
      mine: week.mineWorkouts,
      theirs: week.theirWorkouts,
      name: this.first(contact),
    });
  }

  protected mute(contact: RivalContact, muted: boolean): void {
    void this.overview.mute(contact.id, muted).then(
      () =>
        this.toasts.show(
          this.translate.instant(muted ? 'rivals.detail.muted' : 'rivals.detail.unmuted', {
            name: this.first(contact),
          }),
        ),
      () => this.toasts.show(this.translate.instant('rivals.detail.failed')),
    );
  }

  protected react(eventId: string): void {
    const handle = this.sheets.open<void, RivalReactionSheetData>(RivalReactionSheet, {
      label: this.translate.instant('rivals.reaction.title'),
      data: { eventId },
    });
    void handle.result.then(async () => {
      if (!this.connectivity.online()) return;
      await this.sync.sync().catch(() => undefined);
      await this.load(this.id());
    });
  }

  protected async report(contact: RivalContact): Promise<void> {
    const choice = await this.sheets.open<RivalReportChoice, RivalReportSheetData>(
      RivalReportSheet,
      {
        label: this.translate.instant('rivals.report.title', { name: this.first(contact) }),
        data: { name: this.first(contact), connected: true },
      },
    ).result;
    if (!choice) return;
    this.busy.set(true);
    try {
      await this.overview.report(contact.id, choice.reason, choice.note, choice.end);
      this.toasts.show(this.translate.instant('rivals.report.sent'));
      if (choice.end) await this.router.navigateByUrl('/rivals');
    } catch (error) {
      this.toasts.show(this.translate.instant(errorText(error, 'rivals.report.failed')));
    } finally {
      this.busy.set(false);
    }
  }

  protected async end(contact: RivalContact, mode: 'end' | 'block'): Promise<void> {
    const confirmed = await this.sheets.open<boolean, RivalEndSheetData>(RivalEndSheet, {
      label: this.translate.instant(`rivals.end.${mode}.title`, { name: this.first(contact) }),
      data: { mode, name: this.first(contact), fullName: contact.name ?? '?' },
    }).result;
    if (!confirmed) return;
    this.busy.set(true);
    try {
      if (mode === 'end') await this.overview.end(contact.id);
      else await this.overview.block(contact.id);
      this.toasts.show(
        this.translate.instant(`rivals.end.${mode}.done`, { name: this.first(contact) }),
      );
      await this.router.navigateByUrl('/rivals');
    } catch {
      this.toasts.show(this.translate.instant('rivals.detail.failed'));
    } finally {
      this.busy.set(false);
    }
  }

  protected async loadMore(): Promise<void> {
    const before = this.next();
    if (!before) return;
    try {
      const page = await this.overview.history(this.locale.language(), this.id(), before);
      this.entries.update((entries) => [...entries, ...page.value.entries]);
      this.next.set(page.value.next);
    } catch {
      this.toasts.show(this.translate.instant('rivals.overview.failed'));
    }
  }

  private async load(id: string): Promise<void> {
    const language = this.locale.language();
    if (this.entries().length === 0) {
      const cached = await this.overview.cachedHistory(language, id);
      if (cached && this.id() === id) {
        this.entries.set(cached.entries);
        this.cached.set(true);
      }
    }
    // Kopf und Woche: online vom Server; offline reicht der Kopf aus der Übersicht
    try {
      const detail = await this.overview.detail(id);
      if (this.id() !== id) return;
      this.fetched.set(detail.rival);
      this.week.set(detail.week);
    } catch (error) {
      if (this.id() !== id) return;
      this.week.set(null);
      if (error instanceof HttpErrorResponse && error.status === 404) {
        this.fetched.set(null);
        this.loadState.set('missing');
        return;
      }
      if (!this.contact()) await this.overview.loadContacts().catch(() => undefined);
    }
    try {
      const page = await this.overview.history(language, id);
      if (this.id() !== id) return;
      this.entries.set(page.value.entries);
      this.next.set(page.value.next);
      this.cached.set(page.cached);
      this.loadState.set(this.contact() ? 'ready' : 'missing');
    } catch {
      this.loadState.set(
        this.contact() ? 'ready' : this.connectivity.online() ? 'failed' : 'offline',
      );
    }
  }
}

function errorText(error: unknown, fallback: string): string {
  if (error instanceof HttpErrorResponse && error.error?.errorKey === 'error.rival.reportLimit') {
    return 'error.rival.reportLimit';
  }
  return fallback;
}
