import { ChangeDetectionStrategy, Component, computed, input, output } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { DataColumn } from '../ui/data-table/data-table';
import { CalendarDay, ChartRow } from './chart';
import { ChartBase } from './chart-base';
import type { IsoWeekday } from '../ui/form/weekdays';
import { calendarWeeks, localDate, weekdayOrder } from './chart-dates';
import { ChartFrame } from './chart-frame';
import { level } from './chart-scale';

/** Abstand zwischen den Feldern in Bildpunkten. */
const GAP = 3;
/** Höchste Feldgröße im Monatsraster (Smartphone). */
const MONTH_CELL_MAX = 40;
/** Platz für die Wochentage links im Jahresraster bzw. oben im Monatsraster. */
const YEAR_LEFT = 24;
const HEAD = 18;

interface Cell {
  readonly index: number;
  readonly date: string;
  readonly x: number;
  readonly y: number;
  readonly level: number;
}

/**
 * Kalenderraster (#78, docs/04 §5.8b „Kalender“, FA-STAT-08): ein Quadrat je Tag in vier Abstufungen der
 * Akzentfarbe nach Wert (Trainingszeit). `month` zeigt Wochen als Zeilen (Smartphone), `year` Wochen als Spalten
 * (ab Tablet). Pfeiltasten bewegen die Auswahl um einen Tag bzw. eine Woche, Antippen oder Eingabe meldet den Tag
 * über `daySelect` (Training des Tages öffnen).
 */
@Component({
  selector: 'gp-chart-calendar',
  imports: [ChartFrame, TranslatePipe],
  templateUrl: './chart-calendar.html',
  styleUrl: './chart-calendar.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ChartCalendar extends ChartBase {
  readonly days = input.required<readonly CalendarDay[]>();
  /** Erster und letzter Tag des Rasters (einschließlich), „JJJJ-MM-TT“. */
  readonly from = input.required<string>();
  readonly to = input.required<string>();
  readonly layout = input<'month' | 'year'>('month');
  /** Wochenbeginn der Person (1 = Montag, 7 = Sonntag). */
  readonly weekStart = input<IsoWeekday>(1);
  /** Tag angetippt bzw. mit Eingabe gewählt. */
  readonly daySelect = output<string>();

  protected readonly HEAD = HEAD;

  private readonly values = computed(() => {
    const map = new Map<string, number>();
    for (const day of this.days()) map.set(day.date, (map.get(day.date) ?? 0) + day.value);
    return map;
  });

  private readonly max = computed(() => Math.max(0, ...this.values().values()));
  private readonly weeks = computed(() => calendarWeeks(this.from(), this.to(), this.weekStart()));

  /** Alle Tage des Zeitraums in Reihenfolge; die Auswahl ist ein Index darin. */
  protected readonly dates = computed(() =>
    this.weeks()
      .flat()
      .filter((d): d is string => d !== null),
  );

  protected readonly size = computed(() => {
    const weeks = this.weeks().length || 1;
    if (this.layout() === 'month') {
      return Math.max(12, Math.min(MONTH_CELL_MAX, Math.floor((this.width() - 6 * GAP) / 7)));
    }
    return Math.max(6, Math.floor((this.width() - YEAR_LEFT - (weeks - 1) * GAP) / weeks));
  });

  protected readonly cells = computed<readonly Cell[]>(() => {
    const size = this.size();
    const step = size + GAP;
    const month = this.layout() === 'month';
    const index = new Map(this.dates().map((date, i) => [date, i]));
    return this.weeks().flatMap((week, w) =>
      week.flatMap((date, d) =>
        date === null
          ? []
          : [
              {
                index: index.get(date)!,
                date,
                x: month ? d * step : YEAR_LEFT + w * step,
                y: HEAD + (month ? w * step : d * step),
                level: level(this.values().get(date), this.max()),
              },
            ],
      ),
    );
  });

  protected readonly svgWidth = computed(() =>
    this.layout() === 'month'
      ? 7 * (this.size() + GAP) - GAP
      : YEAR_LEFT + this.weeks().length * (this.size() + GAP) - GAP,
  );

  protected readonly svgHeight = computed(() => {
    const rows = this.layout() === 'month' ? this.weeks().length : 7;
    return HEAD + rows * (this.size() + GAP) - GAP;
  });

  /** Wochentage als Spaltenköpfe (Monat) bzw. Zeilenköpfe (Jahr, nur jeder zweite). */
  protected readonly weekdays = computed(() => {
    const step = this.size() + GAP;
    // 2. bis 8. Januar 2023 sind Montag bis Sonntag
    const name = (day: IsoWeekday) =>
      this.formatService.date(new Date(2023, 0, 1 + day, 12), 'weekday');
    return weekdayOrder(this.weekStart()).flatMap((day, i) =>
      this.layout() === 'month'
        ? [
            {
              key: day,
              label: name(day),
              x: i * step + this.size() / 2,
              y: HEAD - 6,
              anchor: 'middle',
            },
          ]
        : i % 2 === 0
          ? [
              {
                key: day,
                label: name(day),
                x: 0,
                y: HEAD + i * step + this.size() * 0.75,
                anchor: 'start',
              },
            ]
          : [],
    );
  });

  /** Monatsnamen über der ersten Woche jedes Monats (nur Jahresraster). */
  protected readonly months = computed(() => {
    if (this.layout() !== 'year') return [];
    const step = this.size() + GAP;
    const result: { key: string; label: string; x: number }[] = [];
    let previous = '';
    this.weeks().forEach((week, w) => {
      const first = week.find((d) => d !== null)!;
      const month = first.slice(0, 7);
      if (month !== previous && (w > 0 || first.endsWith('-01') || week.every((d) => d !== null))) {
        const label = new Intl.DateTimeFormat(this.formatService.language(), {
          month: 'short',
        }).format(localDate(first));
        result.push({ key: month, label, x: YEAR_LEFT + w * step });
      }
      previous = month;
    });
    // Zu eng stehende Monatsnamen auslassen (ein Name braucht etwa 28 px)
    return result.filter((m, i) => i === 0 || m.x - result[i - 1].x >= 28);
  });

  protected readonly readout = computed(() => {
    const index = this.active();
    const date = index === null ? undefined : this.dates()[index];
    return date ? this.dayText(date) : null;
  });

  protected readonly activeCell = computed(
    () => this.cells().find((c) => c.index === this.active()) ?? null,
  );

  protected readonly columns = computed<readonly DataColumn[]>(() => [
    { key: 'label', label: this.categoryLabel() ?? this.translate.instant('chart.day') },
    { key: 'value', label: this.translate.instant('chart.value'), numeric: true },
  ]);

  /** Tabelle: nur Tage mit Wert, sonst hätte ein Jahr 365 Zeilen. */
  protected readonly rows = computed<readonly ChartRow[]>(() =>
    this.dates()
      .filter((date) => (this.values().get(date) ?? 0) > 0)
      .map((date) => ({
        key: date,
        label: this.formatService.date(localDate(date), 'year'),
        value: this.valueText(this.values().get(date)),
      })),
  );

  protected readonly levels = [0, 1, 2, 3, 4];

  protected dayText(date: string): string {
    const value = this.values().get(date) ?? 0;
    const day = this.formatService.date(localDate(date), 'long');
    return `${day}: ${value > 0 ? this.valueText(value) : this.translate.instant('chart.noTraining')}`;
  }

  protected count(): number {
    return this.dates().length;
  }

  /** Antippen wählt das Feld unter dem Finger (nicht den nächsten Mittelpunkt einer Achse). */
  protected centers(): readonly number[] {
    return [];
  }

  /** Antippen bzw. Klick auf ein Feld: Auswahl setzen und den Tag melden. */
  protected pickAt(event: MouseEvent): void {
    const index = Number((event.target as Element | null)?.getAttribute('data-index') ?? NaN);
    const date = this.dates()[index];
    if (!Number.isInteger(index) || !date) return;
    this.active.set(index);
    this.daySelect.emit(date);
  }

  protected override onKeydown(event: KeyboardEvent): void {
    const date = this.active() === null ? undefined : this.dates()[this.active()!];
    if (event.key === 'Enter' || event.key === ' ') {
      // Auswahl aus einem früheren, längeren Zeitraum meldet keinen Tag
      if (date) {
        event.preventDefault();
        this.daySelect.emit(date);
      }
      return;
    }
    super.onKeydown(event);
  }

  protected override keyStep(key: string): number {
    const month = this.layout() === 'month';
    switch (key) {
      case 'ArrowRight':
        return month ? 1 : 7;
      case 'ArrowLeft':
        return month ? -1 : -7;
      case 'ArrowDown':
        return month ? 7 : 1;
      case 'ArrowUp':
        return month ? -7 : -1;
      default:
        return 0;
    }
  }

  /** Erster Fokus auf dem letzten Tag mit Wert, sonst dem letzten Tag. */
  protected override initialIndex(): number {
    const dates = this.dates();
    for (let i = dates.length - 1; i >= 0; i--)
      if ((this.values().get(dates[i]) ?? 0) > 0) return i;
    return dates.length - 1;
  }
}
