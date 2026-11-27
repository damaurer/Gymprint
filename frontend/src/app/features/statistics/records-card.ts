import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { map, startWith } from 'rxjs';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { FormatService } from '../../core/format/format.service';
import { type RecordResponse, StatisticsService } from '../../core/statistics/statistics.service';
import { localDate } from '../../shared/charts/chart-dates';
import { Chip } from '../../shared/ui/chip/chip';
import { type DataColumn, DataTable } from '../../shared/ui/data-table/data-table';
import { Skeleton } from '../../shared/ui/skeleton/skeleton';
import { RecordText } from '../workout/record-text';
import { StatCard } from './stat-card';

interface RecordRow {
  readonly key: string;
  readonly exercise: string;
  readonly record: string;
  readonly date: string;
}

/**
 * Bestleistungen der Statistik (#79, FA-STAT-11): alle aktuellen Bestleistungen vom Server
 * (`/api/statistics/records`), neueste zuerst, filterbar über Chips der Hauptmuskelgruppen. Als Tabelle (auf dem
 * Smartphone Karten), weil es keine Reihe zum Zeichnen gibt.
 */
@Component({
  selector: 'gp-statistics-records',
  imports: [Chip, DataTable, Skeleton, StatCard, TranslatePipe],
  template: `
    <gp-stat-card [heading]="'statistics.records.title' | translate" [statement]="statement()">
      @switch (state().status) {
        @case ('ready') {
          @if (groups().length > 1) {
            <div
              class="chips"
              role="group"
              [attr.aria-label]="'statistics.records.filter' | translate"
            >
              <button
                gpChip
                type="button"
                [selected]="group() === null"
                (click)="chosenGroup.set(null)"
              >
                {{ 'statistics.records.all' | translate }}
              </button>
              @for (item of groups(); track item) {
                <button
                  gpChip
                  type="button"
                  [selected]="group() === item"
                  (click)="chosenGroup.set(item)"
                >
                  {{ groupName(item) }}
                </button>
              }
            </div>
          }
          @if (rows().length) {
            <gp-data-table
              [caption]="'statistics.records.title' | translate"
              [columns]="columns()"
              [rows]="rows()"
              [rowKey]="rowKey"
            />
          } @else {
            <p class="muted">{{ 'statistics.records.empty' | translate }}</p>
          }
          @if (stale()) {
            <p class="muted">{{ stale() }}</p>
          }
        }
        @case ('loading') {
          <gp-skeleton class="card" />
        }
        @default {
          <p class="muted">{{ 'statistics.records.offline' | translate }}</p>
        }
      }
    </gp-stat-card>
  `,
  styles: `
    .chips {
      display: flex;
      gap: var(--gp-space-2);
      overflow-x: auto;
      scrollbar-width: none;
      padding-block: var(--gp-space-1);
    }

    .chips button {
      flex: none;
    }

    .muted {
      margin: 0;
      font: var(--gp-text-body-s);
      color: var(--gp-color-text-muted);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StatisticsRecordsCard {
  private readonly statistics = inject(StatisticsService);
  private readonly library = inject(ExerciseLibraryService);
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);
  private readonly text = inject(RecordText);
  private readonly lang = toSignal(
    this.translate.onLangChange.pipe(
      map((event) => event.lang),
      startWith(this.translate.getCurrentLang()),
    ),
  );

  /** Gewählte Hauptmuskelgruppe oder alle. */
  protected readonly chosenGroup = signal<string | null>(null);

  protected readonly state = this.statistics.query<readonly RecordResponse[]>(() => ({
    key: 'statistics:records',
    url: '/api/statistics/records',
  }));

  private readonly records = computed(() => {
    const state = this.state();
    if (state.status !== 'ready') return [];
    return [...state.value].sort(
      (a, b) => b.achievedAt.localeCompare(a.achievedAt) || a.kind.localeCompare(b.kind),
    );
  });

  protected readonly groups = computed(() =>
    [
      ...new Set(
        this.records().flatMap((record) => (record.muscleGroup ? [record.muscleGroup] : [])),
      ),
    ].sort((a, b) => this.groupName(a).localeCompare(this.groupName(b))),
  );

  /** Wirksamer Filter: eine Gruppe, die nach dem Neuladen fehlt (oder deren Chips verschwinden), filtert nicht mehr. */
  protected readonly group = computed(() => {
    const group = this.chosenGroup();
    return group !== null && this.groups().length > 1 && this.groups().includes(group)
      ? group
      : null;
  });

  private readonly names = computed(() => {
    const lang = this.lang();
    return new Map(
      (this.library.exercises() ?? []).map((e) => [e.id, lang === 'en' ? e.nameEn : e.nameDe]),
    );
  });

  protected readonly columns = computed<readonly DataColumn[]>(() => {
    this.lang();
    return [
      { key: 'exercise', label: this.translate.instant('statistics.records.exercise') },
      { key: 'record', label: this.translate.instant('statistics.records.record') },
      { key: 'date', label: this.translate.instant('statistics.records.date'), numeric: true },
    ];
  });

  protected readonly rows = computed<readonly RecordRow[]>(() => {
    this.lang();
    const group = this.group();
    return this.records()
      .filter((record) => group === null || record.muscleGroup === group)
      .map((record) => ({
        key: `${record.exerciseId}:${record.trackingType}:${record.kind}:${record.reps ?? ''}`,
        exercise: this.names().get(record.exerciseId) ?? '–',
        record: this.text.describe({
          kind: record.kind,
          value: Number(record.value),
          ...(record.reps ? { reps: record.reps } : {}),
        }),
        date: this.format.date(localDate(record.date), 'short'),
      }));
  });

  protected readonly statement = computed(() => {
    this.lang();
    const records = this.records();
    if (this.state().status !== 'ready') return null;
    const latest = records[0];
    return latest
      ? this.translate.instant('statistics.records.statementLatest', {
          count: records.length,
          date: this.format.date(localDate(latest.date), 'short'),
        })
      : this.translate.instant('statistics.records.statement', { count: 0 });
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

  protected readonly rowKey = (row: RecordRow) => row.key;

  protected groupName(group: string): string {
    return this.translate.instant(`exercises.value.muscleGroup.${group}`);
  }
}
