import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { isListed } from '../../core/exercises/exercise-library';
import { normalizeSearchText } from '../../core/exercises/exercise-search';
import { FormatService } from '../../core/format/format.service';
import { deviceTypeName } from '../../core/gyms/equipment-catalog';
import { errorKeyOf } from '../../core/invitations/invitation';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { DataCell, DataTable } from '../../shared/ui/data-table/data-table';
import { Field, Input } from '../../shared/ui/form/field';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { AdminOverviewStore } from './admin-overview.store';
import { AdminPage } from './admin-page';
import {
  type AdminDeviceType,
  type AdminDeviceTypeDetail,
  type CatalogImport,
  type CatalogImpact,
  type CatalogSuggestion,
  DeviceCatalogApi,
  type Manufacturer,
} from './device-catalog-api';

/** Höchstens so viele Treffer beim Hinzufügen einer Übung. */
const EXERCISE_MATCHES = 8;

/**
 * Gerätekatalog Ausbaustufe 2 (#132, FA-HERST-01, FA-ADM-07, ADR 0104): Vorschläge für Gerätedatensätze der Mitglieder
 * freigeben oder verwerfen, Gerätetypen mit ihrer globalen Zuordnung zu Übungen pflegen (jede Änderung zeigt vorher,
 * wie viele Gyms und Sportler sie betrifft), Hersteller pflegen und neue Fassungen der Katalogdateien mit Vorschau
 * einspielen. Alles nur online.
 */
@Component({
  selector: 'gp-admin-device-catalog',
  imports: [AdminPage, Button, Card, DataCell, DataTable, Field, Input, TranslatePipe],
  template: `
    <gp-admin-page
      [title]="'admin.deviceCatalog.title' | translate"
      [description]="'admin.deviceCatalog.description' | translate"
    >
      @if (failed()) {
        <p class="error" role="alert">{{ 'admin.loadFailed' | translate }}</p>
      }

      <section class="section" aria-labelledby="device-suggestions">
        <h3 id="device-suggestions" class="section-title">
          {{ 'admin.deviceCatalog.suggestions' | translate }}
        </h3>
        <p class="hint">{{ 'admin.deviceCatalog.suggestionsHint' | translate }}</p>
        <div class="buttons">
          <button gpButton="secondary" type="button" [disabled]="busy()" (click)="runSuggestions()">
            {{ 'admin.deviceCatalog.runSuggestions' | translate }}
          </button>
        </div>
        @for (item of suggestions(); track item.id) {
          <gp-card class="detail" [attr.data-testid]="'suggestion-' + item.id">
            <h4 class="detail-title">{{ item.modelName }}</h4>
            <p class="hint">
              {{ 'gyms.type.' + item.kindId | translate }}
              @if (item.manufacturerText) {
                · {{ item.manufacturerText }}
              }
              @if (item.modelText) {
                · {{ item.modelText }}
              }
              · {{ 'admin.deviceCatalog.inGyms' | translate: { count: item.gyms } }}
            </p>
            @if (item.kind === 'unknown-type') {
              <gp-field [label]="'admin.deviceCatalog.deviceType' | translate">
                <select
                  gpInput
                  [attr.data-testid]="'suggestion-type-' + item.id"
                  (change)="choose(item, $any($event.target).value)"
                >
                  <option value="" [selected]="!chosen(item)">
                    {{ 'admin.deviceCatalog.chooseType' | translate }}
                  </option>
                  @for (type of activeTypes(); track type.type.id) {
                    <option [value]="type.type.id" [selected]="chosen(item) === type.type.id">
                      {{ name(type) }}
                    </option>
                  }
                </select>
              </gp-field>
            } @else {
              <p class="hint">
                {{
                  'admin.deviceCatalog.manufacturerSuggestion'
                    | translate: { name: manufacturerName(item.suggestedManufacturerId) }
                }}
              </p>
            }
            <div class="buttons">
              <button
                gpButton
                type="button"
                [disabled]="
                  busy() ||
                  (item.kind === 'unknown-type' ? !chosen(item) : !item.suggestedManufacturerId)
                "
                (click)="approve(item)"
              >
                {{ 'admin.review.approve' | translate }}
              </button>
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
            <p class="hint" role="status">{{ 'admin.deviceCatalog.noSuggestions' | translate }}</p>
          }
        }
      </section>

      <section class="section" aria-labelledby="device-types">
        <h3 id="device-types" class="section-title">
          {{ 'admin.deviceCatalog.types' | translate }}
        </h3>
        <gp-field [label]="'admin.deviceCatalog.searchTypes' | translate">
          <input
            gpInput
            type="search"
            autocomplete="off"
            data-testid="device-type-search"
            [value]="typeQuery()"
            (input)="typeQuery.set($any($event.target).value)"
          />
        </gp-field>
        <gp-data-table
          [caption]="'admin.deviceCatalog.types' | translate"
          [columns]="[
            { key: 'name', label: 'admin.deviceCatalog.deviceType' | translate },
            { key: 'kind', label: 'admin.deviceCatalog.kind' | translate },
            { key: 'required', label: 'admin.deviceCatalog.required' | translate },
            { key: 'optional', label: 'admin.deviceCatalog.optional' | translate },
            { key: 'state', label: 'admin.deviceCatalog.state' | translate },
          ]"
          [rows]="typeRows()"
          [rowKey]="typeKey"
          selectable
          [selectedKey]="selectedTypeId()"
          (rowSelect)="selectType($event.type.type.id)"
        >
          <ng-template gpCell="kind" let-row>
            {{ 'gyms.type.' + row.type.type.kindId | translate }}
          </ng-template>
          <ng-template gpCell="state" let-row>
            {{
              (row.type.active ? 'admin.deviceCatalog.active' : 'admin.deviceCatalog.inactive')
                | translate
            }}
          </ng-template>
        </gp-data-table>

        @if (detail(); as item) {
          <gp-card class="detail" data-testid="device-type-detail">
            <h4 class="detail-title">{{ name(item.type) }}</h4>
            <p class="hint">
              {{ item.type.type.id }} · {{ 'gyms.type.' + item.type.type.kindId | translate }} ·
              {{ 'admin.deviceCatalog.models' | translate: { count: item.type.models } }}
              @if (item.type.curatedAt) {
                · {{ 'admin.deviceCatalog.curated' | translate }}
              }
            </p>
            <div class="buttons">
              <button
                gpButton="secondary"
                type="button"
                [disabled]="busy()"
                (click)="toggleActive(item)"
              >
                {{
                  (item.type.active
                    ? 'admin.deviceCatalog.deactivate'
                    : 'admin.deviceCatalog.activate'
                  ) | translate
                }}
              </button>
            </div>

            <h5 class="sub-title">{{ 'admin.deviceCatalog.assignments' | translate }}</h5>
            <ul class="assignments">
              @for (row of item.assignments; track row.exerciseId) {
                <li [class.removed]="row.role === 'removed'">
                  <span>
                    {{ exerciseName(row.exerciseId) }} ·
                    {{ 'admin.deviceCatalog.role.' + row.role | translate }}
                    @if (row.origin === 'admin') {
                      · {{ 'admin.deviceCatalog.byAdmin' | translate }}
                    }
                  </span>
                  @if (row.role !== 'removed') {
                    <button
                      gpButton="secondary"
                      type="button"
                      [disabled]="busy()"
                      [attr.aria-label]="
                        'admin.deviceCatalog.removeExercise'
                          | translate: { name: exerciseName(row.exerciseId) }
                      "
                      (click)="unassign(item, row.exerciseId)"
                    >
                      {{ 'admin.deviceCatalog.remove' | translate }}
                    </button>
                  }
                </li>
              } @empty {
                <li class="hint">{{ 'admin.deviceCatalog.noAssignments' | translate }}</li>
              }
            </ul>

            <gp-field [label]="'admin.deviceCatalog.addExercise' | translate">
              <input
                gpInput
                type="search"
                autocomplete="off"
                data-testid="assign-search"
                [value]="exerciseQuery()"
                (input)="exerciseQuery.set($any($event.target).value)"
              />
            </gp-field>
            <ul class="matches">
              @for (exercise of exerciseMatches(); track exercise.id) {
                <li>
                  <span>{{ exercise.name }}</span>
                  <button
                    gpButton="secondary"
                    type="button"
                    [disabled]="busy()"
                    (click)="assign(item, exercise.id, 'required')"
                  >
                    {{ 'admin.deviceCatalog.asRequired' | translate }}
                  </button>
                  <button
                    gpButton="secondary"
                    type="button"
                    [disabled]="busy()"
                    (click)="assign(item, exercise.id, 'optional')"
                  >
                    {{ 'admin.deviceCatalog.asOptional' | translate }}
                  </button>
                </li>
              }
            </ul>
          </gp-card>
        }
      </section>

      <section class="section" aria-labelledby="device-manufacturers">
        <h3 id="device-manufacturers" class="section-title">
          {{ 'admin.deviceCatalog.manufacturers' | translate }}
        </h3>
        <gp-data-table
          [caption]="'admin.deviceCatalog.manufacturers' | translate"
          [columns]="[
            { key: 'name', label: 'admin.deviceCatalog.manufacturerName' | translate },
            { key: 'country', label: 'admin.deviceCatalog.country' | translate },
            { key: 'source', label: 'admin.deviceCatalog.source' | translate },
            { key: 'state', label: 'admin.deviceCatalog.state' | translate },
          ]"
          [rows]="manufacturerRows()"
          [rowKey]="manufacturerKey"
        >
          <ng-template gpCell="source" let-row>
            {{ 'admin.deviceCatalog.sources.' + row.item.source | translate }}
          </ng-template>
          <ng-template gpCell="state" let-row>
            <button
              gpButton="secondary"
              type="button"
              [disabled]="busy()"
              (click)="toggleManufacturer(row.item)"
            >
              {{
                (row.item.active
                  ? 'admin.deviceCatalog.deactivate'
                  : 'admin.deviceCatalog.activate'
                ) | translate
              }}
            </button>
          </ng-template>
        </gp-data-table>
        <form class="add" (submit)="$event.preventDefault(); addManufacturer()">
          <gp-field [label]="'admin.deviceCatalog.manufacturerName' | translate">
            <input
              gpInput
              data-testid="manufacturer-name"
              maxlength="200"
              [value]="newName()"
              (input)="newName.set($any($event.target).value)"
            />
          </gp-field>
          <gp-field [label]="'admin.deviceCatalog.country' | translate">
            <input
              gpInput
              data-testid="manufacturer-country"
              maxlength="2"
              [value]="newCountry()"
              (input)="newCountry.set($any($event.target).value)"
            />
          </gp-field>
          <button gpButton type="submit" [disabled]="busy() || !newName().trim()">
            {{ 'admin.deviceCatalog.addManufacturer' | translate }}
          </button>
        </form>
      </section>

      <section class="section" aria-labelledby="device-imports">
        <h3 id="device-imports" class="section-title">
          {{ 'admin.deviceCatalog.imports' | translate }}
        </h3>
        <p class="hint">{{ 'admin.deviceCatalog.importHint' | translate }}</p>
        <gp-field [label]="'admin.deviceCatalog.importFile' | translate">
          <input
            gpInput
            type="file"
            accept="application/json,.json"
            data-testid="catalog-file"
            (change)="upload($any($event.target))"
          />
        </gp-field>
        @if (pending(); as item) {
          <gp-card class="detail" data-testid="catalog-preview">
            <h4 class="detail-title">
              {{ 'admin.deviceCatalog.kinds.' + item.kind | translate }} {{ item.dataVersion }}
            </h4>
            <p class="hint">
              {{
                'admin.deviceCatalog.currentVersion'
                  | translate: { version: item.currentVersion ?? '–' }
              }}
            </p>
            <p>
              {{
                'admin.deviceCatalog.counts'
                  | translate
                    : {
                        created: item.preview.counts.created,
                        updated: item.preview.counts.updated,
                        removed: item.preview.counts.removed,
                        unchanged: item.preview.counts.unchanged,
                        kept: item.preview.counts.kept,
                      }
              }}
            </p>
            <p>{{ impactText(item.preview) }}</p>
            @if (
              item.preview.created.length ||
              item.preview.updated.length ||
              item.preview.removed.length
            ) {
              <ul class="samples">
                @for (line of item.preview.created; track line) {
                  <li>+ {{ line }}</li>
                }
                @for (line of item.preview.updated; track line) {
                  <li>~ {{ line }}</li>
                }
                @for (line of item.preview.removed; track line) {
                  <li>− {{ line }}</li>
                }
              </ul>
            }
            <div class="buttons">
              <button gpButton type="button" [disabled]="busy()" (click)="execute(item)">
                {{ 'admin.deviceCatalog.execute' | translate }}
              </button>
              <button
                gpButton="secondary"
                type="button"
                [disabled]="busy()"
                (click)="discardImport(item)"
              >
                {{ 'admin.deviceCatalog.discardImport' | translate }}
              </button>
            </div>
          </gp-card>
        }
        @if (log().length) {
          <ul class="log">
            @for (item of log(); track item.id) {
              <li>
                {{ 'admin.deviceCatalog.kinds.' + item.kind | translate }} {{ item.dataVersion }} ·
                {{ 'admin.deviceCatalog.importStatus.' + item.status | translate }}
              </li>
            }
          </ul>
        }
      </section>
    </gp-admin-page>
  `,
  styleUrl: './admin-common.scss',
  styles: `
    .section {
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

    .assignments,
    .matches,
    .samples,
    .log {
      display: grid;
      gap: var(--gp-space-2);
      padding: 0;
      list-style: none;
    }

    .assignments li,
    .matches li {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: var(--gp-space-2);
    }

    .removed {
      color: var(--gp-color-text-muted);
      text-decoration: line-through;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AdminDeviceCatalog {
  private readonly api = inject(DeviceCatalogApi);
  private readonly overview = inject(AdminOverviewStore);
  private readonly confirm = inject(ConfirmService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);
  private readonly format = inject(FormatService);
  private readonly library = inject(ExerciseLibraryService);

  protected readonly types = signal<AdminDeviceType[]>([]);
  protected readonly suggestions = signal<CatalogSuggestion[]>([]);
  protected readonly manufacturers = signal<Manufacturer[]>([]);
  protected readonly log = signal<CatalogImport[]>([]);
  protected readonly detail = signal<AdminDeviceTypeDetail | null>(null);
  protected readonly pending = signal<CatalogImport | null>(null);
  protected readonly selectedTypeId = signal<string | null>(null);
  protected readonly typeQuery = signal('');
  protected readonly exerciseQuery = signal('');
  protected readonly newName = signal('');
  protected readonly newCountry = signal('');
  protected readonly loaded = signal(false);
  protected readonly failed = signal(false);
  protected readonly busy = signal(false);
  private readonly choices = signal<Record<string, string>>({});

  protected readonly typeKey = (row: { type: AdminDeviceType }) => row.type.type.id;
  protected readonly manufacturerKey = (row: { item: Manufacturer }) => row.item.id;

  protected readonly activeTypes = computed(() => this.types().filter((type) => type.active));

  protected readonly typeRows = computed(() => {
    const query = normalizeSearchText(this.typeQuery());
    return this.types()
      .filter(
        (type) =>
          !query ||
          [type.type.id, type.type.nameDe, type.type.nameEn, ...type.type.synonyms].some((text) =>
            normalizeSearchText(text).includes(query),
          ),
      )
      .map((type) => ({
        type,
        name: this.name(type),
        required: type.required,
        optional: type.optional,
      }));
  });

  protected readonly manufacturerRows = computed(() =>
    this.manufacturers().map((item) => ({ item, name: item.name, country: item.country ?? '–' })),
  );

  /** Übungen der Bibliothek zum Hinzufügen, ohne die schon zugeordneten. */
  protected readonly exerciseMatches = computed(() => {
    const query = normalizeSearchText(this.exerciseQuery());
    const detail = this.detail();
    if (!query || !detail) return [];
    const assigned = new Set(
      detail.assignments.filter((row) => row.role !== 'removed').map((row) => row.exerciseId),
    );
    const de = this.format.language() === 'de';
    const own = this.library.ownIds();
    return (this.library.exercises() ?? [])
      .filter(
        (exercise) => isListed(exercise) && !own.has(exercise.id) && !assigned.has(exercise.id),
      )
      .map((exercise) => ({ id: exercise.id, name: de ? exercise.nameDe : exercise.nameEn }))
      .filter((exercise) => normalizeSearchText(exercise.name).includes(query))
      .slice(0, EXERCISE_MATCHES);
  });

  constructor() {
    void this.library.refresh();
    void this.load();
  }

  protected name(type: AdminDeviceType): string {
    return deviceTypeName(type.type, this.format.language());
  }

  protected exerciseName(id: string): string {
    const found = this.library.exercises()?.find((exercise) => exercise.id === id);
    if (!found) return id;
    return this.format.language() === 'de' ? found.nameDe : found.nameEn;
  }

  protected manufacturerName(id: string | null): string {
    return this.manufacturers().find((item) => item.id === id)?.name ?? '–';
  }

  protected chosen(item: CatalogSuggestion): string | null {
    return this.choices()[item.id] ?? item.suggestedDeviceTypeId;
  }

  protected choose(item: CatalogSuggestion, typeId: string): void {
    this.choices.update((all) => ({ ...all, [item.id]: typeId }));
  }

  protected impactText(impact: { gyms: number; athletes: number }): string {
    return this.text('admin.deviceCatalog.impact', {
      gyms: impact.gyms,
      athletes: impact.athletes,
    });
  }

  protected async selectType(id: string): Promise<void> {
    this.selectedTypeId.set(id);
    this.exerciseQuery.set('');
    try {
      this.detail.set(await this.api.type(id));
    } catch {
      this.failed.set(true);
    }
  }

  protected async runSuggestions(): Promise<void> {
    await this.run(async () => {
      const result = await this.api.runSuggestions();
      this.toasts.show(this.text('admin.deviceCatalog.suggestionsRun', { ...result }));
    });
  }

  protected async approve(item: CatalogSuggestion): Promise<void> {
    await this.run(async () => {
      await this.api.approve(item, item.kind === 'unknown-type' ? this.chosen(item) : null);
      this.toast('admin.deviceCatalog.approved');
    });
  }

  protected async dismiss(item: CatalogSuggestion): Promise<void> {
    await this.run(async () => {
      await this.api.dismiss(item);
      this.toast('admin.deviceCatalog.dismissed');
    });
  }

  protected async toggleActive(item: AdminDeviceTypeDetail): Promise<void> {
    const type = item.type;
    if (
      type.active &&
      !(await this.ask('admin.deviceCatalog.deactivateTitle', { gyms: type.models }))
    )
      return;
    await this.run(async () => {
      await this.api.changeType(type.type.id, {
        version: type.version,
        nameDe: type.type.nameDe,
        nameEn: type.type.nameEn,
        libraryEquipment: type.type.libraryEquipment,
        weightKind: type.type.weightKind,
        weightMin: type.type.weightMin,
        weightMax: type.type.weightMax,
        weightStep: type.type.weightStep,
        synonyms: type.type.synonyms,
        active: !type.active,
      });
      this.toast('admin.deviceCatalog.typeSaved');
    });
  }

  protected async assign(
    item: AdminDeviceTypeDetail,
    exerciseId: string,
    role: 'required' | 'optional',
  ): Promise<void> {
    await this.change(item, exerciseId, role);
  }

  protected async unassign(item: AdminDeviceTypeDetail, exerciseId: string): Promise<void> {
    await this.change(item, exerciseId, null);
  }

  protected async toggleManufacturer(item: Manufacturer): Promise<void> {
    await this.run(async () => {
      await this.api.changeManufacturer(item, {
        name: item.name,
        country: item.country,
        website: item.website,
        active: !item.active,
      });
      this.toast('admin.deviceCatalog.manufacturerSaved');
    });
  }

  protected async addManufacturer(): Promise<void> {
    const name = this.newName().trim();
    if (!name) return;
    await this.run(async () => {
      await this.api.createManufacturer({
        name,
        country: this.newCountry().trim().toUpperCase() || null,
        website: null,
      });
      this.newName.set('');
      this.newCountry.set('');
      this.toast('admin.deviceCatalog.manufacturerSaved');
    });
  }

  protected async upload(input: HTMLInputElement): Promise<void> {
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    await this.run(async () => {
      this.pending.set(await this.api.previewImport(await file.text()));
    });
  }

  protected async execute(item: CatalogImport): Promise<void> {
    await this.run(async () => {
      await this.api.executeImport(item);
      this.pending.set(null);
      this.toast('admin.deviceCatalog.imported');
    });
  }

  protected async discardImport(item: CatalogImport): Promise<void> {
    await this.run(async () => {
      await this.api.discardImport(item);
      this.pending.set(null);
    });
  }

  /** Zeigt vor jeder Änderung der Zuordnung, wie viele Gyms und Sportler sie betrifft (FA-ADM-07). */
  private async change(
    item: AdminDeviceTypeDetail,
    exerciseId: string,
    role: 'required' | 'optional' | null,
  ): Promise<void> {
    const typeId = item.type.type.id;
    let impact: CatalogImpact;
    try {
      impact = await this.api.impact(typeId, exerciseId, role);
    } catch (error) {
      this.toast(errorKeyOf(error, 'admin.deviceCatalog.failed'));
      return;
    }
    if (impact.gyms > 0) {
      const ok = await this.confirm.confirm({
        title: this.text('admin.deviceCatalog.impactTitle'),
        message: this.impactText(impact),
        confirmLabel: this.text('admin.deviceCatalog.apply'),
      });
      if (!ok) return;
    }
    await this.run(async () => {
      if (role === null) await this.api.unassign(typeId, exerciseId);
      else await this.api.assign(typeId, exerciseId, role);
      this.exerciseQuery.set('');
      this.toast('admin.deviceCatalog.assignmentSaved');
    });
  }

  private ask(key: string, params: Record<string, unknown>): Promise<boolean> {
    return this.confirm.confirm({
      title: this.text(key),
      message: this.text(`${key}Message`, params),
      confirmLabel: this.text('admin.deviceCatalog.apply'),
      danger: true,
    });
  }

  private async load(): Promise<void> {
    try {
      const [types, suggestions, manufacturers, log] = await Promise.all([
        this.api.types(),
        this.api.suggestions(),
        this.api.manufacturers(),
        this.api.imports(),
      ]);
      this.types.set(types);
      this.suggestions.set(suggestions);
      this.manufacturers.set(manufacturers);
      this.log.set(log);
      const selected = this.selectedTypeId();
      if (selected) this.detail.set(await this.api.type(selected));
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
      this.toast(errorKeyOf(error, 'admin.deviceCatalog.failed'));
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
