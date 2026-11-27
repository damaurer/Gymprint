import { ChangeDetectionStrategy, Component, computed, inject, input, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { map, startWith } from 'rxjs';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { FormatService } from '../../core/format/format.service';
import { kgToUnit } from '../../core/format/weight';
import { SessionHistory } from '../../core/history/session-history';
import type { StatisticsPeriod } from '../../core/statistics/statistics';
import { type ProgressResponse, StatisticsService } from '../../core/statistics/statistics.service';
import type { RecordKind } from '../../core/workout/metrics';
import type { ChartEvent, ChartFormat, ChartSeries } from '../../shared/charts/chart';
import { localDate, monthTicks } from '../../shared/charts/chart-dates';
import { ChartLine } from '../../shared/charts/chart-line';
import { Chip } from '../../shared/ui/chip/chip';
import { Field, Input } from '../../shared/ui/form/field';
import { type SegmentOption, Segmented } from '../../shared/ui/form/segmented';
import { Skeleton } from '../../shared/ui/skeleton/skeleton';
import {
  type ProgressLine,
  availableKinds,
  bestValue,
  progressLine,
  trackingTypeOf,
  trainedExercises,
} from './progress';

/** Ab so vielen Punkten beschriftet die Achse Monate statt jedes Training. */
const MONTH_TICKS_FROM = 8;

/** So viele zuletzt trainierte Übungen stehen ohne Suche in der Auswahl. */
const RECENT_CHOICES = 8;

/** Darstellung eines Werts je Kennzahl: Umrechnung für das Diagramm, Format und Einheit. */
interface KindDisplay {
  readonly convert: (value: number) => number;
  readonly format: ChartFormat;
  readonly unit: string | null;
}

/**
 * Fortschritt je Übung (#79, FA-STAT-07, FA-HIST-04): Liniendiagramm mit einem Punkt je Training, Bestleistungen
 * hervorgehoben, Kennzahl passend zur Erfassungsart (Umschalter, wo es zwei gibt), Programmwechsel als senkrechte
 * Linie (sobald es Programme gibt, #106). `full` (Statistik) mit Übungsauswahl über Suche und zuletzt trainierte
 * Übungen, ab Desktop als Seitenspalte; `compact` für `UebungDetail` und die Spalte „Fortschritt“ der Historie.
 */
@Component({
  selector: 'gp-exercise-progress',
  imports: [ChartLine, Chip, Field, Input, Segmented, Skeleton, TranslatePipe],
  template: `
    <div class="layout">
      @if (mode() === 'full') {
        <div class="picker">
          <gp-field [label]="'statistics.progress.search' | translate">
            <input
              gpInput
              type="search"
              autocomplete="off"
              [value]="search()"
              (input)="search.set($any($event.target).value)"
            />
          </gp-field>
          @if (choices().length) {
            <div
              class="choices"
              role="group"
              [attr.aria-label]="
                (search().trim() ? 'statistics.progress.matches' : 'statistics.progress.recent')
                  | translate
              "
            >
              @for (choice of choices(); track choice.exerciseId) {
                <button
                  gpChip
                  type="button"
                  [selected]="choice.exerciseId === selectedId()"
                  (click)="chosen.set(choice.exerciseId)"
                >
                  {{ choice.name }}
                </button>
              }
            </div>
          } @else if (trained() !== undefined) {
            <p class="muted">
              {{
                (trained()!.length
                  ? 'statistics.progress.noMatch'
                  : 'statistics.progress.noExercises'
                ) | translate
              }}
            </p>
          }
        </div>
      }

      <div class="chart" [attr.aria-busy]="state().status === 'loading'">
        @if (mode() === 'full' && selectedName()) {
          <p class="name">{{ selectedName() }}</p>
        }
        @switch (state().status) {
          @case ('loading') {
            @if (selectedId()) {
              <gp-skeleton class="card" />
            }
          }
          @case ('unavailable') {
            <p class="muted" data-testid="progress-offline">
              {{ 'statistics.progress.offline' | translate }}
            </p>
          }
          @case ('missing') {
            <p class="muted">{{ 'statistics.progress.empty' | translate }}</p>
          }
          @case ('ready') {
            @if (line(); as line) {
              @if (kindOptions().length > 1) {
                <gp-segmented
                  [label]="'statistics.progress.metric' | translate"
                  [options]="kindOptions()"
                  [value]="kind()"
                  (valueChange)="chosenKind.set($any($event))"
                />
              }
              <p class="statement">{{ statement() }}</p>
              @if (mode() === 'compact') {
                <dl class="facts">
                  <div>
                    <dt>{{ 'statistics.progress.last' | translate }}</dt>
                    <dd class="gp-num">{{ lastText() }}</dd>
                  </div>
                  <div>
                    <dt>{{ 'statistics.progress.best' | translate }}</dt>
                    <dd class="gp-num">{{ bestText() }}</dd>
                  </div>
                </dl>
              }
              <gp-chart-line
                [label]="chartLabel()"
                [summary]="summary()"
                [categoryLabel]="'statistics.progress.date' | translate"
                [unit]="display().unit"
                [format]="display().format"
                [highlightLabel]="'statistics.progress.record' | translate"
                [eventLabel]="'statistics.progress.programChange' | translate"
                [labels]="labels()"
                [ticks]="ticks()"
                [series]="series()"
                [events]="events()"
                [height]="mode() === 'compact' ? 120 : 180"
              />
              @if (stale()) {
                <p class="muted asof">{{ stale() }}</p>
              }
            } @else {
              <p class="muted">{{ 'statistics.progress.empty' | translate }}</p>
            }
          }
        }
      </div>
    </div>
  `,
  styles: `
    @use 'breakpoints' as bp;

    :host {
      display: block;
      min-width: 0;
    }

    .layout,
    .picker,
    .chart {
      display: grid;
      gap: var(--gp-space-3);
      min-width: 0;
    }

    .choices {
      display: flex;
      gap: var(--gp-space-2);
      overflow-x: auto;
      scrollbar-width: none;
      padding-block: var(--gp-space-1);
    }

    .choices button {
      flex: none;
    }

    .name {
      margin: 0;
      font: var(--gp-text-title-m);
      color: var(--gp-color-text-strong);
    }

    .statement {
      margin: 0;
      font: var(--gp-text-body);
      color: var(--gp-color-text-secondary);
    }

    .muted {
      margin: 0;
      font: var(--gp-text-body-s);
      color: var(--gp-color-text-muted);
    }

    .facts {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: var(--gp-space-3);
      margin: 0;
    }

    dt {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }

    dd {
      margin: 0;
      font: var(--gp-text-body);
      font-weight: 600;
      color: var(--gp-color-text-strong);
    }

    @include bp.from(bp.$xlarge) {
      :host(.full) .layout {
        grid-template-columns: minmax(12rem, 16rem) minmax(0, 1fr);
        align-items: start;
      }

      :host(.full) .choices {
        flex-direction: column;
        align-items: stretch;
        overflow: visible;
      }
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '[class.full]': "mode() === 'full'" },
})
export class ExerciseProgress {
  /** Übung des Verlaufs; in `full` die Vorauswahl (ohne Angabe die zuletzt trainierte). */
  readonly exerciseId = input<string | null>(null);
  readonly period = input<StatisticsPeriod>('1y');
  readonly mode = input<'compact' | 'full'>('compact');

  private readonly statistics = inject(StatisticsService);
  private readonly library = inject(ExerciseLibraryService);
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);
  private readonly records = inject(SessionHistory).records();
  private readonly lang = toSignal(
    this.translate.onLangChange.pipe(
      map((event) => event.lang),
      startWith(this.translate.getCurrentLang()),
    ),
  );

  protected readonly search = signal('');
  protected readonly chosen = signal<string | null>(null);
  protected readonly chosenKind = signal<RecordKind | null>(null);

  /** Trainierte Übungen aus den lokalen Einheiten (nur `full`); `undefined`, bis gelesen. */
  protected readonly trained = computed(() => {
    if (this.mode() !== 'full') return [];
    const records = this.records();
    return records === undefined ? undefined : trainedExercises(records);
  });

  private readonly names = computed(() => {
    const lang = this.lang();
    const library = this.library.exercises() ?? [];
    return new Map(library.map((e) => [e.id, lang === 'en' ? e.nameEn : e.nameDe]));
  });

  protected readonly choices = computed(() => {
    const trained = (this.trained() ?? []).map((e) => ({
      ...e,
      name: this.names().get(e.exerciseId) ?? e.name,
    }));
    const query = this.search().trim().toLocaleLowerCase();
    if (!query) return trained.slice(0, RECENT_CHOICES);
    return trained.filter((e) => e.name.toLocaleLowerCase().includes(query));
  });

  protected readonly selectedId = computed(
    () =>
      this.chosen() ??
      this.exerciseId() ??
      (this.mode() === 'full' ? (this.trained()?.[0]?.exerciseId ?? null) : null),
  );

  protected readonly selectedName = computed(() => {
    const id = this.selectedId();
    if (!id) return null;
    return this.names().get(id) ?? this.trained()?.find((e) => e.exerciseId === id)?.name ?? null;
  });

  protected readonly state = this.statistics.query<ProgressResponse>(() => {
    const id = this.selectedId();
    const period = this.period();
    return id
      ? {
          key: `statistics:progress:${id}:${period}`,
          url: `/api/statistics/exercises/${encodeURIComponent(id)}`,
          params: { period },
        }
      : null;
  });

  private readonly response = computed(() => {
    const state = this.state();
    return state.status === 'ready' ? state.value : null;
  });

  private readonly trackingType = computed(() => trackingTypeOf(this.response()?.trackingTypes[0]));

  private readonly kinds = computed(() => {
    const response = this.response();
    return response ? availableKinds(response, this.trackingType()) : [];
  });

  protected readonly kind = computed<RecordKind | null>(() => {
    const kinds = this.kinds();
    const chosen = this.chosenKind();
    return chosen && kinds.includes(chosen) ? chosen : (kinds[0] ?? null);
  });

  protected readonly kindOptions = computed<readonly SegmentOption[]>(() => {
    this.lang();
    return this.kinds().map((kind) => ({
      value: kind,
      label: this.translate.instant(`workout.record.kind.${kind}`),
    }));
  });

  protected readonly line = computed<ProgressLine | null>(() => {
    const response = this.response();
    const kind = this.kind();
    if (!response || !kind) return null;
    const line = progressLine(response, this.trackingType(), kind);
    return line.points.length ? line : null;
  });

  protected readonly display = computed<KindDisplay>(() => {
    this.lang();
    const unit = this.format.weightUnit();
    switch (this.kind()) {
      case 'heaviest_weight':
      case 'estimated_max':
      case 'least_assistance':
        return {
          convert: (kg) => kgToUnit(kg, unit),
          format: (v) => this.format.number(v, 1),
          unit,
        };
      case 'longest_hold':
        return { convert: (s) => s, format: (s) => this.format.duration(s), unit: null };
      case 'fastest_pace':
        return {
          convert: (s) => s,
          format: (s) => this.format.duration(s),
          unit: this.translate.instant('statistics.unit.perKm'),
        };
      case 'longest_distance':
        return { convert: (m) => m, format: (m) => this.format.distance(m), unit: null };
      case 'most_reps':
        return {
          convert: (n) => n,
          format: (n) => this.format.number(n),
          unit: this.translate.instant('statistics.unit.reps'),
        };
      default:
        return {
          convert: (n) => n,
          format: (n) => this.format.number(n),
          unit: this.translate.instant('statistics.unit.rounds'),
        };
    }
  });

  protected readonly labels = computed(() =>
    (this.line()?.points ?? []).map((point) => this.dateText(point.date)),
  );

  protected readonly ticks = computed(() => {
    const points = this.line()?.points ?? [];
    if (points.length < MONTH_TICKS_FROM) return null;
    return monthTicks(
      points.map((point) => point.date),
      (day) => this.format.date(localDate(day), 'month').split(' ')[0]!.slice(0, 3),
    );
  });

  protected readonly series = computed<readonly ChartSeries[]>(() => {
    const line = this.line();
    if (!line) return [];
    return [
      {
        key: line.kind,
        label: this.translate.instant(`workout.record.kind.${line.kind}`),
        values: line.values.map(this.display().convert),
        highlights: line.highlights,
      },
    ];
  });

  /** Programmwechsel als senkrechte Linie am ersten Training ab dem Wechsel (#106 liefert sie). */
  protected readonly events = computed<readonly ChartEvent[]>(() => {
    const points = this.line()?.points ?? [];
    const markers = this.response()?.markers ?? [];
    return markers.flatMap((marker) => {
      const index = points.findIndex((point) => point.date >= marker.date);
      return index < 0 ? [] : [{ index, label: marker.label }];
    });
  });

  protected readonly chartLabel = computed(() => {
    this.lang();
    const name = this.selectedName();
    const title = this.translate.instant('statistics.progress.title');
    return name ? `${title} · ${name}` : title;
  });

  protected readonly lastText = computed(() => this.valueText(this.line()?.values.at(-1)));
  protected readonly bestText = computed(() => {
    const line = this.line();
    return this.valueText(line ? bestValue(line) : null);
  });

  /** Kernaussage aus derselben Reihe wie das Diagramm: Veränderung vom ersten zum letzten Training. */
  protected readonly statement = computed(() => {
    this.lang();
    const line = this.line();
    if (!line) return '';
    const kind = this.translate.instant(`workout.record.kind.${line.kind}`);
    const first = line.points[0]!;
    const values = line.values.map(this.display().convert);
    if (line.points.length === 1) {
      return this.translate.instant('statistics.progress.statementSingle', {
        kind,
        value: this.withUnit(values[0]!),
        date: this.dateText(first.date),
      });
    }
    const delta = values.at(-1)! - values[0]!;
    const sign = delta > 0 ? '+' : delta < 0 ? '−' : '±';
    return this.translate.instant('statistics.progress.statement', {
      kind,
      delta: sign + this.withUnit(Math.abs(delta)),
      date: this.dateText(first.date),
    });
  });

  protected readonly summary = computed(() => {
    this.lang();
    const line = this.line();
    if (!line) return '';
    return this.translate.instant('statistics.progress.summary', {
      count: line.points.length,
      records: line.highlights.length,
      best: this.bestText(),
    });
  });

  /** „Stand vom …“, wenn der Verlauf aus dem Cache stammt und nicht neu geladen werden konnte. */
  protected readonly stale = computed(() => {
    this.lang();
    const state = this.state();
    return state.status === 'ready' && state.stale
      ? this.translate.instant('statistics.asOf', {
          date: this.format.date(state.fetchedAt, 'year'),
        })
      : '';
  });

  private valueText(value: number | null | undefined): string {
    if (value === null || value === undefined) return '–';
    return this.withUnit(this.display().convert(value));
  }

  private withUnit(value: number): string {
    const display = this.display();
    const text = display.format(value);
    return display.unit ? `${text} ${display.unit}` : text;
  }

  private dateText(day: string): string {
    return this.format.date(localDate(day), 'short');
  }
}
