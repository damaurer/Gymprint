import { ChangeDetectionStrategy, Component, computed, inject, input } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { map, startWith } from 'rxjs';

import { FormatService } from '../../core/format/format.service';
import { kgToUnit } from '../../core/format/weight';
import { noonOf } from '../../core/nutrition/nutrition';
import { PreferencesService } from '../../core/preferences/preferences.service';
import type { BodyMeasurement } from '../../core/profile/profile';
import { ProfileService } from '../../core/profile/profile.service';
import type { StatisticsRange } from '../../core/statistics/statistics';
import type { ChartSeries } from '../../shared/charts/chart';
import { ChartLine } from '../../shared/charts/chart-line';
import { StatCard } from './stat-card';

/**
 * Verlauf von Gewicht und Körperfett (#105, FA-PROF): Liniendiagramm aus den Körperdaten des Fitnessprofils, lokal
 * gelesen (auch offline). Erscheint nur mit Zustimmung zu Gesundheitsangaben und mit Messungen; ohne `range` alle
 * Messungen (Profil), sonst die des Zeitraums der Statistik.
 */
@Component({
  selector: 'gp-body-chart',
  imports: [ChartLine],
  template: `
    @if (visible()) {
      <gp-chart-line
        data-testid="body-chart"
        [label]="text('profile.body.chart')"
        [summary]="summary()"
        [categoryLabel]="text('profile.body.chartDay')"
        [labels]="labels()"
        [series]="series()"
        [height]="height()"
      />
    }
  `,
  styles: `
    :host {
      display: block;
      min-width: 0;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class BodyChart {
  readonly range = input<StatisticsRange | null>(null);
  readonly height = input(140);

  private readonly profile = inject(ProfileService);
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);
  private readonly unit = inject(PreferencesService).weightUnit;
  private readonly lang = toSignal(
    this.translate.onLangChange.pipe(
      map((event) => event.lang),
      startWith(this.translate.getCurrentLang()),
    ),
  );

  protected readonly entries = computed<BodyMeasurement[]>(() => {
    const range = this.range();
    return this.profile
      .measurements()
      .filter((m) => m.weightKg !== null || m.bodyFatPct !== null)
      .filter((m) => !range || (m.date >= range.from && m.date <= range.to));
  });

  readonly visible = computed(() => this.profile.healthConsent() && this.entries().length > 0);

  protected readonly labels = computed(() => {
    this.lang();
    return this.entries().map((m) => this.format.date(noonOf(m.date), 'short'));
  });

  protected readonly series = computed<ChartSeries[]>(() => {
    this.lang();
    const entries = this.entries();
    const unit = this.unit();
    const series: ChartSeries[] = [];
    if (entries.some((m) => m.weightKg !== null))
      series.push({
        key: 'weight',
        label: `${this.text('profile.body.weight')} (${unit})`,
        values: entries.map((m) => (m.weightKg === null ? null : kgToUnit(m.weightKg, unit))),
      });
    if (entries.some((m) => m.bodyFatPct !== null))
      series.push({
        key: 'bodyFat',
        label: `${this.text('profile.body.bodyFat')} (%)`,
        values: entries.map((m) => m.bodyFatPct),
        tone: 2,
      });
    return series;
  });

  protected readonly summary = computed(() => {
    this.lang();
    const entries = this.entries();
    const last = entries.at(-1);
    return this.text('profile.body.chartSummary', {
      count: entries.length,
      last: last ? this.format.date(noonOf(last.date), 'short') : '',
    });
  });

  protected text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}

/** Karte der Statistik (#105): Körperdaten im Zeitraum, nur mit Zustimmung und Messungen. */
@Component({
  selector: 'gp-statistics-body',
  imports: [BodyChart, StatCard, TranslatePipe],
  template: `
    @if (visible()) {
      <gp-stat-card [heading]="'profile.body.chart' | translate" data-testid="card-body">
        <gp-body-chart [range]="range()" />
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
export class StatisticsBodyCard {
  readonly range = input.required<StatisticsRange>();
  private readonly profile = inject(ProfileService);

  protected readonly visible = computed(() => {
    const range = this.range();
    return (
      this.profile.healthConsent() &&
      this.profile
        .measurements()
        .some(
          (m) =>
            (m.weightKg !== null || m.bodyFatPct !== null) &&
            m.date >= range.from &&
            m.date <= range.to,
        )
    );
  });
}
