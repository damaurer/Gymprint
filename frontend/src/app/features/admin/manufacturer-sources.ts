import { NgTemplateOutlet } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { isListed } from '../../core/exercises/exercise-library';
import { normalizeSearchText } from '../../core/exercises/exercise-search';
import { FormatService } from '../../core/format/format.service';
import { errorKeyOf } from '../../core/invitations/invitation';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { DataCell, DataTable } from '../../shared/ui/data-table/data-table';
import { Field, Input } from '../../shared/ui/form/field';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { AdminOverviewStore } from './admin-overview.store';
import { AdminPage } from './admin-page';
import { DeviceCatalogApi, type Manufacturer } from './device-catalog-api';
import {
  type ManufacturerSource,
  ManufacturerSourcesApi,
  SOURCE_COLUMNS,
  type SourceColumn,
  type SourceInput,
  type SourceReview,
  type SyncRun,
} from './manufacturer-sources-api';

/** Höchstens so viele Übungen als Treffer beim Zuordnen. */
const EXERCISE_MATCHES = 6;

/**
 * Spaltenzuordnung als Text, eine Zeile je Spalte: `model_name = Bezeichnung`. Leere Zeilen und unbekannte Spalten
 * fallen weg; der Server prüft erneut.
 */
export function parseColumnMapping(text: string): Partial<Record<SourceColumn, string>> {
  const mapping: Partial<Record<SourceColumn, string>> = {};
  for (const line of text.split('\n')) {
    const index = line.indexOf('=');
    if (index < 0) continue;
    const key = line.slice(0, index).trim() as SourceColumn;
    const value = line.slice(index + 1).trim();
    if ((SOURCE_COLUMNS as readonly string[]).includes(key) && value) mapping[key] = value;
  }
  return mapping;
}

export function formatColumnMapping(
  mapping: Readonly<Partial<Record<SourceColumn, string>>>,
): string {
  return SOURCE_COLUMNS.filter((column) => mapping[column])
    .map((column) => `${column} = ${mapping[column]}`)
    .join('\n');
}

/**
 * Herstellerquellen (#133, FA-HERST-02 bis FA-HERST-05, ADR 0105): Prüfpunkte der Abfrage entscheiden (unsichere
 * Übungen, Dubletten von Mitgliederdatensätzen), Quellen anlegen, Datei mit Stand hochladen (Probelauf mit Vorschau),
 * aktivieren, pausieren, „Jetzt abfragen“ und die Läufe mit Zählern sehen. Unbekannte Gerätetypen stehen bei den
 * Vorschlägen unter „Gerätetypen“. Alles nur online.
 */
@Component({
  selector: 'gp-admin-manufacturer-sources',
  imports: [
    AdminPage,
    Button,
    Card,
    DataCell,
    DataTable,
    Field,
    Input,
    NgTemplateOutlet,
    TranslatePipe,
  ],
  template: `
    <gp-admin-page
      [title]="'admin.sources.title' | translate"
      [description]="'admin.sources.description' | translate"
    >
      @if (failed()) {
        <p class="error" role="alert">{{ 'admin.loadFailed' | translate }}</p>
      }

      <section class="section" aria-labelledby="source-reviews">
        <h3 id="source-reviews" class="section-title">
          {{ 'admin.sources.reviews' | translate }}
        </h3>
        <p class="hint">{{ 'admin.sources.reviewsHint' | translate }}</p>
        @for (item of reviews(); track item.id) {
          <gp-card class="detail" [attr.data-testid]="'source-review-' + item.id">
            <h4 class="detail-title">{{ 'admin.sources.kind.' + item.kind | translate }}</h4>
            @if (item.kind === 'uncertain-exercise') {
              <p>
                {{
                  'admin.sources.exerciseText'
                    | translate: { model: item.modelName, text: item.detailText }
                }}
              </p>
              <gp-field [label]="'admin.sources.chooseExercise' | translate">
                <input
                  gpInput
                  type="search"
                  autocomplete="off"
                  [attr.data-testid]="'review-exercise-' + item.id"
                  [value]="queryOf(item)"
                  (input)="setQuery(item, $any($event.target).value)"
                />
              </gp-field>
              <ul class="matches">
                @for (exercise of matchesOf(item); track exercise.id) {
                  <li>
                    <span>{{ exercise.name }}</span>
                    <button
                      gpButton="secondary"
                      type="button"
                      [disabled]="busy()"
                      (click)="approve(item, exercise.id)"
                    >
                      {{ 'admin.sources.assign' | translate }}
                    </button>
                  </li>
                }
              </ul>
            } @else {
              <p>
                {{
                  'admin.sources.duplicateText'
                    | translate
                      : {
                          member: item.modelName,
                          model: item.suggestedModelName ?? '–',
                          gyms: item.gyms,
                        }
                }}
              </p>
              <div class="buttons">
                <button gpButton type="button" [disabled]="busy()" (click)="approve(item, null)">
                  {{ 'admin.sources.merge' | translate }}
                </button>
              </div>
            }
            <div class="buttons">
              <button
                gpButton="secondary"
                type="button"
                [disabled]="busy()"
                (click)="dismiss(item)"
              >
                {{ 'admin.deviceCatalog.dismiss' | translate }}
              </button>
            </div>
          </gp-card>
        } @empty {
          @if (loaded()) {
            <p class="hint" role="status">{{ 'admin.sources.noReviews' | translate }}</p>
          }
        }
      </section>

      <section class="section" aria-labelledby="source-list">
        <h3 id="source-list" class="section-title">{{ 'admin.sources.sources' | translate }}</h3>
        <gp-data-table
          [caption]="'admin.sources.sources' | translate"
          [columns]="[
            { key: 'name', label: 'admin.sources.manufacturer' | translate },
            { key: 'kind', label: 'admin.sources.sourceKind' | translate },
            { key: 'state', label: 'admin.deviceCatalog.state' | translate },
            { key: 'lastRun', label: 'admin.sources.lastRun' | translate },
          ]"
          [rows]="sourceRows()"
          [rowKey]="sourceKey"
          selectable
          [selectedKey]="selectedId()"
          (rowSelect)="select($event.source)"
        >
          <ng-template gpCell="kind" let-row>
            {{ 'admin.sources.kinds.' + row.source.kind | translate }}
          </ng-template>
          <ng-template gpCell="state" let-row>
            {{ 'admin.sources.state.' + row.source.state | translate }}
          </ng-template>
        </gp-data-table>
        @if (!sources().length && loaded()) {
          <p class="hint" role="status">{{ 'admin.sources.noSources' | translate }}</p>
        }

        @if (selected(); as source) {
          <gp-card class="detail" data-testid="source-detail">
            <h4 class="detail-title">{{ source.manufacturerName }}</h4>
            <p class="hint">
              {{ 'admin.sources.kinds.' + source.kind | translate }} ·
              {{ 'admin.sources.state.' + source.state | translate }} ·
              {{ 'admin.sources.interval' | translate: { days: source.intervalDays ?? 7 } }}
            </p>
            @if (source.state === 'paused' && source.consecutiveFailures > 0) {
              <p class="error" role="status">
                {{ 'admin.sources.pausedAfter' | translate: { count: source.consecutiveFailures } }}
              </p>
            }
            @if (!source.targetAllowed) {
              <p class="error" role="status">
                {{ 'admin.sources.targetNotAllowed' | translate }}
              </p>
            }
            <p class="hint">{{ source.licenseRef }}</p>
            @if (source.attribution) {
              <p class="hint">{{ source.attribution }}</p>
            }
            @if (source.pendingDataAsOf) {
              <p class="hint">
                {{
                  'admin.sources.pendingFile'
                    | translate: { date: dateText(source.pendingDataAsOf) }
                }}
              </p>
            }
            @if (source.nextRunAt && source.state === 'active') {
              <p class="hint">
                {{ 'admin.sources.nextRun' | translate: { date: dateText(source.nextRunAt) } }}
              </p>
            }

            @if (source.kind === 'file' && source.state !== 'ended') {
              <div class="add">
                <gp-field [label]="'admin.sources.dataAsOf' | translate">
                  <input
                    gpInput
                    type="date"
                    data-testid="source-data-as-of"
                    [value]="dataAsOf()"
                    (input)="dataAsOf.set($any($event.target).value)"
                  />
                </gp-field>
                <gp-field [label]="'admin.sources.file' | translate">
                  <input
                    gpInput
                    type="file"
                    accept=".csv,text/csv,.xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                    data-testid="source-file"
                    [disabled]="busy() || !dataAsOf()"
                    (change)="upload(source, $any($event.target))"
                  />
                </gp-field>
              </div>
            }
            <div class="buttons">
              @if (source.kind === 'feed' && source.state !== 'ended') {
                <button
                  gpButton="secondary"
                  type="button"
                  [disabled]="busy()"
                  (click)="trial(source)"
                >
                  {{ 'admin.sources.trial' | translate }}
                </button>
              }
              @if (source.state === 'inactive') {
                <button
                  gpButton
                  type="button"
                  data-testid="source-activate"
                  [disabled]="busy() || !source.trialPassed || !source.targetAllowed"
                  (click)="activate(source)"
                >
                  {{ 'admin.deviceCatalog.activate' | translate }}
                </button>
              }
              @if (source.state === 'active' || source.state === 'paused') {
                <button
                  gpButton
                  type="button"
                  data-testid="source-run"
                  [disabled]="busy()"
                  (click)="runNow(source)"
                >
                  {{ 'admin.sources.runNow' | translate }}
                </button>
              }
              @if (source.state === 'active') {
                <button
                  gpButton="secondary"
                  type="button"
                  [disabled]="busy()"
                  (click)="pause(source)"
                >
                  {{ 'admin.sources.pause' | translate }}
                </button>
              }
              @if (source.state === 'paused') {
                <button
                  gpButton="secondary"
                  type="button"
                  [disabled]="busy()"
                  (click)="resume(source)"
                >
                  {{ 'admin.sources.resume' | translate }}
                </button>
              }
            </div>

            @if (lastTrial(); as run) {
              <div class="preview" data-testid="source-preview">
                <h5 class="sub-title">{{ 'admin.sources.preview' | translate }}</h5>
                <p>{{ runText(run) }}</p>
                @if (run.errorKind) {
                  <p class="error">
                    {{ 'admin.sources.reason.' + run.errorKind | translate }}
                  </p>
                }
                @if (run.preview; as preview) {
                  <p>
                    {{
                      'admin.sources.impact'
                        | translate: { gyms: preview.gyms ?? 0, equipment: preview.equipment ?? 0 }
                    }}
                  </p>
                  <ul class="samples">
                    @for (line of preview.samples?.created ?? []; track $index) {
                      <li>+ {{ line }}</li>
                    }
                    @for (line of preview.samples?.updated ?? []; track $index) {
                      <li>~ {{ line }}</li>
                    }
                    @for (line of preview.samples?.discontinued ?? []; track $index) {
                      <li>− {{ line }}</li>
                    }
                    @for (error of preview.rowErrors ?? []; track $index) {
                      <li class="error">
                        {{
                          'admin.sources.rowError'
                            | translate
                              : {
                                  row: error.row,
                                  reason: 'admin.sources.reason.' + error.reason | translate,
                                }
                        }}
                      </li>
                    }
                  </ul>
                }
              </div>
            }

            <h5 class="sub-title">{{ 'admin.sources.runs' | translate }}</h5>
            <ul class="log" data-testid="source-runs">
              @for (run of runs(); track run.id) {
                <li>
                  {{ dateText(run.startedAt) }} ·
                  {{ 'admin.sources.trigger.' + run.trigger | translate }} ·
                  {{ 'admin.sources.status.' + run.status | translate }}
                  @if (run.status !== 'failed' && run.status !== 'unchanged') {
                    · {{ runText(run) }}
                  }
                  @if (run.errorKind) {
                    · {{ 'admin.sources.reason.' + run.errorKind | translate }}
                  }
                </li>
              } @empty {
                <li class="hint">{{ 'admin.sources.noRuns' | translate }}</li>
              }
            </ul>

            <h5 class="sub-title">{{ 'admin.sources.edit' | translate }}</h5>
            <form class="form" (submit)="$event.preventDefault(); save(source)">
              <ng-container
                *ngTemplateOutlet="
                  fields;
                  context: {
                    $implicit: edit(),
                    kind: source.kind,
                    set: patchEdit,
                    mapping: editMapping,
                    id: 'edit',
                  }
                "
              />
              <button gpButton="secondary" type="submit" [disabled]="busy()">
                {{ 'admin.sources.save' | translate }}
              </button>
            </form>
          </gp-card>
        }
      </section>

      <section class="section" aria-labelledby="source-new">
        <h3 id="source-new" class="section-title">{{ 'admin.sources.new' | translate }}</h3>
        <form class="form" (submit)="$event.preventDefault(); create()">
          <gp-field [label]="'admin.sources.manufacturer' | translate">
            <select
              gpInput
              data-testid="source-manufacturer"
              (change)="newManufacturer.set($any($event.target).value)"
            >
              <option value="" [selected]="!newManufacturer()">
                {{ 'admin.sources.chooseManufacturer' | translate }}
              </option>
              @for (item of activeManufacturers(); track item.id) {
                <option [value]="item.id" [selected]="newManufacturer() === item.id">
                  {{ item.name }}
                </option>
              }
            </select>
          </gp-field>
          <gp-field [label]="'admin.sources.sourceKind' | translate">
            <select
              gpInput
              data-testid="source-kind"
              (change)="newKind.set($any($event.target).value)"
            >
              <option value="file" [selected]="newKind() === 'file'">
                {{ 'admin.sources.kinds.file' | translate }}
              </option>
              <option value="feed" [selected]="newKind() === 'feed'">
                {{ 'admin.sources.kinds.feed' | translate }}
              </option>
            </select>
          </gp-field>
          <ng-container
            *ngTemplateOutlet="
              fields;
              context: {
                $implicit: draft(),
                kind: newKind(),
                set: patchDraft,
                mapping: newMapping,
                id: 'new',
              }
            "
          />
          <button
            gpButton
            type="submit"
            data-testid="source-create"
            [disabled]="busy() || !newManufacturer() || !draft().licenseRef.trim()"
          >
            {{ 'admin.sources.create' | translate }}
          </button>
        </form>
      </section>

      <!-- Felder einer Quelle, gleich für „Neue Quelle“ und „Angaben“ -->
      <ng-template
        #fields
        let-value
        let-kind="kind"
        let-set="set"
        let-mapping="mapping"
        let-id="id"
      >
        @if (kind === 'feed') {
          <gp-field [label]="'admin.sources.address' | translate">
            <input
              gpInput
              type="url"
              maxlength="500"
              [attr.data-testid]="id + '-address'"
              [value]="value.address ?? ''"
              (input)="set({ address: $any($event.target).value })"
            />
          </gp-field>
          <gp-field
            [label]="'admin.sources.credential' | translate"
            [hint]="'admin.sources.credentialHint' | translate"
          >
            <input
              gpInput
              maxlength="100"
              autocomplete="off"
              [value]="value.credentialRef ?? ''"
              (input)="set({ credentialRef: $any($event.target).value })"
            />
          </gp-field>
        }
        <gp-field
          [label]="'admin.sources.license' | translate"
          [hint]="'admin.sources.licenseHint' | translate"
        >
          <input
            gpInput
            maxlength="300"
            [attr.data-testid]="id + '-license'"
            [value]="value.licenseRef"
            (input)="set({ licenseRef: $any($event.target).value })"
          />
        </gp-field>
        <gp-field
          [label]="'admin.sources.attribution' | translate"
          [hint]="'admin.sources.attributionHint' | translate"
        >
          <input
            gpInput
            maxlength="500"
            [attr.data-testid]="id + '-attribution'"
            [value]="value.attribution ?? ''"
            (input)="set({ attribution: $any($event.target).value })"
          />
        </gp-field>
        <gp-field [label]="'admin.sources.intervalDays' | translate">
          <input
            gpInput
            type="number"
            min="1"
            max="365"
            [value]="value.intervalDays ?? 7"
            (input)="set({ intervalDays: +$any($event.target).value || null })"
          />
        </gp-field>
        <gp-field
          [label]="'admin.sources.mapping' | translate"
          [hint]="'admin.sources.mappingHint' | translate"
        >
          <textarea
            gpInput
            rows="4"
            [attr.data-testid]="id + '-mapping'"
            [value]="mapping()"
            (input)="mapping.set($any($event.target).value)"
          ></textarea>
        </gp-field>
      </ng-template>
    </gp-admin-page>
  `,
  styleUrl: './admin-common.scss',
  styles: `
    .section,
    .form,
    .preview {
      display: grid;
      gap: var(--gp-space-3);
    }

    .section-title {
      font: var(--gp-text-title-m);
    }

    .sub-title {
      font: var(--gp-text-body);
      font-weight: 700;
    }

    .buttons,
    .add {
      display: flex;
      flex-wrap: wrap;
      align-items: end;
      gap: var(--gp-space-3);
    }

    .matches,
    .samples,
    .log {
      display: grid;
      gap: var(--gp-space-2);
      padding: 0;
      list-style: none;
    }

    .matches li {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AdminManufacturerSources {
  private readonly api = inject(ManufacturerSourcesApi);
  private readonly catalogApi = inject(DeviceCatalogApi);
  private readonly overview = inject(AdminOverviewStore);
  private readonly confirm = inject(ConfirmService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);
  private readonly format = inject(FormatService);
  private readonly library = inject(ExerciseLibraryService);

  protected readonly sources = signal<ManufacturerSource[]>([]);
  protected readonly reviews = signal<SourceReview[]>([]);
  protected readonly manufacturers = signal<Manufacturer[]>([]);
  protected readonly runs = signal<SyncRun[]>([]);
  protected readonly selectedId = signal<string | null>(null);
  protected readonly lastTrial = signal<SyncRun | null>(null);
  protected readonly dataAsOf = signal(new Date().toISOString().slice(0, 10));
  protected readonly newManufacturer = signal('');
  protected readonly newKind = signal<'file' | 'feed'>('file');
  protected readonly newMapping = signal('');
  protected readonly editMapping = signal('');
  protected readonly draft = signal<SourceInput>({
    address: null,
    credentialRef: null,
    intervalDays: 7,
    licenseRef: 'docs/hersteller/quellen.md#',
    attribution: null,
    columnMapping: {},
  });
  protected readonly edit = signal<SourceInput>(this.draft());
  protected readonly loaded = signal(false);
  protected readonly failed = signal(false);
  protected readonly busy = signal(false);
  private readonly queries = signal<Record<string, string>>({});

  protected readonly sourceKey = (row: { source: ManufacturerSource }) => row.source.id;

  protected readonly sourceRows = computed(() =>
    this.sources().map((source) => ({
      source,
      name: source.manufacturerName,
      lastRun: source.lastRunAt ? this.dateText(source.lastRunAt) : '–',
    })),
  );

  protected readonly selected = computed(
    () => this.sources().find((source) => source.id === this.selectedId()) ?? null,
  );

  protected readonly activeManufacturers = computed(() =>
    this.manufacturers().filter((item) => item.active),
  );

  constructor() {
    void this.library.refresh();
    void this.load();
  }

  protected dateText(value: string): string {
    return this.format.date(value, 'year');
  }

  protected runText(run: SyncRun): string {
    return this.text('admin.sources.counts', {
      created: run.created,
      updated: run.updated,
      discontinued: run.discontinued,
      review: run.review,
      errors: run.errors,
    });
  }

  protected queryOf(item: SourceReview): string {
    return this.queries()[item.id] ?? item.detailText ?? '';
  }

  protected setQuery(item: SourceReview, value: string): void {
    this.queries.update((all) => ({ ...all, [item.id]: value }));
  }

  /** Übungen der Bibliothek, deren Name den Suchtext enthält (vorbelegt mit dem Text des Herstellers). */
  protected matchesOf(item: SourceReview): { id: string; name: string }[] {
    const query = normalizeSearchText(this.queryOf(item));
    if (!query) return [];
    const de = this.format.language() === 'de';
    const own = this.library.ownIds();
    return (this.library.exercises() ?? [])
      .filter((exercise) => isListed(exercise) && !own.has(exercise.id))
      .map((exercise) => ({ id: exercise.id, name: de ? exercise.nameDe : exercise.nameEn }))
      .filter((exercise) => normalizeSearchText(exercise.name).includes(query))
      .slice(0, EXERCISE_MATCHES);
  }

  protected readonly patchDraft = (change: Partial<SourceInput>): void =>
    this.draft.update((value) => ({ ...value, ...change }));

  protected readonly patchEdit = (change: Partial<SourceInput>): void =>
    this.edit.update((value) => ({ ...value, ...change }));

  protected async select(source: ManufacturerSource): Promise<void> {
    this.selectedId.set(source.id);
    this.lastTrial.set(null);
    this.edit.set({
      address: source.address,
      credentialRef: source.credentialRef,
      intervalDays: source.intervalDays,
      licenseRef: source.licenseRef,
      attribution: source.attribution,
      columnMapping: source.columnMapping,
    });
    this.editMapping.set(formatColumnMapping(source.columnMapping));
    await this.loadRuns(source);
  }

  protected async approve(item: SourceReview, exerciseId: string | null): Promise<void> {
    if (item.kind === 'manufacturer-duplicate') {
      const ok = await this.confirm.confirm({
        title: this.text('admin.sources.mergeTitle'),
        message: this.text('admin.sources.mergeMessage', {
          member: item.modelName,
          model: item.suggestedModelName ?? '–',
          gyms: item.gyms,
        }),
        confirmLabel: this.text('admin.sources.merge'),
      });
      if (!ok) return;
    }
    await this.run(async () => {
      await this.api.approve(item, exerciseId);
      this.toast('admin.deviceCatalog.approved');
    });
  }

  protected async dismiss(item: SourceReview): Promise<void> {
    await this.run(async () => {
      await this.api.dismiss(item);
      this.toast('admin.deviceCatalog.dismissed');
    });
  }

  protected async create(): Promise<void> {
    await this.run(async () => {
      const created = await this.api.create({
        ...this.clean(this.draft()),
        manufacturerId: this.newManufacturer(),
        kind: this.newKind(),
        columnMapping: parseColumnMapping(this.newMapping()),
      });
      this.newManufacturer.set('');
      this.newMapping.set('');
      this.selectedId.set(created.id);
      this.toast('admin.sources.saved');
    });
  }

  protected async save(source: ManufacturerSource): Promise<void> {
    await this.run(async () => {
      await this.api.update(source, {
        ...this.clean(this.edit()),
        columnMapping: parseColumnMapping(this.editMapping()),
      });
      this.toast('admin.sources.saved');
    });
  }

  protected async upload(source: ManufacturerSource, input: HTMLInputElement): Promise<void> {
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    await this.run(async () => {
      this.lastTrial.set(await this.api.upload(source, await file.arrayBuffer(), this.dataAsOf()));
    });
  }

  protected async trial(source: ManufacturerSource): Promise<void> {
    await this.run(async () => this.lastTrial.set(await this.api.trial(source)));
  }

  protected async activate(source: ManufacturerSource): Promise<void> {
    await this.run(async () => {
      await this.api.activate(source);
      this.toast('admin.sources.activated');
    });
  }

  protected async pause(source: ManufacturerSource): Promise<void> {
    await this.run(async () => {
      await this.api.pause(source);
    });
  }

  protected async resume(source: ManufacturerSource): Promise<void> {
    await this.run(async () => {
      await this.api.resume(source);
    });
  }

  protected async runNow(source: ManufacturerSource): Promise<void> {
    await this.run(async () => {
      const result = await this.api.run(source);
      this.toasts.show(
        `${this.text('admin.sources.status.' + result.status)} · ${this.runText(result)}`,
      );
    });
  }

  private clean(input: SourceInput): SourceInput {
    return {
      ...input,
      address: input.address?.trim() || null,
      credentialRef: input.credentialRef?.trim() || null,
      licenseRef: input.licenseRef.trim(),
      attribution: input.attribution?.trim() || null,
    };
  }

  private async loadRuns(source: ManufacturerSource): Promise<void> {
    try {
      this.runs.set(await this.api.runs(source));
    } catch {
      this.failed.set(true);
    }
  }

  private async load(): Promise<void> {
    try {
      const [sources, reviews, manufacturers] = await Promise.all([
        this.api.sources(),
        this.api.reviews(),
        this.catalogApi.manufacturers(),
      ]);
      this.sources.set(sources);
      this.reviews.set(reviews);
      this.manufacturers.set(manufacturers);
      const selected = this.selected();
      if (selected) await this.loadRuns(selected);
      this.failed.set(false);
    } catch {
      this.failed.set(true);
    } finally {
      this.loaded.set(true);
    }
  }

  private async run(action: () => Promise<void>): Promise<void> {
    this.busy.set(true);
    try {
      await action();
    } catch (error) {
      this.toast(errorKeyOf(error, 'admin.sources.failed'));
    } finally {
      await this.load();
      void this.overview.load();
      this.busy.set(false);
    }
  }

  private text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }

  private toast(key: string): void {
    this.toasts.show(this.text(key));
  }
}
