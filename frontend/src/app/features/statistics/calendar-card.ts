import { BreakpointObserver } from '@angular/cdk/layout';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  input,
  linkedSignal,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { Router } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { map, startWith } from 'rxjs';

import { FormatService } from '../../core/format/format.service';
import type { StatisticsPeriod, StatisticsRange } from '../../core/statistics/statistics';
import { type CalendarResponse, StatisticsService } from '../../core/statistics/statistics.service';
import { Icon } from '../../shared/icon/icon';
import type { CalendarDay } from '../../shared/charts/chart';
import { ChartCalendar } from '../../shared/charts/chart-calendar';
import { addDays, endOfMonth, localDate } from '../../shared/charts/chart-dates';
import { Button } from '../../shared/ui/button/button';
import type { IsoWeekday } from '../../shared/ui/form/weekdays';
import { Skeleton } from '../../shared/ui/skeleton/skeleton';
import { StatCard } from './stat-card';

/** Ab Tablet ein Jahresraster (docs/04 §5.8b), darunter ein Monat. */
const YEAR_QUERY = '(min-width: 600px)';
/** Das Jahresraster zeigt höchstens die letzten 53 Wochen. */
const YEAR_DAYS = 371;

function maxDay(a: string, b: string): string {
  return a > b ? a : b;
}

function minDay(a: string, b: string): string {
  return a < b ? a : b;
}

/**
 * Kalender der Statistik (#79, FA-STAT-08): Trainingstage des Zeitraums vom Server (`/api/statistics/calendar`),
 * abgestuft nach Trainingszeit; auf dem Smartphone ein Monat mit Blättern, ab Tablet das Jahresraster. Antippen
 * öffnet das (letzte) Training des Tages in der Historie.
 */
@Component({
  selector: 'gp-statistics-calendar',
  imports: [Button, ChartCalendar, Icon, Skeleton, StatCard, TranslatePipe],
  template: `
    <gp-stat-card [heading]="'statistics.calendar.title' | translate" [statement]="statement()">
      @if (!year()) {
        <div gpCardActions class="months">
          <button
            gpButton="icon"
            type="button"
            [attr.aria-label]="'statistics.calendar.previous' | translate"
            [disabled]="!canGoBack()"
            (click)="month.set(shift(-1))"
          >
            <gp-icon name="chevron-left" />
          </button>
          <span class="month" aria-live="polite">{{ monthName() }}</span>
          <button
            gpButton="icon"
            type="button"
            [attr.aria-label]="'statistics.calendar.next' | translate"
            [disabled]="!canGoForward()"
            (click)="month.set(shift(1))"
          >
            <gp-icon name="chevron-right" />
          </button>
        </div>
      }
      @switch (state().status) {
        @case ('ready') {
          <gp-chart-calendar
            [layout]="year() ? 'year' : 'month'"
            [label]="'statistics.calendar.title' | translate"
            [summary]="summary()"
            [unit]="'statistics.unit.min' | translate"
            [format]="minutes"
            [from]="shown().from"
            [to]="shown().to"
            [weekStart]="weekStartDay()"
            [days]="days()"
            (daySelect)="open($event)"
          />
          @if (stale()) {
            <p class="muted">{{ stale() }}</p>
          }
        }
        @case ('loading') {
          <gp-skeleton class="card" />
        }
        @default {
          <p class="muted">{{ 'statistics.calendar.offline' | translate }}</p>
        }
      }
    </gp-stat-card>
  `,
  styles: `
    .months {
      display: flex;
      align-items: center;
      gap: var(--gp-space-1);
    }

    .month {
      min-width: 8rem;
      text-align: center;
      font: var(--gp-text-body-s);
      font-weight: 600;
      color: var(--gp-color-text);
    }

    .muted {
      margin: 0;
      font: var(--gp-text-body-s);
      color: var(--gp-color-text-muted);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StatisticsCalendarCard {
  readonly period = input.required<StatisticsPeriod>();
  readonly range = input.required<StatisticsRange>();
  readonly weekStart = input(1);

  private readonly statistics = inject(StatisticsService);
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);
  private readonly router = inject(Router);
  private readonly lang = toSignal(
    this.translate.onLangChange.pipe(
      map((event) => event.lang),
      startWith(this.translate.getCurrentLang()),
    ),
  );

  protected readonly year = toSignal(
    inject(BreakpointObserver)
      .observe(YEAR_QUERY)
      .pipe(map((state) => state.matches)),
    { initialValue: false },
  );

  protected readonly minutes = (value: number) => this.format.number(value);

  protected readonly weekStartDay = computed(() => this.weekStart() as IsoWeekday);

  protected readonly state = this.statistics.query<CalendarResponse>(() => ({
    key: `statistics:calendar:${this.period()}`,
    url: '/api/statistics/calendar',
    params: { period: this.period() },
  }));

  private readonly response = computed(() => {
    const state = this.state();
    return state.status === 'ready' ? state.value : null;
  });

  /** Gezeigter Monat „JJJJ-MM“ auf dem Smartphone; beginnt mit dem Monat des Zeitraumendes. */
  protected readonly month = linkedSignal(() => this.range().to.slice(0, 7));

  protected readonly shown = computed(() => {
    const range = this.range();
    if (this.year())
      return { from: maxDay(range.from, addDays(range.to, -YEAR_DAYS + 1)), to: range.to };
    const month = this.month();
    return {
      from: maxDay(`${month}-01`, range.from),
      to: minDay(endOfMonth(month), range.to),
    };
  });

  protected readonly days = computed<readonly CalendarDay[]>(() =>
    (this.response()?.days ?? []).map((day) => ({
      date: day.date,
      value: Math.round(day.durationSeconds / 60),
    })),
  );

  protected canGoBack(): boolean {
    return this.shift(-1) >= this.range().from.slice(0, 7);
  }

  protected canGoForward(): boolean {
    return this.shift(1) <= this.range().to.slice(0, 7);
  }

  protected shift(months: number): string {
    const [y, m] = this.month().split('-').map(Number);
    const date = new Date(Date.UTC(y!, m! - 1 + months, 1));
    return date.toISOString().slice(0, 7);
  }

  protected readonly monthName = computed(() => {
    this.lang();
    return this.format.date(localDate(`${this.month()}-01`), 'month');
  });

  /** Kernaussage über den ganzen Zeitraum (wie die Tabellenansicht des Rasters nur über den gezeigten Ausschnitt). */
  protected readonly statement = computed(() => {
    this.lang();
    const days = this.response()?.days;
    if (!days) return null;
    const seconds = days.reduce((sum, day) => sum + day.durationSeconds, 0);
    return this.translate.instant('statistics.calendar.statement', {
      days: days.length,
      time: this.format.duration(seconds),
    });
  });

  protected readonly summary = computed(() => {
    this.lang();
    const shown = this.shown();
    return this.translate.instant('statistics.calendar.summary', {
      from: this.format.date(localDate(shown.from), 'year'),
      to: this.format.date(localDate(shown.to), 'year'),
    });
  });

  protected readonly stale = computed(() => {
    this.lang();
    const state = this.state();
    return state.status === 'ready' && state.stale
      ? this.translate.instant('statistics.asOf', {
          date: this.format.date(state.fetchedAt, 'year'),
        })
      : '';
  });

  protected open(date: string): void {
    const day = this.response()?.days.find((item) => item.date === date);
    const id = day?.sessionIds.at(-1);
    if (id) void this.router.navigate(['/history', id]);
  }
}
