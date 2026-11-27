import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { errorKeyOf } from '../../core/invitations/invitation';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { DataCell, DataTable } from '../../shared/ui/data-table/data-table';
import { Field, Input } from '../../shared/ui/form/field';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { AdminApi, type AdminEquipmentModel, type AdminEquipmentType } from './admin-api';
import { AdminOverviewStore } from './admin-overview.store';
import { AdminPage } from './admin-page';
import {
  EquipmentModelSheet,
  rangeText,
  type EquipmentModelSheetData,
  type EquipmentModelSheetResult,
  EquipmentTypeSheet,
  type EquipmentTypeSheetData,
  type EquipmentTypeSheetResult,
} from './equipment-sheets';

const REVIEW_FILTERS = ['all', 'unreviewed', 'reviewed', 'discarded', 'merged'] as const;
type ReviewFilter = (typeof REVIEW_FILTERS)[number];

/**
 * Gerätekatalog (#90, FA-ADM-02, MVP-Umfang, ADR 0063): Arten mit Equipment-Klassen der Bibliothek, Gewichtsart und
 * Standardbereich pflegen; Gerätedatensätze der Mitglieder durchsuchen, korrigieren, freigeben und verwerfen. Namen der
 * Arten stehen in den Übersetzungen. Alles nur online.
 */
@Component({
  selector: 'gp-admin-catalog',
  imports: [AdminPage, Button, Card, DataCell, DataTable, Field, Input, TranslatePipe],
  template: `
    <gp-admin-page
      [title]="'admin.catalog.title' | translate"
      [description]="'admin.catalog.description' | translate"
    >
      @if (failed()) {
        <p class="error" role="alert">{{ 'admin.loadFailed' | translate }}</p>
      }

      <section class="section" aria-labelledby="catalog-types">
        <h3 id="catalog-types" class="section-title">{{ 'admin.catalog.types' | translate }}</h3>
        <gp-data-table
          [caption]="'admin.catalog.types' | translate"
          [columns]="[
            { key: 'name', label: 'admin.catalog.type' | translate },
            { key: 'library', label: 'admin.catalog.libraryEquipment' | translate },
            { key: 'weights', label: 'admin.catalog.weights' | translate },
          ]"
          [rows]="typeRows()"
          [rowKey]="typeKey"
          selectable
          (rowSelect)="editType($event.type)"
        >
          <ng-template gpCell="name" let-row>
            {{ 'gyms.type.' + row.type.id | translate }}
          </ng-template>
        </gp-data-table>
      </section>

      <section class="section" aria-labelledby="catalog-models">
        <h3 id="catalog-models" class="section-title">{{ 'admin.catalog.models' | translate }}</h3>
        <div class="filters">
          <gp-field [label]="'admin.catalog.search' | translate">
            <input
              gpInput
              type="search"
              autocomplete="off"
              data-testid="catalog-search"
              [value]="query()"
              (input)="search($any($event.target).value)"
            />
          </gp-field>
          <gp-field [label]="'admin.catalog.reviewStatus' | translate">
            <select gpInput (change)="setFilter($any($event.target).value)">
              @for (option of filters; track option) {
                <option [value]="option" [selected]="filter() === option">
                  {{ 'admin.catalog.status.' + option | translate }}
                </option>
              }
            </select>
          </gp-field>
        </div>
        <gp-data-table
          [caption]="'admin.catalog.models' | translate"
          [columns]="[
            { key: 'name', label: 'admin.catalog.name' | translate },
            { key: 'type', label: 'admin.catalog.type' | translate },
            { key: 'state', label: 'admin.catalog.reviewStatus' | translate },
            { key: 'gyms', label: 'admin.catalog.gyms' | translate },
          ]"
          [rows]="modelRows()"
          [rowKey]="modelKey"
          selectable
          [selectedKey]="selectedId()"
          (rowSelect)="selectedId.set($event.item.model.id)"
        >
          <ng-template gpCell="type" let-row>
            {{ 'gyms.type.' + row.item.model.typeId | translate }}
          </ng-template>
          <ng-template gpCell="state" let-row>
            {{ 'admin.catalog.status.' + row.item.reviewStatus | translate }}
          </ng-template>
        </gp-data-table>
        @if (loaded() && modelRows().length === 0) {
          <p class="hint" role="status">{{ 'admin.catalog.empty' | translate }}</p>
        }

        @if (selected(); as item) {
          <gp-card class="detail" data-testid="catalog-detail">
            <h4 class="detail-title">{{ item.model.name }}</h4>
            <p class="hint">
              {{ 'gyms.type.' + item.model.typeId | translate }}
              @if (item.model.manufacturerText) {
                · {{ item.model.manufacturerText }}
              }
              @if (item.model.modelText) {
                · {{ item.model.modelText }}
              }
              · {{ weights(item.model) }}
            </p>
            <p class="hint">
              {{
                'admin.catalog.usage'
                  | translate: { gyms: item.model.gymCount, exercises: item.model.exercises.length }
              }}
            </p>
            @if (item.reviewStatus === 'unreviewed' || item.reviewStatus === 'reviewed') {
              <div class="buttons">
                <button gpButton="secondary" type="button" [disabled]="busy()" (click)="edit(item)">
                  {{ 'admin.catalog.edit' | translate }}
                </button>
                @if (item.reviewStatus === 'unreviewed') {
                  <button gpButton type="button" [disabled]="busy()" (click)="approve(item)">
                    {{ 'admin.review.approve' | translate }}
                  </button>
                }
                @if (item.equipmentCount === 0) {
                  <button
                    gpButton="danger"
                    type="button"
                    [disabled]="busy()"
                    (click)="discard(item)"
                  >
                    {{ 'admin.equipment.discard' | translate }}
                  </button>
                }
              </div>
            }
          </gp-card>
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

    .filters,
    .buttons {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-3);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AdminCatalog {
  private readonly api = inject(AdminApi);
  private readonly overview = inject(AdminOverviewStore);
  private readonly sheets = inject(SheetService);
  private readonly confirm = inject(ConfirmService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);
  private readonly format = inject(FormatService);

  protected readonly filters = REVIEW_FILTERS;
  protected readonly types = signal<AdminEquipmentType[]>([]);
  protected readonly models = signal<AdminEquipmentModel[]>([]);
  protected readonly query = signal('');
  protected readonly filter = signal<ReviewFilter>('all');
  protected readonly selectedId = signal<string | null>(null);
  protected readonly loaded = signal(false);
  protected readonly failed = signal(false);
  protected readonly busy = signal(false);
  private request = 0;

  protected readonly typeKey = (row: { type: AdminEquipmentType }) => row.type.id;
  protected readonly modelKey = (row: { item: AdminEquipmentModel }) => row.item.model.id;

  protected readonly typeRows = computed(() =>
    this.types().map((type) => ({
      type,
      library:
        type.libraryEquipment
          .map((value) => this.text(`exercises.value.equipment.${value}`))
          .join(', ') || '–',
      weights:
        [type.weightKind ? this.text(`gyms.weightKind.${type.weightKind}`) : '', this.weights(type)]
          .filter((part) => part && part !== '–')
          .join(' · ') || '–',
    })),
  );

  protected readonly modelRows = computed(() =>
    this.models().map((item) => ({ item, name: item.model.name, gyms: item.model.gymCount })),
  );

  protected readonly selected = computed(
    () => this.models().find((item) => item.model.id === this.selectedId()) ?? null,
  );

  constructor() {
    void this.loadTypes();
    void this.loadModels();
  }

  protected weights(item: {
    weightMin: number | null;
    weightMax: number | null;
    weightStep: number | null;
  }): string {
    return rangeText(item, (kg) => this.format.weight(kg));
  }

  protected search(query: string): void {
    this.query.set(query);
    void this.loadModels();
  }

  protected setFilter(filter: ReviewFilter): void {
    this.filter.set(filter);
    void this.loadModels();
  }

  protected async editType(type: AdminEquipmentType): Promise<void> {
    const result = await this.sheets.open<EquipmentTypeSheetResult, EquipmentTypeSheetData>(
      EquipmentTypeSheet,
      { label: this.text(`gyms.type.${type.id}`), data: { type } },
    ).result;
    if (!result) return;
    await this.run(async () => {
      await this.api.changeEquipmentType(type, result);
      this.toast('admin.catalog.typeSaved');
    });
  }

  protected async edit(item: AdminEquipmentModel): Promise<void> {
    const result = await this.sheets.open<EquipmentModelSheetResult, EquipmentModelSheetData>(
      EquipmentModelSheet,
      { label: this.text('admin.equipment.edit.title'), data: { model: item, approve: false } },
    ).result;
    if (!result) return;
    if (Object.keys(result.fields).length === 0 && result.removeExerciseIds.length === 0) return;
    await this.run(async () => {
      await this.api.changeEquipment(item, result.fields, result.removeExerciseIds, false);
      this.toast('admin.equipment.saved');
    });
  }

  protected async approve(item: AdminEquipmentModel): Promise<void> {
    await this.run(async () => {
      await this.api.approveEquipment(item);
      this.toast('admin.equipment.approved');
    });
  }

  protected async discard(item: AdminEquipmentModel): Promise<void> {
    const ok = await this.confirm.confirm({
      title: this.text('admin.equipment.discardTitle'),
      message: this.text('admin.equipment.discardMessage', { name: item.model.name }),
      confirmLabel: this.text('admin.equipment.discard'),
      danger: true,
    });
    if (!ok) return;
    await this.run(async () => {
      await this.api.discardEquipment(item);
      this.toast('admin.equipment.discarded');
    });
  }

  private async loadTypes(): Promise<void> {
    try {
      this.types.set(await this.api.equipmentTypes());
    } catch {
      this.failed.set(true);
    }
  }

  private async loadModels(): Promise<void> {
    const request = ++this.request;
    try {
      const page = await this.api.equipmentModels(this.query().trim(), this.filter());
      if (request !== this.request) return;
      this.models.set([...page.items]);
      this.failed.set(false);
    } catch {
      if (request === this.request) this.failed.set(true);
    } finally {
      this.loaded.set(true);
    }
  }

  private async run(action: () => Promise<void>): Promise<void> {
    this.busy.set(true);
    try {
      await action();
    } catch (error) {
      this.toast(errorKeyOf(error, 'admin.catalog.failed'));
    } finally {
      await Promise.all([this.loadTypes(), this.loadModels()]);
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
