import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  input,
  signal,
  untracked,
} from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { isListed } from '../../core/exercises/exercise-library';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { normalizeSearchText } from '../../core/exercises/exercise-search';
import { RelativeTimePipe } from '../../core/format/format.pipes';
import { FormatService } from '../../core/format/format.service';
import { errorKeyOf } from '../../core/invitations/invitation';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { Field, Input } from '../../shared/ui/form/field';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { AdminOverviewStore } from './admin-overview.store';
import { type AdminDeviceType, DeviceCatalogApi } from './device-catalog-api';
import { rangeText } from './equipment-sheets';
import {
  isHighConfidence,
  type ManufacturerSource,
  ManufacturerSourcesApi,
  SOURCE_REVIEW_KINDS,
  type SourceReview,
  type SourceReviewKind,
} from './manufacturer-sources-api';

/** Höchstens so viele Übungen als Treffer beim Zuordnen. */
const EXERCISE_MATCHES = 6;
/** Offene Prüfpunkte älter als 14 Tage lösen den Alarm `CatalogReviewStale` aus (docs/03 B6). */
const STALE_DAYS = 14;
const DAY_MS = 24 * 60 * 60 * 1000;

/** Gewichte aus `kind|min|max|step` (Vergleich zweier Datensätze). */
export function parseWeights(value: string | null): {
  weightKind: string | null;
  weightMin: number | null;
  weightMax: number | null;
  weightStep: number | null;
} {
  const [kind, min, max, step] = (value ?? '').split('|');
  const number = (text: string | undefined) =>
    text === undefined || text === '' ? null : Number(text);
  return {
    weightKind: kind || null,
    weightMin: number(min),
    weightMax: number(max),
    weightStep: number(step),
  };
}

/**
 * Prüfpunkte der Herstellerabfrage in der Prüfliste (#134, FA-HERST-05, Artboard `Admin`): unbekannter Gerätetyp
 * (Typ zuweisen oder Modell ignorieren), unsichere Übungszuordnung (Vorschlag mit Sicherheit und Herkunft, andere
 * Übung, Verwerfen) und Dublette eines Mitgliederdatensatzes (beide nebeneinander, Freigeben führt zusammen). Filter
 * nach Quelle, Abfrage und Art; Sammelfreigabe nur für Vorschläge mit hoher Sicherheit, mit Rückfrage und Anzahl.
 * Erst die Freigabe wirkt. Alles nur online.
 */
@Component({
  selector: 'gp-admin-catalog-review',
  imports: [Button, Card, Field, Input, RelativeTimePipe, TranslatePipe],
  template: `
    <section class="section" aria-labelledby="catalog-review-title">
      <h3 id="catalog-review-title" class="heading">
        {{ 'admin.catalogReview.title' | translate }}
        @if (loaded()) {
          <span class="count">({{ items().length }})</span>
        }
      </h3>
      <p class="hint">{{ 'admin.catalogReview.description' | translate }}</p>
      @if (failed()) {
        <p class="error" role="alert">{{ 'admin.loadFailed' | translate }}</p>
      }

      <div class="filters">
        <gp-field [label]="'admin.catalogReview.source' | translate">
          <select
            gpInput
            data-testid="catalog-review-source"
            (change)="setSource($any($event.target).value)"
          >
            <option value="" [selected]="!sourceId()">
              {{ 'admin.catalogReview.allSources' | translate }}
            </option>
            @for (source of sources(); track source.id) {
              <option [value]="source.id" [selected]="sourceId() === source.id">
                {{ source.manufacturerName }}
              </option>
            }
          </select>
        </gp-field>
        @if (runId(); as run) {
          <div class="run-filter" data-testid="catalog-review-run">
            <span>{{ 'admin.catalogReview.onlyRun' | translate }}</span>
            <button gpButton="secondary" type="button" (click)="setRun(null)">
              {{ 'admin.catalogReview.allRuns' | translate }}
            </button>
          </div>
        }
        <gp-field [label]="'admin.review.kind' | translate">
          <select
            gpInput
            data-testid="catalog-review-kind"
            (change)="setKind($any($event.target).value)"
          >
            <option value="" [selected]="!kind()">
              {{ 'admin.review.kinds.all' | translate }}
            </option>
            @for (option of kinds; track option) {
              <option [value]="option" [selected]="kind() === option">
                {{ 'admin.catalogReview.kind.' + option | translate }}
              </option>
            }
          </select>
        </gp-field>
      </div>

      <div class="bulk">
        <button
          gpButton
          type="button"
          data-testid="catalog-review-approve-all"
          [disabled]="busy() || !safe().length"
          (click)="approveAll()"
        >
          {{ 'admin.catalogReview.approveAll' | translate: { count: safe().length } }}
        </button>
        <span class="hint">{{ 'admin.catalogReview.approveAllHint' | translate }}</span>
      </div>

      <ul class="list" role="list" [attr.aria-label]="'admin.catalogReview.list' | translate">
        @for (item of items(); track item.id) {
          <li>
            <gp-card class="entry" [attr.data-testid]="'catalog-review-' + item.kind">
              <div class="head">
                <h4 class="name">{{ 'admin.catalogReview.kind.' + item.kind | translate }}</h4>
                @if (stale(item)) {
                  <span class="stale">{{ 'admin.catalogReview.stale' | translate }}</span>
                }
              </div>
              <p class="meta">
                {{ item.sourceName ?? '–' }} · {{ item.createdAt | gpRelative }}
                @if (item.gyms > 0) {
                  · {{ 'admin.catalogReview.gyms' | translate: { count: item.gyms } }}
                }
              </p>

              @switch (item.kind) {
                @case ('unknown-type') {
                  <p>
                    {{
                      'admin.catalogReview.typeText'
                        | translate: { model: item.modelName, text: item.detailText ?? '–' }
                    }}
                  </p>
                  @if (item.suggestedDeviceTypeId) {
                    <p class="reason">
                      {{
                        'admin.catalogReview.suggestion'
                          | translate
                            : {
                                name: typeName(item.suggestedDeviceTypeId),
                                confidence: percent(item.confidence),
                                origin: originText(item),
                              }
                      }}
                    </p>
                  }
                  <gp-field [label]="'admin.catalogReview.chooseType' | translate">
                    <select
                      gpInput
                      [attr.data-testid]="'review-type-' + item.id"
                      (change)="chooseType(item, $any($event.target).value)"
                    >
                      <option value="" [selected]="!typeOf(item)">
                        {{ 'admin.catalogReview.noType' | translate }}
                      </option>
                      @for (type of activeTypes(); track type.type.id) {
                        <option [value]="type.type.id" [selected]="typeOf(item) === type.type.id">
                          {{ typeLabel(type) }}
                        </option>
                      }
                    </select>
                  </gp-field>
                  <div class="buttons">
                    <button
                      gpButton
                      type="button"
                      [disabled]="busy() || !typeOf(item)"
                      (click)="approveType(item)"
                    >
                      {{ 'admin.catalogReview.assignType' | translate }}
                    </button>
                    <button
                      gpButton="secondary"
                      type="button"
                      [disabled]="busy()"
                      (click)="dismiss(item)"
                    >
                      {{ 'admin.catalogReview.ignoreModel' | translate }}
                    </button>
                  </div>
                }
                @case ('uncertain-exercise') {
                  <p>
                    {{
                      'admin.sources.exerciseText'
                        | translate: { model: item.modelName, text: item.detailText }
                    }}
                  </p>
                  @if (item.suggestedExerciseId) {
                    <p class="reason">
                      {{
                        'admin.catalogReview.suggestion'
                          | translate
                            : {
                                name: exerciseName(item.suggestedExerciseId),
                                confidence: percent(item.confidence),
                                origin: originText(item),
                              }
                      }}
                    </p>
                    <div class="buttons">
                      <button
                        gpButton
                        type="button"
                        [disabled]="busy()"
                        (click)="approve(item, item.suggestedExerciseId)"
                      >
                        {{ 'admin.review.approve' | translate }}
                      </button>
                    </div>
                  }
                  <gp-field [label]="'admin.catalogReview.otherExercise' | translate">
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
                  <div class="buttons">
                    <button
                      gpButton="secondary"
                      type="button"
                      [disabled]="busy()"
                      (click)="dismiss(item)"
                    >
                      {{ 'admin.review.reject' | translate }}
                    </button>
                  </div>
                }
                @default {
                  <div class="compare">
                    <div class="side" data-testid="duplicate-member">
                      <p class="label">{{ 'admin.catalogReview.memberRecord' | translate }}</p>
                      <p class="side-name">{{ item.modelName }}</p>
                      <p class="hint">{{ weightsText(item.modelWeights) }}</p>
                      <p class="hint">
                        {{ 'admin.catalogReview.gyms' | translate: { count: item.gyms } }}
                      </p>
                    </div>
                    <div class="side" data-testid="duplicate-manufacturer">
                      <p class="label">
                        {{ 'admin.catalogReview.manufacturerRecord' | translate }}
                      </p>
                      <p class="side-name">{{ item.suggestedModelName ?? '–' }}</p>
                      <p class="hint">{{ weightsText(item.suggestedWeights) }}</p>
                    </div>
                  </div>
                  <p class="reason">
                    {{
                      'admin.catalogReview.duplicateReason'
                        | translate
                          : { confidence: percent(item.confidence), origin: originText(item) }
                    }}
                  </p>
                  <div class="buttons">
                    <button
                      gpButton
                      type="button"
                      [disabled]="busy()"
                      (click)="approve(item, null)"
                    >
                      {{ 'admin.sources.merge' | translate }}
                    </button>
                    <button
                      gpButton="secondary"
                      type="button"
                      [disabled]="busy()"
                      (click)="dismiss(item)"
                    >
                      {{ 'admin.review.reject' | translate }}
                    </button>
                  </div>
                }
              }
            </gp-card>
          </li>
        }
      </ul>
      @if (loaded() && !items().length) {
        <p class="hint" role="status">{{ 'admin.catalogReview.empty' | translate }}</p>
      }
    </section>
  `,
  styleUrl: './admin-common.scss',
  styles: `
    .section {
      display: grid;
      gap: var(--gp-space-3);
    }

    .heading {
      font: var(--gp-text-title-m);
    }

    .count {
      color: var(--gp-color-text-muted);
    }

    .filters,
    .bulk,
    .run-filter,
    .buttons,
    .head {
      display: flex;
      flex-wrap: wrap;
      align-items: end;
      gap: var(--gp-space-3);
    }

    .bulk,
    .run-filter,
    .head {
      align-items: center;
    }

    .list,
    .matches {
      display: grid;
      gap: var(--gp-space-3);
      margin: 0;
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

    .entry {
      display: grid;
      gap: var(--gp-space-2);
    }

    .name {
      font: var(--gp-text-title-s);
    }

    .stale {
      color: var(--gp-color-notice-text);
      font: var(--gp-text-body-s);
      font-weight: 600;
    }

    .meta,
    .reason {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .compare {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
      gap: var(--gp-space-3);
    }

    .side {
      display: grid;
      gap: var(--gp-space-1);
      padding: var(--gp-space-3);
      border: 1px solid var(--gp-color-border);
      border-radius: var(--gp-radius-m);
    }

    .side-name {
      font-weight: 600;
      overflow-wrap: anywhere;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AdminCatalogReview {
  private readonly api = inject(ManufacturerSourcesApi);
  private readonly catalogApi = inject(DeviceCatalogApi);
  private readonly overview = inject(AdminOverviewStore);
  private readonly confirm = inject(ConfirmService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);
  private readonly format = inject(FormatService);
  private readonly library = inject(ExerciseLibraryService);

  /** Vorbelegung aus der Adresse (`?source=…&run=…`), z. B. aus „12 Änderungen offen“. */
  readonly initialSource = input<string | null>(null);
  readonly initialRun = input<string | null>(null);

  protected readonly kinds = SOURCE_REVIEW_KINDS;
  protected readonly items = signal<SourceReview[]>([]);
  protected readonly sources = signal<ManufacturerSource[]>([]);
  protected readonly types = signal<AdminDeviceType[]>([]);
  protected readonly sourceId = signal<string | null>(null);
  protected readonly runId = signal<string | null>(null);
  protected readonly kind = signal<SourceReviewKind | null>(null);
  protected readonly loaded = signal(false);
  protected readonly failed = signal(false);
  protected readonly busy = signal(false);
  private readonly queries = signal<Record<string, string>>({});
  private readonly chosenTypes = signal<Record<string, string>>({});

  protected readonly safe = computed(() => this.items().filter(isHighConfidence));
  protected readonly activeTypes = computed(() => this.types().filter((type) => type.active));

  constructor() {
    void this.library.refresh();
    effect(() => {
      const source = this.initialSource();
      const run = this.initialRun();
      untracked(() => {
        this.sourceId.set(source);
        this.runId.set(run);
        void this.load();
      });
    });
  }

  protected setSource(value: string): void {
    this.sourceId.set(value || null);
    this.runId.set(null);
    void this.load();
  }

  protected setRun(value: string | null): void {
    this.runId.set(value);
    void this.load();
  }

  protected setKind(value: string): void {
    this.kind.set((value || null) as SourceReviewKind | null);
    void this.load();
  }

  protected stale(item: SourceReview): boolean {
    return Date.now() - Date.parse(item.createdAt) > STALE_DAYS * DAY_MS;
  }

  protected percent(value: number | null): string {
    return value === null ? '–' : this.format.number(Math.round(value * 100)) + ' %';
  }

  protected originText(item: SourceReview): string {
    return this.text('admin.catalogReview.origin.' + (item.suggestionOrigin ?? 'rule'));
  }

  protected weightsText(value: string | null): string {
    const weights = parseWeights(value);
    const range = rangeText(weights, (kg) => this.format.weight(kg));
    return weights.weightKind
      ? `${this.text('gyms.weightKind.' + weights.weightKind)} · ${range}`
      : range;
  }

  protected typeName(id: string): string {
    const found = this.types().find((type) => type.type.id === id);
    return found ? this.typeLabel(found) : id;
  }

  protected typeLabel(type: AdminDeviceType): string {
    return this.format.language() === 'de' ? type.type.nameDe : type.type.nameEn;
  }

  protected typeOf(item: SourceReview): string | null {
    return this.chosenTypes()[item.id] ?? item.suggestedDeviceTypeId;
  }

  protected chooseType(item: SourceReview, value: string): void {
    this.chosenTypes.update((all) => ({ ...all, [item.id]: value }));
  }

  protected exerciseName(id: string): string {
    const found = (this.library.exercises() ?? []).find((exercise) => exercise.id === id);
    if (!found) return '–';
    return this.format.language() === 'de' ? found.nameDe : found.nameEn;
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
      this.toast('admin.review.approved');
    });
  }

  protected async approveType(item: SourceReview): Promise<void> {
    const type = this.typeOf(item);
    if (!type) return;
    await this.run(async () => {
      await this.api.approve(item, null, type);
      this.toast('admin.review.approved');
    });
  }

  protected async dismiss(item: SourceReview): Promise<void> {
    await this.run(async () => {
      await this.api.dismiss(item);
      this.toast('admin.deviceCatalog.dismissed');
    });
  }

  /** Sammelfreigabe der sichtbaren Vorschläge mit hoher Sicherheit, nach Rückfrage mit Anzahl. */
  protected async approveAll(): Promise<void> {
    const safe = this.safe();
    if (!safe.length) return;
    const ok = await this.confirm.confirm({
      title: this.text('admin.catalogReview.approveAllTitle'),
      message: this.text('admin.catalogReview.approveAllMessage', { count: safe.length }),
      confirmLabel: this.text('admin.catalogReview.approveAll', { count: safe.length }),
    });
    if (!ok) return;
    await this.run(async () => {
      const result = await this.api.approveAll(safe);
      this.toasts.show(this.text('admin.catalogReview.approvedAll', result));
    });
  }

  private async load(): Promise<void> {
    try {
      const [items, sources, types] = await Promise.all([
        this.api.reviews({ sourceId: this.sourceId(), runId: this.runId(), kind: this.kind() }),
        this.sources().length ? Promise.resolve(this.sources()) : this.api.sources(),
        this.types().length ? Promise.resolve(this.types()) : this.catalogApi.types(),
      ]);
      this.items.set(items);
      this.sources.set(sources);
      this.types.set(types);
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
      this.toast(errorKeyOf(error, 'admin.review.failed'));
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
