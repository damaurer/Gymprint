import {
  ChangeDetectionStrategy,
  Component,
  booleanAttribute,
  computed,
  input,
} from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { DataColumn } from '../ui/data-table/data-table';
import { ChartEvent, ChartRow, ChartSeries, ChartTone, toneOf } from './chart';
import { ChartBase } from './chart-base';
import { ChartTick } from './chart-dates';
import { ChartFrame } from './chart-frame';
import { allIntegers, bands, linear, niceTicks, segments, thin } from './chart-scale';

const PAD = { top: 22, right: 8, bottom: 22 } as const;
/** Abstand der äußeren Punkte vom Rand, damit Markierungen nicht abgeschnitten werden. */
const INSET = 8;
const TICK_SPACE = 56;

interface Point {
  readonly index: number;
  readonly x: number;
  readonly y: number;
  readonly highlight: boolean;
}

interface Line {
  readonly key: string;
  readonly tone: ChartTone;
  /** Ein Pfad je durchgehendem Abschnitt; fehlende Werte ergeben Lücken. */
  readonly paths: readonly string[];
  readonly points: readonly Point[];
}

/**
 * Liniendiagramm (#78, docs/04 §5.8b „Volumen“, „Fortschritt je Übung“): Punkte je Eintrag, Lücken bei fehlenden
 * Werten, hervorgehobene Punkte (Bestleistungen), senkrechte Markierungen mit Kurzbeschriftung (Programmwechsel)
 * und optional eine Ziellinie. Die Achse beginnt nahe am kleinsten Wert, mit `zero` bei 0.
 */
@Component({
  selector: 'gp-chart-line',
  imports: [ChartFrame, TranslatePipe],
  templateUrl: './chart-line.html',
  styleUrl: './chart-line.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ChartLine extends ChartBase {
  readonly labels = input.required<readonly string[]>();
  readonly series = input.required<readonly ChartSeries[]>();
  readonly ticks = input<readonly ChartTick[] | null>(null);
  readonly events = input<readonly ChartEvent[]>([]);
  readonly target = input<number | null>(null);
  /** Achse ab 0 statt nahe am kleinsten Wert. */
  readonly zero = input(false, { transform: booleanAttribute });
  /** Legendentext der hervorgehobenen Punkte, z. B. „Bestleistung“. */
  readonly highlightLabel = input<string | null>(null);
  /** Legendentext der senkrechten Markierungen, z. B. „Programmwechsel“. */
  readonly eventLabel = input<string | null>(null);
  readonly height = input(140);

  private readonly values = computed(() =>
    this.series().flatMap((s) =>
      s.values.filter((v): v is number => v !== null && Number.isFinite(v)),
    ),
  );

  protected readonly yTicks = computed(() => {
    const values = [...this.values(), ...(this.target() === null ? [] : [this.target()!])];
    return niceTicks(
      Math.min(...values),
      Math.max(...values),
      Math.max(2, Math.floor(this.height() / 40)),
      this.zero(),
      allIntegers(values),
    );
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
  protected readonly bottom = computed(() => this.height() - PAD.bottom);
  protected readonly top = PAD.top;
  protected readonly y = computed(() =>
    linear([this.yTicks().min, this.yTicks().max], [this.bottom(), PAD.top]),
  );

  private readonly xs = computed(() => {
    const plot = Math.max(0, this.width() - this.left() - PAD.right - 2 * INSET);
    return bands(this.labels().length, plot, 0).map((b) => b.center + this.left() + INSET);
  });

  protected readonly lines = computed<readonly Line[]>(() => {
    const xs = this.xs();
    const y = this.y();
    return this.series().map((series, s) => {
      const highlights = new Set(series.highlights ?? []);
      const points = series.values.flatMap((value, index) =>
        value === null || !Number.isFinite(value) || xs[index] === undefined
          ? []
          : [{ index, x: xs[index], y: y(value), highlight: highlights.has(index) }],
      );
      const paths = segments(series.values)
        .filter((segment) => segment.end > segment.start)
        .map((segment) =>
          points
            .filter((p) => p.index >= segment.start && p.index <= segment.end)
            .map((p, i) => `${i ? 'L' : 'M'}${p.x.toFixed(1)},${p.y.toFixed(1)}`)
            .join(''),
        );
      return { key: series.key, tone: toneOf(series, s), paths, points };
    });
  });

  protected readonly eventMarks = computed(() =>
    this.events()
      .filter((event) => this.xs()[event.index] !== undefined)
      .map((event) => ({ ...event, x: this.xs()[event.index] })),
  );

  protected readonly xTicks = computed(() => {
    const ticks = this.ticks() ?? this.labels().map((label, index) => ({ index, label }));
    const xs = this.xs();
    const max = Math.max(1, Math.floor((this.width() - this.left()) / TICK_SPACE));
    return thin(ticks, max)
      .filter((tick) => xs[tick.index] !== undefined)
      .map((tick, i, all) => ({
        ...tick,
        x: xs[tick.index],
        anchor:
          all.length > 1 && i === 0
            ? 'start'
            : all.length > 1 && i === all.length - 1
              ? 'end'
              : 'middle',
      }));
  });

  protected readonly activeX = computed(() => {
    const index = this.active();
    return index === null ? null : (this.xs()[index] ?? null);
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

  protected readonly hasHighlights = computed(() =>
    this.series().some((s) => s.highlights?.length),
  );

  protected readonly readout = computed(() => {
    const index = this.active();
    if (index === null || !this.labels()[index]) return null;
    const multiple = this.series().length > 1;
    const parts = this.series().map((s) =>
      multiple ? `${s.label} ${this.valueText(s.values[index])}` : this.valueText(s.values[index]),
    );
    if (this.highlightLabel() && this.series().some((s) => s.highlights?.includes(index))) {
      parts.push(this.highlightLabel()!);
    }
    for (const event of this.events().filter((e) => e.index === index)) parts.push(event.label);
    return `${this.labels()[index]}: ${parts.join(' · ')}`;
  });

  protected readonly columns = computed<readonly DataColumn[]>(() => [
    { key: 'label', label: this.category() },
    ...this.series().map((s) => ({ key: `s-${s.key}`, label: s.label, numeric: true })),
    ...(this.hasHighlights() || this.events().length
      ? [{ key: 'note', label: this.translate.instant('chart.note') }]
      : []),
  ]);

  protected readonly rows = computed<readonly ChartRow[]>(() =>
    this.labels().map((label, index) => {
      const notes = [
        ...(this.highlightLabel() && this.series().some((s) => s.highlights?.includes(index))
          ? [this.highlightLabel()!]
          : []),
        ...this.events()
          .filter((e) => e.index === index)
          .map((e) => e.label),
      ];
      return {
        key: String(index),
        label,
        ...Object.fromEntries(
          this.series().map((s) => [`s-${s.key}`, this.valueText(s.values[index])]),
        ),
        ...(this.hasHighlights() || this.events().length ? { note: notes.join(', ') } : {}),
      };
    }),
  );

  protected count(): number {
    return this.labels().length;
  }

  protected centers(): readonly number[] {
    return this.xs();
  }
}
