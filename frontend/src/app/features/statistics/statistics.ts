import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { map, startWith } from 'rxjs';

import { FormatService } from '../../core/format/format.service';
import { kgToUnit } from '../../core/format/weight';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import {
  STATISTICS_PERIODS,
  type SeriesWeek,
  type StatisticsPeriod,
} from '../../core/statistics/statistics';
import {
  DEFAULT_PERIOD,
  MIN_CHART_WEEKS,
  type StatisticsSummary,
  StatisticsService,
  isPeriod,
} from '../../core/statistics/statistics.service';
import { Icon } from '../../shared/icon/icon';
import type { IconName } from '../../shared/icon/icon-names';
import type { ChartSeries, RankItem } from '../../shared/charts/chart';
import { ChartBars } from '../../shared/charts/chart-bars';
import { weekTicks } from '../../shared/charts/chart-dates';
import { ChartLine } from '../../shared/charts/chart-line';
import { ChartRank } from '../../shared/charts/chart-rank';
import { Button } from '../../shared/ui/button/button';
import { Chip } from '../../shared/ui/chip/chip';
import { type DataColumn, DataTable } from '../../shared/ui/data-table/data-table';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';
import { type SegmentOption, Segmented } from '../../shared/ui/form/segmented';
import { Skeleton } from '../../shared/ui/skeleton/skeleton';
import { StatisticsCalendarCard } from './calendar-card';
import { StatisticsBodyCard } from './body-card';
import { StatisticsNutritionCard } from './nutrition-card';
import { ExerciseProgress } from './exercise-progress';
import { StatisticsRecordsCard } from './records-card';
import { StatCard } from './stat-card';

/** Im Volumen „Nach Muskelgruppe“ eigene Anteile für so viele Gruppen, der Rest als „Weitere“. */
const VOLUME_GROUPS = 2;

/** Kachel der Kennzahlen (FA-STAT-02) mit Veränderung zum Vorzeitraum. */
interface KpiTile {
  readonly key: string;
  readonly label: string;
  readonly value: string;
  readonly change: { readonly text: string; readonly icon: IconName } | null;
}

interface WeekRow {
  readonly key: string;
  readonly week: string;
  readonly sessions: string;
  readonly duration: string;
  readonly volume: string;
}

/**
 * Bildschirm `Statistik` (#79, docs/04 §5.8b, FA-STAT-01/-02/-13/-14): Zeitraum in der URL (`?period=3m`),
 * Kennzahlen mit Veränderung zum Vorzeitraum und je Diagramm eine Karte mit Kernaussage, antippbaren Werten und
 * Tabellenansicht. Kennzahlen und Wochendiagramme rechnet `StatisticsService` aus den gespiegelten Wochenwerten (auch
 * offline aktuell); Fortschritt, Kalender und Bestleistungen kommen vom Server und werden erst geladen, wenn ihre
 * Karte in den sichtbaren Bereich kommt.
 */
@Component({
  selector: 'gp-statistics',
  imports: [
    Button,
    ChartBars,
    ChartLine,
    ChartRank,
    Chip,
    DataTable,
    EmptyState,
    ExerciseProgress,
    Icon,
    RouterLink,
    Segmented,
    Skeleton,
    StatCard,
    StatisticsCalendarCard,
    StatisticsBodyCard,
    StatisticsNutritionCard,
    StatisticsRecordsCard,
    TranslatePipe,
  ],
  templateUrl: './statistics.html',
  styleUrl: './statistics.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Statistics {
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly translate = inject(TranslateService);
  private readonly format = inject(FormatService);
  private readonly connectivity = inject(ConnectivityService);
  private readonly lang = toSignal(
    this.translate.onLangChange.pipe(
      map((event) => event.lang),
      startWith(this.translate.getCurrentLang()),
    ),
  );

  protected readonly periods = STATISTICS_PERIODS;
  protected readonly minChartWeeks = MIN_CHART_WEEKS;

  protected readonly period = toSignal(
    this.route.queryParamMap.pipe(
      map((params) => {
        const value = params.get('period');
        return isPeriod(value) ? value : DEFAULT_PERIOD;
      }),
    ),
    { initialValue: DEFAULT_PERIOD },
  );

  protected readonly view = inject(StatisticsService).summary(this.period);
  protected readonly offline = this.connectivity.offline;

  protected readonly volumeMode = signal<'total' | 'muscle'>('total');

  protected readonly asOf = computed(() => {
    this.lang();
    const asOf = this.view()?.asOf;
    return asOf
      ? this.t('statistics.offline', { date: this.format.date(asOf, 'year') })
      : this.t('statistics.offlineUnknown');
  });

  private readonly weeks = computed<readonly SeriesWeek[]>(() => this.view()?.weeks ?? []);

  protected readonly ticks = computed(() => {
    this.lang();
    return weekTicks(
      this.weeks().map((week) => week.weekStart),
      (week) => this.t('chart.week', { week }),
    );
  });
  protected readonly labels = computed(() => this.ticks().map((tick) => tick.label));

  protected readonly currentIndex = computed(() => {
    const view = this.view();
    if (!view) return null;
    const index = view.weeks.findIndex((week) => week.weekStart === view.currentWeek);
    return index < 0 ? null : index;
  });

  // --- Kennzahlen ---

  protected readonly tiles = computed<readonly KpiTile[]>(() => {
    this.lang();
    const view = this.view();
    if (!view) return [];
    const { kpis, change } = view;
    const unit = this.format.weightUnit();
    const percent = (value: number | null | undefined) => this.change(value, view, false);
    return [
      {
        key: 'sessions',
        label: this.t('statistics.kpi.sessions'),
        value: this.format.number(kpis.sessionCount),
        change: percent(change?.sessionCount),
      },
      {
        key: 'duration',
        label: this.t('statistics.kpi.duration'),
        value: `${this.format.number(kpis.durationSeconds / 3600, 1)} ${this.t('home.week.hours')}`,
        change: percent(change?.durationSeconds),
      },
      {
        key: 'averageDuration',
        label: this.t('statistics.kpi.averageDuration'),
        value:
          kpis.averageDurationSeconds === null
            ? '–'
            : this.format.duration(kpis.averageDurationSeconds),
        change: percent(change?.averageDurationSeconds),
      },
      {
        key: 'volume',
        label: this.t('statistics.kpi.volume'),
        value: `${this.format.number(kgToUnit(kpis.volumeKg, unit))} ${unit}`,
        change: percent(change?.volumeKg),
      },
      {
        key: 'adherence',
        label: this.t('statistics.kpi.adherence'),
        value: kpis.adherencePercent === null ? '–' : `${kpis.adherencePercent} %`,
        change: this.change(change?.adherencePoints, view, true),
      },
      {
        key: 'streak',
        label: this.t('statistics.kpi.streak'),
        value: this.weeksText(view.streak.weeks),
        change: null,
      },
      {
        key: 'longestStreak',
        label: this.t('statistics.kpi.longestStreak'),
        value: this.weeksText(kpis.longestStreakWeeks),
        change: percent(change?.longestStreakWeeks),
      },
      {
        key: 'records',
        label: this.t('statistics.kpi.records'),
        value: this.format.number(kpis.personalRecordCount),
        change: percent(change?.personalRecordCount),
      },
    ];
  });

  // --- Häufigkeit ---

  protected readonly frequency = computed<readonly ChartSeries[]>(() => {
    this.lang();
    return [
      {
        key: 'sessions',
        label: this.t('statistics.frequency.series'),
        values: this.weeks().map((week) => week.sessionCount),
      },
    ];
  });

  protected readonly frequencyStatement = computed(() => {
    this.lang();
    const view = this.view();
    if (!view) return '';
    const total = this.weeks().reduce((sum, week) => sum + week.sessionCount, 0);
    return this.t('statistics.frequency.statement', {
      average: this.format.number(total / Math.max(1, this.weeks().length), 1),
      target: this.format.number(view.weeklyTarget),
    });
  });

  protected readonly frequencySummary = computed(() => {
    this.lang();
    const view = this.view();
    if (!view) return '';
    return this.t('statistics.frequency.summary', {
      weeks: this.weeks().length,
      below: this.weeks().filter((week) => !week.fulfilled && week.weekStart !== view.currentWeek)
        .length,
      target: view.weeklyTarget,
    });
  });

  // --- Trainingszeit ---

  protected readonly time = computed<readonly ChartSeries[]>(() => {
    this.lang();
    const minutes = (seconds: number) => Math.round(seconds / 60);
    return [
      {
        key: 'strength',
        label: this.t('statistics.time.strength'),
        tone: 1,
        values: this.weeks().map((week) => minutes(week.strengthSeconds)),
      },
      {
        key: 'interval',
        label: this.t('statistics.time.interval'),
        tone: 2,
        values: this.weeks().map((week) => minutes(week.intervalSeconds)),
      },
      {
        key: 'endurance',
        label: this.t('statistics.time.endurance'),
        tone: 3,
        values: this.weeks().map((week) => minutes(week.enduranceSeconds)),
      },
    ];
  });

  protected readonly timeStatement = computed(() => {
    this.lang();
    // Aus denselben (gerundeten) Minuten wie die Säulen
    const series = this.time();
    const sum = (values: readonly (number | null)[]) =>
      values.reduce<number>((total, value) => total + (value ?? 0), 0);
    const strength = sum(series[0]!.values);
    const total = series.reduce((all, s) => all + sum(s.values), 0);
    return this.t('statistics.time.statement', {
      average: this.format.number(total / Math.max(1, this.weeks().length)),
      share: total === 0 ? 0 : Math.round((strength * 100) / total),
    });
  });

  protected readonly timeSummary = computed(() => {
    this.lang();
    const seconds = this.weeks().reduce((sum, week) => sum + week.durationSeconds, 0);
    return this.t('statistics.time.summary', { total: this.format.duration(seconds) });
  });

  // --- Volumen ---

  protected readonly volumeOptions = computed<readonly SegmentOption[]>(() => {
    this.lang();
    return [
      { value: 'total', label: this.t('statistics.volume.total') },
      { value: 'muscle', label: this.t('statistics.volume.byMuscle') },
    ];
  });

  protected readonly volumeUnit = computed(() => this.format.weightUnit());
  protected readonly volumeFormat = (value: number) => this.format.number(value);

  private toUnit(kg: number): number {
    return Math.round(kgToUnit(kg, this.format.weightUnit()));
  }

  protected readonly volume = computed<readonly ChartSeries[]>(() => {
    this.lang();
    return [
      {
        key: 'volume',
        label: this.t('statistics.volume.series'),
        values: this.weeks().map((week) => this.toUnit(week.volumeKg)),
      },
    ];
  });

  /** Gestapelt nach Hauptmuskelgruppe: die volumenstärksten Gruppen des Zeitraums, der Rest als „Weitere“. */
  protected readonly volumeByMuscle = computed<readonly ChartSeries[]>(() => {
    this.lang();
    const weeks = this.weeks();
    const totals = new Map<string, number>();
    for (const week of weeks)
      for (const group of week.muscleGroups)
        totals.set(group.group, (totals.get(group.group) ?? 0) + group.volumeKg);
    const top = [...totals.entries()]
      .filter(([, kg]) => kg > 0)
      .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
      .slice(0, VOLUME_GROUPS)
      .map(([group]) => group);
    const groupKg = (week: SeriesWeek, group: string) =>
      week.muscleGroups.find((values) => values.group === group)?.volumeKg ?? 0;
    const series: ChartSeries[] = top.map((group, index) => ({
      key: group,
      label: this.groupName(group),
      tone: (index + 1) as 1 | 2,
      values: weeks.map((week) => this.toUnit(groupKg(week, group))),
    }));
    const rest = weeks.map((week) =>
      this.toUnit(Math.max(0, week.volumeKg - top.reduce((sum, g) => sum + groupKg(week, g), 0))),
    );
    if (rest.some((value) => value > 0) || series.length === 0)
      series.push({
        key: 'other',
        label: this.t('statistics.volume.other'),
        tone: 3,
        values: rest,
      });
    return series;
  });

  protected readonly volumeStatement = computed(() => {
    this.lang();
    const values = this.volume()[0]!.values as readonly number[];
    const total = values.reduce((sum, value) => sum + value, 0);
    const unit = this.volumeUnit();
    return this.t('statistics.volume.statement', {
      average: `${this.format.number(total / Math.max(1, values.length))} ${unit}`,
      total: `${this.format.number(total)} ${unit}`,
    });
  });

  protected readonly volumeSummary = computed(() => {
    this.lang();
    const values = this.volume()[0]!.values as readonly number[];
    const total = values.reduce((sum, value) => sum + value, 0);
    return this.t('statistics.volume.summary', {
      total: `${this.format.number(total)} ${this.volumeUnit()}`,
    });
  });

  // --- Muskelgruppen ---

  protected readonly muscles = computed<readonly RankItem[]>(() => {
    this.lang();
    return (this.view()?.muscles ?? []).map((share) => ({
      key: share.group,
      label: this.groupName(share.group),
      value: share.sets,
      hint: share.neglected ? this.t('statistics.muscles.neglected') : null,
    }));
  });

  protected readonly musclesStatement = computed(() => {
    this.lang();
    const top = this.view()?.muscles[0];
    return top && top.sets > 0
      ? this.t('statistics.muscles.statement', {
          group: this.groupName(top.group),
          sets: this.format.number(top.sets),
        })
      : this.t('statistics.muscles.statementNone');
  });

  protected readonly musclesSummary = computed(() => {
    this.lang();
    const muscles = this.view()?.muscles ?? [];
    return this.t('statistics.muscles.summary', {
      count: muscles.length,
      neglected: muscles.filter((share) => share.neglected).length,
    });
  });

  // --- Leerzustand mit wenigen Daten ---

  protected readonly weekColumns = computed<readonly DataColumn[]>(() => {
    this.lang();
    return [
      { key: 'week', label: this.t('statistics.week') },
      { key: 'sessions', label: this.t('statistics.kpi.sessions'), numeric: true },
      { key: 'duration', label: this.t('statistics.kpi.duration'), numeric: true },
      { key: 'volume', label: this.t('statistics.kpi.volume'), numeric: true },
    ];
  });

  protected readonly weekRows = computed<readonly WeekRow[]>(() => {
    this.lang();
    const weeks = this.view()?.trainedWeeks ?? [];
    const ticks = weekTicks(
      weeks.map((week) => week.weekStart),
      (week) => this.t('chart.week', { week }),
    );
    return weeks.map((week, index) => ({
      key: week.weekStart,
      week: ticks[index]!.label,
      sessions: this.format.number(week.sessionCount),
      duration: this.format.duration(week.durationSeconds),
      volume: `${this.format.number(this.toUnit(week.volumeKg))} ${this.volumeUnit()}`,
    }));
  });

  protected readonly weekRowKey = (row: WeekRow) => row.key;

  protected select(period: StatisticsPeriod): void {
    // Zeitraum in der URL, damit Zurück und Neuladen ihn behalten; kein eigener Verlaufseintrag je Wechsel
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { period: period === DEFAULT_PERIOD ? null : period },
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });
  }

  protected periodName(period: StatisticsPeriod): string {
    this.lang();
    return this.t(`statistics.periodName.${period}`);
  }

  private groupName(group: string): string {
    const key = `exercises.value.muscleGroup.${group}`;
    const name = this.t(key);
    return name === key ? this.t('statistics.muscles.unknown') : name;
  }

  private weeksText(count: number): string {
    return count === 1 ? this.t('statistics.weeksOne') : this.t('statistics.weeks', { count });
  }

  private change(
    value: number | null | undefined,
    view: StatisticsSummary,
    points: boolean,
  ): KpiTile['change'] {
    if (view.previousRange === null) return null;
    if (value === null || value === undefined)
      return { text: this.t('statistics.change.none'), icon: 'minus' };
    const abs = this.format.number(Math.abs(value));
    if (value === 0) return { text: this.t('statistics.change.same'), icon: 'arrow-right' };
    const key = `statistics.change.${value > 0 ? 'up' : 'down'}${points ? 'Points' : ''}`;
    return { text: this.t(key, { value: abs }), icon: value > 0 ? 'arrow-up' : 'arrow-down' };
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
