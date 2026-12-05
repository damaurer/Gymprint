import { ChangeDetectionStrategy, Component, computed, inject, input } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { map, startWith } from 'rxjs';

import { FormatService } from '../../core/format/format.service';
import { noonOf } from '../../core/nutrition/nutrition';
import type { StatisticsPeriod } from '../../core/statistics/statistics';
import {
  type NutritionResponse,
  StatisticsService,
} from '../../core/statistics/statistics.service';
import type { ChartSeries } from '../../shared/charts/chart';
import { ChartBars } from '../../shared/charts/chart-bars';
import { StatCard } from './stat-card';

/**
 * Karte Ernährung der Statistik (#93, FA-STAT-12, Kann): Kalorien je Tag mit Einträgen gegen das Ziel, Kernaussage mit
 * Durchschnitt, Tagen im Ziel und Protein. Daten vom Server (`/api/statistics/nutrition`, Ziele als Momentaufnahme am
 * Tag); erscheint nur mit Daten.
 */
@Component({
  selector: 'gp-statistics-nutrition',
  imports: [ChartBars, StatCard, TranslatePipe],
  template: `
    @if (days().length > 0) {
      <gp-stat-card
        [heading]="'statistics.nutrition.title' | translate"
        [statement]="statement()"
        data-testid="card-nutrition"
      >
        <gp-chart-bars
          [label]="'statistics.nutrition.title' | translate"
          [summary]="'statistics.nutrition.summary' | translate"
          [categoryLabel]="'statistics.nutrition.day' | translate"
          [unit]="'statistics.unit.kcal' | translate"
          [labels]="labels()"
          [series]="series()"
          [target]="target()"
        />
      </gp-stat-card>
    }
  `,
  styles: `
    :host {
      display: contents;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StatisticsNutritionCard {
  readonly period = input.required<StatisticsPeriod>();

  private readonly statistics = inject(StatisticsService);
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);
  private readonly lang = toSignal(
    this.translate.onLangChange.pipe(
      map((event) => event.lang),
      startWith(this.translate.getCurrentLang()),
    ),
  );

  private readonly state = this.statistics.query<NutritionResponse>(() => ({
    key: `statistics:nutrition:${this.period()}`,
    url: '/api/statistics/nutrition',
    params: { period: this.period() },
  }));

  protected readonly days = computed(() => {
    const state = this.state();
    return state.status === 'ready' ? state.value.days.filter((day) => day.entries > 0) : [];
  });

  protected readonly labels = computed(() => {
    this.lang();
    return this.days().map((day) => this.format.date(noonOf(day.date), 'short'));
  });

  protected readonly series = computed<ChartSeries[]>(() => [
    {
      key: 'kcal',
      label: this.translate.instant('statistics.nutrition.kcal'),
      values: this.days().map((day) => day.kcal),
    },
  ]);

  /** Ziellinie: das aktuelle Ziel (die Tage selbst zählen gegen ihr damaliges). */
  protected readonly target = computed(() => {
    const state = this.state();
    return state.status === 'ready' ? state.value.goals.kcal : null;
  });

  protected readonly statement = computed(() => {
    this.lang();
    const days = this.days();
    if (days.length === 0) return null;
    const average = days.reduce((sum, day) => sum + day.kcal, 0) / days.length;
    const protein = days.reduce((sum, day) => sum + day.proteinG, 0) / days.length;
    const inGoal = days.filter((day) => day.kcal <= day.goals.kcal).length;
    return this.translate.instant('statistics.nutrition.statement', {
      average: this.format.kcal(Math.round(average)),
      days: days.length,
      inGoal,
      protein: this.format.grams(Math.round(protein)),
    });
  });
}
