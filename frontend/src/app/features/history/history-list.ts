import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  computed,
  effect,
  inject,
  signal,
  viewChild,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { NavigationEnd, Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { filter, map } from 'rxjs';

import { FormatService } from '../../core/format/format.service';
import {
  type HistoryExercise,
  SessionHistory,
  historyEntries,
  historyMonths,
} from '../../core/history/session-history';
import { ListDetail } from '../../layout/list-detail';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';
import { Skeleton } from '../../shared/ui/skeleton/skeleton';
import { SetText } from '../workout/set-text';
import { HistoryText } from './history-text';

/** So viele Einheiten zeigt die Liste auf einmal; weitere lädt sie beim Scrollen nach (docs/04 §9). */
export const HISTORY_PAGE = 30;

/**
 * Bildschirm `Historie` (#75, docs/04 §5.8, FA-HIST-01): Monatsüberschriften, darunter je Einheit Datum, Planname,
 * Dauer und Kennzahlen nach Erfassungsart (FR-25) und Satzanzahl; aufklappbar mit einer Vorschau der ersten Übungen.
 * Liest nur die lokale Kopie, funktioniert also offline. Lange Listen kommen seitenweise (30 Einträge, weitere
 * automatisch am Ende). Ab Stufe L steht das Detail rechts daneben.
 */
@Component({
  selector: 'gp-history-list',
  imports: [Button, EmptyState, Icon, ListDetail, RouterLink, Skeleton, TranslatePipe],
  template: `
    <gp-list-detail
      [listLabel]="'history.list.list' | translate"
      [detailLabel]="'history.list.detail' | translate"
    >
      @if (entries(); as entries) {
        @if (entries.length === 0) {
          <gp-empty-state
            icon="statistics"
            data-testid="history-empty"
            [title]="'history.empty.title' | translate"
            [text]="'history.empty.text' | translate"
          >
            <a gpButton gpEmptyAction routerLink="/plans">{{
              'history.empty.action' | translate
            }}</a>
          </gp-empty-state>
        } @else {
          <p class="count" data-testid="history-count">
            {{
              entries.length === 1
                ? ('history.list.countOne' | translate)
                : ('history.list.count' | translate: { count: format.number(entries.length) })
            }}
          </p>
          @for (month of months(); track month.key) {
            <section class="month" [attr.aria-labelledby]="'month-' + month.key">
              <h2 class="month-title" [id]="'month-' + month.key">
                {{ format.date(month.entries[0]!.startedAt, 'month') }}
              </h2>
              <ul class="entries" role="list">
                @for (entry of month.entries; track entry.id) {
                  <li
                    class="entry"
                    data-testid="history-entry"
                    [class.open]="expanded().has(entry.id)"
                    [class.current]="entry.id === selectedId()"
                  >
                    <div class="head">
                      <a
                        class="link"
                        [routerLink]="['/history', entry.id]"
                        [attr.aria-current]="entry.id === selectedId() ? 'page' : null"
                      >
                        <span class="date" aria-hidden="true">
                          <span class="day gp-num">{{ format.date(entry.startedAt, 'day') }}</span>
                          <span class="weekday">{{ format.date(entry.startedAt, 'weekday') }}</span>
                        </span>
                        <span class="text">
                          <span class="gp-sr-only"
                            >{{ format.date(entry.startedAt, 'long') }},
                          </span>
                          <span class="name">{{ texts.name(entry) }}</span>
                          <span class="meta gp-num">{{ texts.meta(entry.totals) }}</span>
                        </span>
                      </a>
                      @if (entry.preview.length > 0) {
                        <button
                          type="button"
                          class="toggle"
                          data-testid="history-preview-toggle"
                          [attr.aria-expanded]="expanded().has(entry.id)"
                          [attr.aria-controls]="'preview-' + entry.id"
                          [attr.aria-label]="
                            'history.list.previewLabel'
                              | translate: { date: format.date(entry.startedAt, 'long') }
                          "
                          (click)="toggle(entry.id)"
                        >
                          <gp-icon
                            [name]="expanded().has(entry.id) ? 'chevron-up' : 'chevron-down'"
                          />
                        </button>
                      }
                    </div>
                    @if (expanded().has(entry.id)) {
                      <div
                        class="preview"
                        data-testid="history-preview"
                        [id]="'preview-' + entry.id"
                      >
                        @for (exercise of entry.preview; track exercise.id) {
                          <div class="preview-exercise">
                            <span class="preview-name">{{ exercise.exerciseName }}</span>
                            <span class="preview-side gp-num">{{ side(exercise) }}</span>
                            <span class="preview-sets gp-num">{{ texts.setRow(exercise) }}</span>
                          </div>
                        }
                        <a class="open-link" [routerLink]="['/history', entry.id]">{{
                          'history.list.open' | translate
                        }}</a>
                      </div>
                    }
                  </li>
                }
              </ul>
            </section>
          }
          @if (entries.length > shown()) {
            <button
              #more
              gpButton="secondary"
              type="button"
              class="more"
              data-testid="history-more"
              (click)="showMore()"
            >
              {{ 'history.list.more' | translate: { count: entries.length - shown() } }}
            </button>
          }
        }
      } @else {
        <div class="loading" aria-busy="true">
          <gp-skeleton class="row" />
          <gp-skeleton class="row" />
          <gp-skeleton class="row" />
        </div>
      }
      <p gpDetailEmpty class="pick">{{ 'history.list.pick' | translate }}</p>
    </gp-list-detail>
  `,
  styles: `
    .count,
    .pick {
      margin: 0 0 var(--gp-space-3);
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    .month + .month {
      margin-top: var(--gp-space-6);
    }

    .month-title {
      margin: 0 0 var(--gp-space-3);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }

    .entries {
      display: grid;
      gap: var(--gp-space-3);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .entry {
      border: 1px solid transparent;
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface);
    }

    .entry.open,
    .entry.current {
      border-color: var(--gp-color-outline);
    }

    .entry.current {
      border-color: var(--gp-color-action);
    }

    .head {
      display: flex;
      align-items: center;
    }

    .link {
      display: flex;
      flex: 1;
      align-items: center;
      gap: var(--gp-space-4);
      min-width: 0;
      min-height: var(--gp-touch-min);
      padding: var(--gp-space-3) var(--gp-space-4);
      color: var(--gp-color-text);
      text-decoration: none;
    }

    .date {
      display: grid;
      justify-items: center;
      min-width: 2.5rem;
    }

    .day {
      font: var(--gp-text-metric-m);
      color: var(--gp-color-text-strong);
    }

    .weekday,
    .meta {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    .text {
      display: grid;
      min-width: 0;
    }

    .name {
      overflow: hidden;
      font-weight: 600;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    .toggle {
      display: grid;
      place-items: center;
      width: var(--gp-touch-min);
      height: var(--gp-touch-min);
      margin-right: var(--gp-space-2);
      border: 0;
      border-radius: var(--gp-radius-m);
      background: none;
      color: var(--gp-color-text-muted);
      cursor: pointer;
    }

    .preview {
      display: grid;
      gap: var(--gp-space-3);
      margin: 0 var(--gp-space-4);
      padding: var(--gp-space-3) 0 var(--gp-space-4);
      border-top: 1px solid var(--gp-color-outline);
    }

    .preview-exercise {
      display: grid;
      grid-template-columns: 1fr auto;
      gap: var(--gp-space-1) var(--gp-space-3);
    }

    .preview-name {
      font-weight: 600;
    }

    .preview-side {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    .preview-sets {
      grid-column: 1 / -1;
    }

    .open-link {
      color: var(--gp-color-action);
      font-weight: 600;
    }

    .more {
      width: 100%;
      margin-top: var(--gp-space-4);
    }

    .loading {
      display: grid;
      gap: var(--gp-space-3);
    }

    .loading .row {
      height: 72px;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class HistoryList {
  private readonly router = inject(Router);
  private readonly translate = inject(TranslateService);
  private readonly sets = inject(SetText);
  protected readonly format = inject(FormatService);
  protected readonly texts = inject(HistoryText);

  private readonly records = inject(SessionHistory).records();
  protected readonly entries = computed(() => {
    const records = this.records();
    return records === undefined ? undefined : historyEntries(records);
  });
  protected readonly shown = signal(HISTORY_PAGE);
  protected readonly months = computed(() =>
    historyMonths((this.entries() ?? []).slice(0, this.shown())),
  );
  protected readonly expanded = signal<ReadonlySet<string>>(new Set());
  protected readonly selectedId = toSignal(
    this.router.events.pipe(
      filter((event) => event instanceof NavigationEnd),
      map(() => this.idFromUrl()),
    ),
    { initialValue: this.idFromUrl() },
  );

  private readonly more = viewChild('more', { read: ElementRef<HTMLElement> });

  constructor() {
    // Am Ende der Liste die nächsten Einträge laden, sobald die Schaltfläche in Sicht kommt
    const observer =
      typeof IntersectionObserver === 'undefined'
        ? null
        : new IntersectionObserver((items) => {
            if (items.some((item) => item.isIntersecting)) this.showMore();
          });
    effect(() => {
      const button = this.more()?.nativeElement;
      observer?.disconnect();
      if (button) observer?.observe(button);
    });
    inject(DestroyRef).onDestroy(() => observer?.disconnect());
  }

  protected showMore(): void {
    this.shown.update((count) => count + HISTORY_PAGE);
  }

  protected toggle(id: string): void {
    this.expanded.update((open) => {
      const next = new Set(open);
      if (!next.delete(id)) next.add(id);
      return next;
    });
  }

  /** Rechts oben in der Vorschau: bestes Set, sonst Volumen (Artboard `Historie`). */
  protected side(exercise: HistoryExercise): string {
    if (exercise.bestSet)
      return this.translate.instant('history.list.best', {
        values: this.sets.describe(exercise.bestSet, exercise.trackingType),
      }) as string;
    const volume = exercise.summary.volumeKg;
    return volume
      ? (this.translate.instant('history.list.volume', {
          value: this.format.weight(volume),
        }) as string)
      : '';
  }

  private idFromUrl(): string | null {
    return /^\/history\/([^/?#]+)/.exec(this.router.url)?.[1] ?? null;
  }
}
