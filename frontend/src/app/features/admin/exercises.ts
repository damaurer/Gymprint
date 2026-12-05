import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { type LibraryExercise } from '../../core/exercises/exercise-library';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { ExerciseSearchIndex } from '../../core/exercises/exercise-search';
import { DatePipe, NumberPipe } from '../../core/format/format.pipes';
import { errorKeyOf } from '../../core/invitations/invitation';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { DataCell, DataTable } from '../../shared/ui/data-table/data-table';
import { Field, Input } from '../../shared/ui/form/field';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { OriginBadge } from '../exercises/origin-badge';
import { AdminApi, ExerciseImport, ImportCounts } from './admin-api';
import { AdminPage } from './admin-page';
import { ExerciseEditData, ExerciseEditResult, ExerciseEditSheet } from './exercise-edit-sheet';

type StatusFilter = 'all' | 'active' | 'inactive';
type ExerciseState = 'active' | 'inactive' | 'merged' | 'rejected';

interface ExerciseRow {
  readonly exercise: LibraryExercise;
  readonly name: string;
  readonly origin: string;
  readonly state: ExerciseState;
}

interface ImportRow {
  readonly entry: ExerciseImport;
  readonly dataVersion: string;
  readonly status: string;
  readonly at: string;
  readonly counts: string;
}

/** Höchstens so viele Zeilen in der Tabelle; die Suche grenzt ein. */
const MAX_ROWS = 50;

/** Arten der Vorschau in Anzeigereihenfolge. */
const COUNT_KEYS: readonly (keyof ImportCounts)[] = [
  'created',
  'updated',
  'deactivated',
  'kept',
  'descriptions',
  'conflicts',
  'unchanged',
];

function stateOf(exercise: LibraryExercise): ExerciseState {
  if (exercise.reviewStatus === 'merged') return 'merged';
  if (exercise.reviewStatus === 'rejected') return 'rejected';
  return exercise.active ? 'active' : 'inactive';
}

/**
 * Übungsbibliothek in der Administration (#57, Benutzerhandbuch 12.6): Übungen für alle anlegen, ändern,
 * deaktivieren und wieder aktivieren (nie löschen), Import einer neuen Fassung der Übungsdatei mit Vorschau (neu,
 * geändert, deaktiviert, von der Administration geändert) und Protokoll der Imports. Die Liste kommt aus dem Spiegel
 * der Bibliothek, der auch deaktivierte und zusammengeführte Übungen enthält; Änderungen gehen nur online.
 */
@Component({
  selector: 'gp-admin-exercises',
  imports: [
    AdminPage,
    Button,
    Card,
    DataCell,
    DataTable,
    DatePipe,
    Field,
    Input,
    NumberPipe,
    OriginBadge,
    TranslatePipe,
  ],
  template: `
    <gp-admin-page
      [title]="'admin.exercises.title' | translate"
      [description]="'admin.exercises.description' | translate"
    >
      <button gpButton type="button" gpAdminActions [disabled]="busy()" (click)="create()">
        {{ 'admin.exercises.new' | translate }}
      </button>

      <div class="filters">
        <gp-field [label]="'admin.exercises.search' | translate">
          <input
            gpInput
            type="search"
            autocomplete="off"
            data-testid="admin-exercise-search"
            [value]="query()"
            (input)="query.set($any($event.target).value)"
          />
        </gp-field>
        <gp-field [label]="'admin.exercises.status' | translate">
          <select gpInput (change)="status.set($any($event.target).value)">
            @for (option of statuses; track option) {
              <option [value]="option" [selected]="status() === option">
                {{ 'admin.exercises.statuses.' + option | translate }}
              </option>
            }
          </select>
        </gp-field>
      </div>

      @if (library.exercises() === null) {
        <p class="hint" role="status">{{ 'exercises.library.loading' | translate }}</p>
      } @else {
        <p class="hint" role="status">
          {{ 'admin.exercises.count' | translate: { shown: rows().length, total: total() } }}
        </p>
        <gp-data-table
          [caption]="'admin.exercises.list' | translate"
          [columns]="[
            { key: 'name', label: 'admin.exercises.name' | translate },
            { key: 'origin', label: 'admin.exercises.origin' | translate },
            { key: 'state', label: 'admin.exercises.state' | translate },
          ]"
          [rows]="rows()"
          [rowKey]="key"
          selectable
          [selectedKey]="selectedId()"
          (rowSelect)="selectedId.set($event.exercise.id)"
        >
          <ng-template gpCell="origin" let-row>
            <gp-origin-badge [exercise]="row.exercise" />
          </ng-template>
          <ng-template gpCell="state" let-row>
            {{ 'admin.exercises.states.' + row.state | translate }}
          </ng-template>
        </gp-data-table>
      }

      @if (selected(); as exercise) {
        <gp-card class="detail" data-testid="admin-exercise-detail">
          <h3 class="detail-title">{{ name(exercise) }}</h3>
          <gp-origin-badge [exercise]="exercise" />
          <p class="hint">{{ 'admin.exercises.states.' + state(exercise) | translate }}</p>
          @if (state(exercise) === 'active' || state(exercise) === 'inactive') {
            <div class="buttons">
              <button
                gpButton="secondary"
                type="button"
                [disabled]="busy()"
                (click)="change(exercise)"
              >
                {{ 'admin.exercises.change' | translate }}
              </button>
              <button
                gpButton="secondary"
                type="button"
                [disabled]="busy()"
                (click)="setActive(exercise, !exercise.active)"
              >
                {{
                  (exercise.active ? 'admin.exercises.deactivate' : 'admin.exercises.activate')
                    | translate
                }}
              </button>
            </div>
          }
        </gp-card>
      }

      <gp-card class="detail" data-testid="admin-exercise-import">
        <h3 class="detail-title">{{ 'admin.exercises.import.title' | translate }}</h3>
        <p class="hint">{{ 'admin.exercises.import.description' | translate }}</p>
        <gp-field [label]="'admin.exercises.import.file' | translate">
          <input
            gpInput
            type="file"
            accept="application/json,.json"
            data-testid="admin-exercise-file"
            [disabled]="busy()"
            (change)="upload($any($event.target))"
          />
        </gp-field>
        @if (preview(); as current) {
          <section class="preview" aria-labelledby="import-preview" data-testid="import-preview">
            <h4 id="import-preview" class="label">
              {{ 'admin.exercises.import.preview' | translate: { version: current.dataVersion } }}
            </h4>
            @if (current.olderThanCurrent) {
              <p class="error" role="alert">
                {{
                  'admin.exercises.import.older'
                    | translate: { current: current.currentDataVersion }
                }}
              </p>
            }
            <dl class="counts">
              @for (kind of countKeys; track kind) {
                <div class="count">
                  <dt>{{ 'admin.exercises.import.counts.' + kind | translate }}</dt>
                  <dd>{{ current.preview[kind] | gpNumber }}</dd>
                </div>
              }
            </dl>
            @if (current.samples; as samples) {
              @for (kind of sampleKeys; track kind) {
                @if (samples[kind].length > 0) {
                  <details class="samples">
                    <summary>
                      {{ 'admin.exercises.import.counts.' + kind | translate }}:
                      {{ 'admin.exercises.import.examples' | translate }}
                    </summary>
                    <ul>
                      @for (sample of samples[kind]; track sample.slug) {
                        <li>
                          {{ lang() === 'de' ? sample.nameDe : sample.nameEn }} ({{ sample.slug }})
                        </li>
                      }
                    </ul>
                  </details>
                }
              }
            }
            <div class="buttons">
              <button
                gpButton
                type="button"
                data-testid="import-execute"
                [disabled]="busy()"
                (click)="execute(current)"
              >
                {{ 'admin.exercises.import.execute' | translate }}
              </button>
              <button
                gpButton="secondary"
                type="button"
                [disabled]="busy()"
                (click)="discard(current)"
              >
                {{ 'admin.exercises.import.discard' | translate }}
              </button>
            </div>
          </section>
        }
      </gp-card>

      <gp-data-table
        [caption]="'admin.exercises.import.log' | translate"
        [columns]="[
          { key: 'dataVersion', label: 'admin.exercises.import.version' | translate },
          { key: 'status', label: 'admin.exercises.import.status' | translate },
          { key: 'at', label: 'admin.exercises.import.at' | translate },
          { key: 'counts', label: 'admin.exercises.import.result' | translate },
        ]"
        [rows]="importRows()"
        [rowKey]="importKey"
      >
        <ng-template gpCell="at" let-row>{{ row.at | gpDate: 'year' }}</ng-template>
      </gp-data-table>
      @if (importsLoaded() && importRows().length === 0) {
        <p class="hint">{{ 'admin.exercises.import.empty' | translate }}</p>
      }
    </gp-admin-page>
  `,
  styleUrl: './admin-common.scss',
  styles: `
    .filters {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-3);
    }

    .detail {
      display: grid;
      justify-items: start;
      gap: var(--gp-space-3);
    }

    .buttons {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }

    .preview {
      display: grid;
      gap: var(--gp-space-3);
      width: 100%;
    }

    .label {
      font: var(--gp-text-title-s);
    }

    .counts {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-4);
      margin: 0;
    }

    .count dt {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .count dd {
      margin: 0;
      font: var(--gp-text-title-m);
    }

    .samples ul {
      margin: var(--gp-space-2) 0 0;
      padding-left: var(--gp-space-5);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AdminExercises {
  private readonly api = inject(AdminApi);
  protected readonly library = inject(ExerciseLibraryService);
  private readonly sheets = inject(SheetService);
  private readonly confirm = inject(ConfirmService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);
  protected readonly lang = inject(PreferencesService).language;

  protected readonly statuses: readonly StatusFilter[] = ['all', 'active', 'inactive'];
  protected readonly countKeys = COUNT_KEYS;
  protected readonly sampleKeys = [
    'created',
    'updated',
    'deactivated',
    'kept',
    'descriptions',
    'conflicts',
  ] as const;
  protected readonly query = signal('');
  protected readonly status = signal<StatusFilter>('all');
  protected readonly selectedId = signal<string | null>(null);
  protected readonly busy = signal(false);
  protected readonly preview = signal<ExerciseImport | null>(null);
  protected readonly imports = signal<ExerciseImport[]>([]);
  protected readonly importsLoaded = signal(false);
  protected readonly key = (row: ExerciseRow) => row.exercise.id;
  protected readonly importKey = (row: ImportRow) => row.entry.id;
  protected readonly state = stateOf;

  /** Übungen für alle aus dem Spiegel, auch deaktivierte und zusammengeführte. */
  private readonly all = computed(() =>
    (this.library.exercises() ?? []).filter((exercise) => exercise.visibility === 'public'),
  );
  private readonly index = computed(() => new ExerciseSearchIndex(this.all()));

  private readonly matches = computed(() => {
    const status = this.status();
    return this.index().search(this.query(), {
      lang: this.lang(),
      filter: (exercise) =>
        status === 'all' ||
        (status === 'active' ? stateOf(exercise) === 'active' : stateOf(exercise) !== 'active'),
    });
  });

  protected readonly total = computed(() => this.matches().length);

  protected readonly rows = computed<ExerciseRow[]>(() =>
    this.matches()
      .slice(0, MAX_ROWS)
      .map((exercise) => ({
        exercise,
        name: this.name(exercise),
        origin: exercise.origin,
        state: stateOf(exercise),
      })),
  );

  protected readonly selected = computed(
    () => this.all().find((exercise) => exercise.id === this.selectedId()) ?? null,
  );

  protected readonly importRows = computed<ImportRow[]>(() =>
    this.imports().map((entry) => {
      const counts = entry.result ?? entry.preview;
      return {
        entry,
        dataVersion: entry.dataVersion,
        status: this.translate.instant(`admin.exercises.import.statuses.${entry.status}`) as string,
        at: entry.executedAt ?? entry.previewedAt,
        counts: this.translate.instant('admin.exercises.import.summary', counts) as string,
      };
    }),
  );

  constructor() {
    void this.loadImports();
  }

  protected name(exercise: Pick<LibraryExercise, 'nameDe' | 'nameEn'>): string {
    return this.lang() === 'de' ? exercise.nameDe : exercise.nameEn;
  }

  protected async create(): Promise<void> {
    const result = await this.sheets.open<ExerciseEditResult, ExerciseEditData>(ExerciseEditSheet, {
      label: this.translate.instant('admin.exercises.edit.create') as string,
      data: { mode: 'create' },
    }).result;
    if (!result) return;
    await this.run(async () => {
      const created = await this.api.createExercise(result.fields);
      this.selectedId.set(created.exercise.id);
      this.toast('admin.exercises.created');
    });
  }

  protected async change(exercise: LibraryExercise): Promise<void> {
    const result = await this.sheets.open<ExerciseEditResult, ExerciseEditData>(ExerciseEditSheet, {
      label: this.translate.instant('admin.exercises.edit.change') as string,
      data: { mode: 'change', exercise },
    }).result;
    if (!result) return;
    await this.run(async () => {
      const current = await this.api.adminExercise(exercise.id);
      await this.api.changeExercise(current, result.fields);
      this.toast('admin.exercises.changed');
    });
  }

  protected async setActive(exercise: LibraryExercise, active: boolean): Promise<void> {
    if (!active) {
      const ok = await this.confirm.confirm({
        title: this.translate.instant('admin.exercises.deactivateTitle') as string,
        message: this.translate.instant('admin.exercises.deactivateMessage', {
          name: this.name(exercise),
        }) as string,
        confirmLabel: this.translate.instant('admin.exercises.deactivate') as string,
      });
      if (!ok) return;
    }
    await this.run(async () => {
      const current = await this.api.adminExercise(exercise.id);
      await this.api.setExerciseActive(current, active);
      this.toast(active ? 'admin.exercises.activated' : 'admin.exercises.deactivated');
    });
  }

  protected async upload(input: HTMLInputElement): Promise<void> {
    const file = input.files?.[0];
    if (!file) return;
    await this.run(async () => {
      this.preview.set(await this.api.previewImport(await file.text()));
    }, false);
    input.value = '';
  }

  protected async execute(current: ExerciseImport): Promise<void> {
    const ok = await this.confirm.confirm({
      title: this.translate.instant('admin.exercises.import.confirmTitle') as string,
      message: this.translate.instant('admin.exercises.import.confirm', {
        version: current.dataVersion,
        ...current.preview,
      }) as string,
      confirmLabel: this.translate.instant('admin.exercises.import.execute') as string,
    });
    if (!ok) return;
    await this.run(async () => {
      await this.api.executeImport(current.id);
      this.preview.set(null);
      this.toast('admin.exercises.import.done');
    });
  }

  protected async discard(current: ExerciseImport): Promise<void> {
    await this.run(async () => {
      await this.api.discardImport(current.id);
      this.preview.set(null);
    }, false);
  }

  private async loadImports(): Promise<void> {
    try {
      this.imports.set(await this.api.imports());
    } catch {
      // Die Liste ist nur ein Protokoll; Fehler zeigt die nächste Aktion
    } finally {
      this.importsLoaded.set(true);
    }
  }

  /** Nach Änderungen den Spiegel abgleichen, damit Liste und Detail den neuen Stand zeigen. */
  private async run(action: () => Promise<void>, refresh = true): Promise<void> {
    this.busy.set(true);
    try {
      await action();
    } catch (error) {
      this.toast(errorKeyOf(error, 'admin.exercises.failed'));
    } finally {
      if (refresh) await this.library.refresh({ force: true });
      await this.loadImports();
      this.busy.set(false);
    }
  }

  private toast(key: string): void {
    this.toasts.show(this.translate.instant(key) as string);
  }
}
