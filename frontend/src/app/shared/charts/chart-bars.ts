import {
  ChangeDetectionStrategy,
  Component,
  booleanAttribute,
  computed,
  input,
  signal,
} from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { Chip } from '../ui/chip/chip';
import { DataColumn } from '../ui/data-table/data-table';
import { ChartRow, ChartSeries, ChartTone, toneOf } from './chart';
import { ChartBase } from './chart-base';
import { ChartTick } from './chart-dates';
import { ChartFrame } from './chart-frame';
import { allIntegers, bands, linear, niceTicks, stack, thin, totals } from './chart-scale';

/** Abstände der Zeichenfläche in Bildpunkten (Platz für Achsenbeschriftung und Ziellinie). */
const PAD = { top: 18, right: 4, bottom: 22 } as const;
/** Mindestbreite je Beschriftung der waagerechten Achse. */
const TICK_SPACE = 56;

interface BarPart {
  readonly key: string;
  readonly tone: ChartTone;
  readonly y: number;
  readonly height: number;
}

interface Bar {
  readonly index: number;
  readonly x: number;
  readonly width: number;
  readonly parts: readonly BarPart[];
  readonly muted: boolean;
}

/**
 * Säulendiagramm (#78, docs/04 §5.8b „Häufigkeit“, „Trainingszeit“, „Volumen nach Muskelgruppe“): eine Säule je
 * Eintrag, mit mehreren Reihen gestapelt. Optional Ziellinie (gestrichelt) und gedämpfte Säulen unter dem Ziel;
 * mehrere Reihen bekommen eine Legende aus Chips, die Anteile ein- und ausblenden.
 */
@Component({
  selector: 'gp-chart-bars',
  imports: [ChartFrame, Chip, TranslatePipe],
  templateUrl: './chart-bars.html',
  styleUrl: './chart-bars.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ChartBars extends ChartBase {
  /** Beschriftung je Eintrag (Wertanzeige, Tabelle), z. B. „KW 46“. */
  readonly labels = input.required<readonly string[]>();
  readonly series = input.required<readonly ChartSeries[]>();
  /** Achsenmarken; ohne Angabe die Beschriftungen, ausgedünnt nach Breite. */
  readonly ticks = input<readonly ChartTick[] | null>(null);
  /** Zielwert als waagerechte Linie, z. B. geplante Trainings je Woche. */
  readonly target = input<number | null>(null);
  /** Säulen unter dem Ziel gedämpft zeigen. */
  readonly muteBelowTarget = input(false, { transform: booleanAttribute });
  /** Hervorgehobener Eintrag, z. B. die laufende Woche. */
  readonly current = input<number | null>(null);
  /** Höhe der Zeichenfläche in Bildpunkten. */
  readonly height = input(160);

  protected readonly PAD_TOP = PAD.top;

  /** Über die Legende ausgeblendete Reihen. */
  protected readonly hidden = signal<ReadonlySet<string>>(new Set());

  protected readonly visible = computed(() =>
    this.series().filter((s) => !this.hidden().has(s.key)),
  );
  protected readonly stacked = computed(() => this.series().length > 1);
  private readonly sums = computed(() => totals(this.visible().map((s) => s.values)));

  protected readonly yTicks = computed(() => {
    const max = Math.max(0, ...this.sums(), this.target() ?? 0);
    const integer = allIntegers([...this.series().flatMap((s) => s.values), this.target()]);
    return niceTicks(0, max, Math.max(2, Math.floor(this.height() / 40)), true, integer);
  });

  /** Achsenwerte als Text, mit der Genauigkeit der Schrittweite. */
  protected readonly tickText = computed(() => {
    const format = this.tickFormat(this.yTicks().step);
    return this.yTicks().values.map((value) => ({ value, text: format(value) }));
  });

  /** Breite der Wertebeschriftung links, geschätzt aus dem längsten Text. */
  protected readonly left = computed(
    () => 8 + 6.5 * Math.max(...this.tickText().map((tick) => tick.text.length)),
  );

  protected readonly plotWidth = computed(() =>
    Math.max(0, this.width() - this.left() - PAD.right),
  );
  protected readonly bottom = computed(() => this.height() - PAD.bottom);
  protected readonly y = computed(() =>
    linear([this.yTicks().min, this.yTicks().max], [this.bottom(), PAD.top]),
  );
  private readonly bands = computed(() =>
    bands(this.labels().length, this.plotWidth(), this.labels().length > 26 ? 0.2 : 0.3).map(
      (b) => ({
        ...b,
        x: b.x + this.left(),
        center: b.center + this.left(),
      }),
    ),
  );

  protected readonly bars = computed<readonly Bar[]>(() => {
    const y = this.y();
    const visible = this.visible();
    const stacks = stack(visible.map((s) => s.values));
    const target = this.target();
    return this.bands().map((band, index) => ({
      index,
      x: band.x,
      width: band.width,
      muted: this.muteBelowTarget() && target !== null && (this.sums()[index] ?? 0) < target,
      parts: visible
        .map((series, s) => {
          // Reihen kürzer als die Beschriftungen: fehlende Werte wie null
          const part = stacks[s][index] ?? { y0: 0, y1: 0 };
          return {
            key: series.key,
            tone: toneOf(series, this.series().indexOf(series)),
            y: y(part.y1),
            height: y(part.y0) - y(part.y1),
          };
        })
        .filter((part) => part.height > 0),
    }));
  });

  protected readonly xTicks = computed(() => {
    const ticks = this.ticks() ?? this.labels().map((label, index) => ({ index, label }));
    const max = Math.max(1, Math.floor(this.plotWidth() / TICK_SPACE));
    const bands = this.bands();
    return thin(ticks, max)
      .filter((tick) => bands[tick.index])
      .map((tick, i, all) => ({
        ...tick,
        x: bands[tick.index].center,
        anchor:
          all.length > 1 && i === 0
            ? 'start'
            : all.length > 1 && i === all.length - 1
              ? 'end'
              : 'middle',
      }));
  });

  protected readonly targetY = computed(() => {
    const target = this.target();
    return target === null ? null : this.y()(target);
  });

  protected readonly targetText = computed(() => {
    const target = this.target();
    return target === null
      ? ''
      : this.translate.instant('chart.target', { value: this.number()(target) });
  });

  protected readonly readout = computed(() => {
    const index = this.active();
    if (index === null || !this.labels()[index]) return null;
    const parts = this.stacked()
      ? [
          ...this.visible().map((s) => `${s.label} ${this.valueText(s.values[index])}`),
          `${this.translate.instant('chart.total')} ${this.valueText(this.sums()[index])}`,
        ]
      : [this.valueText(this.series()[0]?.values[index])];
    const target = this.target();
    if (target !== null && (this.sums()[index] ?? 0) < target)
      parts.push(this.translate.instant('chart.belowTarget'));
    return `${this.labels()[index]}: ${parts.join(' · ')}`;
  });

  protected readonly columns = computed<readonly DataColumn[]>(() => [
    { key: 'label', label: this.category() },
    ...this.series().map((s) => ({ key: `s-${s.key}`, label: s.label, numeric: true })),
    ...(this.stacked()
      ? [{ key: 'total', label: this.translate.instant('chart.total'), numeric: true }]
      : []),
  ]);

  protected readonly rows = computed<readonly ChartRow[]>(() => {
    const all = totals(this.series().map((s) => s.values));
    return this.labels().map((label, index) => ({
      key: String(index),
      label,
      ...Object.fromEntries(
        this.series().map((s) => [`s-${s.key}`, this.valueText(s.values[index])]),
      ),
      ...(this.stacked() ? { total: this.valueText(all[index]) } : {}),
    }));
  });

  protected count(): number {
    return this.labels().length;
  }

  protected centers(): readonly number[] {
    return this.bands().map((b) => b.center);
  }

  protected override initialIndex(): number {
    return this.current() ?? this.count() - 1;
  }

  protected toggle(key: string): void {
    const next = new Set(this.hidden());
    if (next.has(key)) next.delete(key);
    else next.add(key);
    this.hidden.set(next);
  }

  protected tone(series: ChartSeries): ChartTone {
    return toneOf(series, this.series().indexOf(series));
  }
}
