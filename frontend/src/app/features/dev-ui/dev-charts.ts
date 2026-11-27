import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { map, startWith } from 'rxjs';

import { FormatService } from '../../core/format/format.service';
import { CalendarDay, ChartEvent, ChartSeries, RankItem } from '../../shared/charts/chart';
import { ChartBars } from '../../shared/charts/chart-bars';
import { ChartCalendar } from '../../shared/charts/chart-calendar';
import {
  addDays,
  endOfMonth,
  formatDay,
  localDate,
  monthTicks,
  startOfWeek,
  weekTicks,
} from '../../shared/charts/chart-dates';
import { ChartLine } from '../../shared/charts/chart-line';
import { ChartRank } from '../../shared/charts/chart-rank';
import { Card } from '../../shared/ui/card/card';

const WEEKS = 12;
/** Feste Beispielwerte, damit die Musterseite bei jedem Aufruf gleich aussieht. */
const COUNTS = [3, 2, 3, 4, 3, 2, 3, 4, 3, 3, 4, 3];
const STRENGTH = [140, 95, 150, 190, 145, 90, 150, 200, 140, 150, 195, 120];
const INTERVAL = [20, 0, 25, 30, 20, 20, 0, 30, 25, 20, 30, 20];
const CARDIO = [30, 45, 0, 40, 30, 0, 45, 40, 30, 35, 40, 0];
const BEST = [55, 55, 57.5, 57.5, 60, null, 60, 60, 62.5];

/** Alle vier Diagrammformen auf der Musterseite (#78), mit Beispieldaten im Stil des Artboards „Statistik“. */
@Component({
  selector: 'gp-dev-charts',
  imports: [Card, ChartBars, ChartCalendar, ChartLine, ChartRank, TranslatePipe],
  template: `
    <gp-card>
      <strong>{{ 'devUi.chart.frequency' | translate }}</strong>
      <span class="statement">{{ 'devUi.chart.frequencyStatement' | translate }}</span>
      <gp-chart-bars
        [label]="'devUi.chart.frequency' | translate"
        [summary]="'devUi.chart.frequencySummary' | translate"
        [categoryLabel]="'devUi.chart.week' | translate"
        [labels]="weekLabels()"
        [series]="frequency()"
        [target]="3"
        [current]="11"
        muteBelowTarget
      />
    </gp-card>
    <gp-card>
      <strong>{{ 'devUi.chart.time' | translate }}</strong>
      <gp-chart-bars
        [label]="'devUi.chart.time' | translate"
        [summary]="'devUi.chart.timeSummary' | translate"
        [categoryLabel]="'devUi.chart.week' | translate"
        [unit]="'devUi.sample.minutes' | translate"
        [labels]="weekLabels()"
        [series]="time()"
      />
    </gp-card>
    <gp-card>
      <strong>{{ 'devUi.chart.progress' | translate }}</strong>
      <span class="statement">{{ 'devUi.chart.progressStatement' | translate }}</span>
      <gp-chart-line
        [label]="'devUi.chart.progress' | translate"
        [summary]="'devUi.chart.progressSummary' | translate"
        [categoryLabel]="'devUi.chart.date' | translate"
        [unit]="'devUi.sample.kg' | translate"
        [highlightLabel]="'devUi.chart.record' | translate"
        [eventLabel]="'devUi.chart.programChange' | translate"
        [labels]="progressLabels()"
        [ticks]="progressTicks()"
        [series]="progress()"
        [events]="events()"
      />
    </gp-card>
    <gp-card>
      <strong>{{ 'devUi.chart.muscles' | translate }}</strong>
      <gp-chart-rank
        [label]="'devUi.chart.muscles' | translate"
        [summary]="'devUi.chart.musclesSummary' | translate"
        [categoryLabel]="'devUi.chart.muscleGroup' | translate"
        [unit]="'devUi.sample.sets' | translate"
        [items]="muscles()"
      />
    </gp-card>
    <gp-card>
      <strong>{{ 'devUi.chart.calendar' | translate }}</strong>
      <gp-chart-calendar
        [label]="'devUi.chart.calendar' | translate"
        [summary]="'devUi.chart.calendarSummary' | translate"
        [unit]="'devUi.sample.minutes' | translate"
        [from]="monthStart"
        [to]="monthEnd"
        [days]="days"
      />
    </gp-card>
    <gp-card>
      <strong>{{ 'devUi.chart.calendarYear' | translate }}</strong>
      <gp-chart-calendar
        layout="year"
        [label]="'devUi.chart.calendarYear' | translate"
        [summary]="'devUi.chart.calendarYearSummary' | translate"
        [unit]="'devUi.sample.minutes' | translate"
        [from]="yearStart"
        [to]="today"
        [days]="days"
      />
    </gp-card>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-4);
    }

    .statement {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DevCharts {
  private readonly translate = inject(TranslateService);
  private readonly format = inject(FormatService);
  /** Übersetzungen nachziehen, wenn die Sprache wechselt. */
  private readonly lang = toSignal(
    this.translate.onLangChange.pipe(
      map((e) => e.lang),
      startWith(this.translate.getCurrentLang()),
    ),
  );

  protected readonly today = formatDay(new Date());
  protected readonly monthStart = `${this.today.slice(0, 7)}-01`;
  protected readonly monthEnd = endOfMonth(this.today.slice(0, 7));
  protected readonly yearStart = addDays(this.today, -364);

  private readonly weeks = Array.from({ length: WEEKS }, (_, i) =>
    addDays(startOfWeek(this.today), (i - WEEKS + 1) * 7),
  );

  private t(key: string, params?: Record<string, unknown>): string {
    this.lang();
    return this.translate.instant(`devUi.chart.${key}`, params);
  }

  protected readonly weekLabels = computed(() => {
    this.lang();
    return weekTicks(this.weeks, (week) => this.translate.instant('chart.week', { week })).map(
      (t) => t.label,
    );
  });

  protected readonly frequency = computed<readonly ChartSeries[]>(() => [
    { key: 'count', label: this.t('trainings'), values: COUNTS },
  ]);

  protected readonly time = computed<readonly ChartSeries[]>(() => [
    { key: 'strength', label: this.t('strength'), values: STRENGTH, tone: 1 },
    { key: 'interval', label: this.t('interval'), values: INTERVAL, tone: 2 },
    { key: 'cardio', label: this.t('cardio'), values: CARDIO, tone: 3 },
  ]);

  private readonly progressDays = BEST.map((_, i) => addDays(this.weeks[2], i * 7 + 1));
  protected readonly progressLabels = computed(() => {
    this.lang();
    return this.progressDays.map((day) => this.format.date(localDate(day), 'short'));
  });
  protected readonly progressTicks = computed(() => {
    this.lang();
    const month = new Intl.DateTimeFormat(this.format.language(), { month: 'short' });
    return monthTicks(this.progressDays, (day) => month.format(localDate(day)));
  });
  protected readonly progress = computed<readonly ChartSeries[]>(() => [
    { key: 'best', label: this.t('bestWeight'), values: BEST, highlights: [2, 4, 8] },
  ]);
  protected readonly events = computed<readonly ChartEvent[]>(() => [
    { index: 4, label: this.t('program2') },
  ]);

  protected readonly muscles = computed<readonly RankItem[]>(() => [
    { key: 'chest', label: this.t('chest'), value: 24 },
    { key: 'back', label: this.t('back'), value: 22 },
    { key: 'shoulders', label: this.t('shoulders'), value: 16 },
    { key: 'arms', label: this.t('arms'), value: 14 },
    { key: 'legs', label: this.t('legs'), value: 4, hint: this.t('neglected') },
  ]);

  /** Trainingstage: drei bis vier je Woche über das letzte Jahr, Dauer nach festem Muster. */
  protected readonly days: readonly CalendarDay[] = Array.from({ length: 365 }, (_, i) =>
    addDays(this.yearStart, i),
  )
    .filter((_, i) => [0, 2, 4].includes(i % 7) || i % 11 === 0)
    .map((date, i) => ({ date, value: [35, 60, 90, 120, 50, 75][i % 6] }));
}
