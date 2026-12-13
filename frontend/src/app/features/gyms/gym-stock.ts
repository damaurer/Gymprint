import { BreakpointObserver } from '@angular/cdk/layout';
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
import { toSignal } from '@angular/core/rxjs-interop';
import { Router } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { map } from 'rxjs';

import { FormatService } from '../../core/format/format.service';
import {
  EQUIPMENT_LIMITS,
  type EquipmentModel,
  type EquipmentValues,
  type GymEquipment,
  type WeightField,
  adoptedEquipment,
  blankToNull,
} from '../../core/gyms/equipment';
import { localized } from '../../core/gyms/equipment-catalog';
import { EquipmentCatalogService } from '../../core/gyms/equipment-catalog.service';
import { EquipmentStore } from '../../core/gyms/equipment.service';
import { ExecutabilityService } from '../../core/gyms/executability.service';
import { GymStore } from '../../core/gyms/gym.service';
import {
  type StockRow,
  manufacturerRows,
  stockGroups,
  templateRows,
} from '../../core/gyms/gym-stock';
import { GymStockService } from '../../core/gyms/gym-stock.service';
import { BackStackService } from '../../core/navigation/back-stack.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Chip } from '../../shared/ui/chip/chip';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';
import { NumberInput } from '../../shared/ui/number-input/number-input';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { Skeleton } from '../../shared/ui/skeleton/skeleton';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { EquipmentPictogramTile } from './equipment-pictogram';
import {
  type EquipmentAddData,
  type EquipmentAddResult,
  EquipmentAddSheet,
} from './equipment-add-sheet';
import { EquipmentText } from './equipment-text';
import { ExecutableList } from './executable-list';
import { type FinishChoice, FinishSheet } from './finish-sheet';

/** Hersteller-Chip der Filterzeile. */
interface MakerFilter {
  readonly id: string;
  readonly name: string;
  readonly count: number;
}

/**
 * Bildschirm `GymAbhakliste` (#135, Schritt 4 von 4, docs/04 §5.19, FA-GYM-07, FA-GYM-30): mit zugewiesenen Herstellern
 * eine Chip-Reihe zum Filtern und zuklappbare Bereiche mit deren Modellen (Name, Gerätetyp, Gewichtsbereich), mit
 * Vorlage (`?template=`) je Gerätetyp eine Zeile mit Standardanzahl. Jede Zeile hat ein großes Kontrollkästchen, der
 * Zahlenwähler für die Anzahl erscheint erst nach dem Haken. Oben „18 Geräte ausgewählt · 142 Übungen ausführbar“, live;
 * am Ende jedes Bereichs „Anderes Gerät hinzufügen“; unten fest „Fertig“. Gewichtsbereiche kommen aus den Modelldaten.
 * Ab 900 px eine Tabelle mit direkt änderbaren Zellen und rechts die Vorschau der ausführbaren Übungen.
 *
 * Gespeichert wird in einem Aufruf über die Sammelpflege, ohne Verbindung über die Warteschlange
 * (`EquipmentStore.adoptAll`); abgehakt heißt bestätigt.
 */
@Component({
  selector: 'gp-gym-stock',
  imports: [
    Button,
    Chip,
    EmptyState,
    EquipmentPictogramTile,
    ExecutableList,
    Icon,
    NumberInput,
    Skeleton,
    TranslatePipe,
  ],
  template: `
    <p class="step">{{ 'gyms.new.step' | translate: { step: 4, total: 4 } }}</p>
    <h2 class="title">{{ 'gyms.stock.title' | translate }}</h2>
    @if (sourceText(); as text) {
      <p class="sub">{{ text }}</p>
    }
    @if (rows(); as list) {
      <div class="layout" [class.wide]="wide()">
        <section class="main" aria-labelledby="stock-count">
          <p id="stock-count" class="counter" role="status" data-testid="stock-count">
            {{ countText() }}
          </p>
          @if (offline()) {
            <p class="hint" role="note">{{ 'gyms.stock.offline' | translate }}</p>
          }
          @if (makers().length > 1) {
            <div
              class="chips"
              role="group"
              [attr.aria-label]="'gyms.stock.filter' | translate"
              data-testid="stock-filter"
            >
              <button
                gpChip
                type="button"
                [selected]="filter() === null"
                (click)="filter.set(null)"
              >
                {{ 'gyms.stock.all' | translate }}
              </button>
              @for (maker of makers(); track maker.id) {
                <button
                  gpChip
                  type="button"
                  [selected]="filter() === maker.id"
                  (click)="filter.set(maker.id)"
                >
                  {{ maker.name }} · {{ maker.count }}
                </button>
              }
            </div>
          }
          @for (group of groups(); track group.group) {
            <details class="area" open>
              <summary class="label">{{ group.group }} · {{ group.rows.length }}</summary>
              @if (wide()) {
                <table class="table">
                  <thead>
                    <tr>
                      <th scope="col">
                        <span class="visually-hidden">{{ 'gyms.stock.check' | translate }}</span>
                      </th>
                      <th scope="col">{{ 'gyms.equipment.column.name' | translate }}</th>
                      <th scope="col">{{ 'gyms.equipment.quantityLabel' | translate }}</th>
                      <th scope="col">{{ 'gyms.equipment.weightMin' | translate }}</th>
                      <th scope="col">{{ 'gyms.equipment.weightMax' | translate }}</th>
                    </tr>
                  </thead>
                  <tbody>
                    @for (row of group.rows; track row.key) {
                      <tr [class.checked]="row.checked">
                        <td>
                          <input
                            type="checkbox"
                            class="box"
                            [checked]="row.checked"
                            [attr.aria-label]="row.model.name"
                            [attr.data-testid]="'stock-' + row.key"
                            (change)="toggle(row.key)"
                          />
                        </td>
                        <td>
                          <span class="model">
                            <gp-equipment-pictogram
                              [typeId]="row.model.typeId"
                              [deviceTypeId]="row.model.deviceTypeId"
                            />
                            <span class="text">
                              <span class="name">{{ row.model.name }}</span>
                              <span class="sub">{{ rowText(row) }}</span>
                            </span>
                          </span>
                        </td>
                        <td>
                          @if (row.checked) {
                            <gp-number-input
                              compact
                              [label]="
                                'gyms.equipment.quantityOf' | translate: { name: row.model.name }
                              "
                              [unit]="'gyms.equipment.quantityUnit' | translate"
                              [min]="1"
                              [max]="maxQuantity"
                              [value]="row.values.quantity ?? 1"
                              (valueChange)="setQuantity(row.key, $event)"
                            />
                          }
                        </td>
                        @for (field of rangeFields; track field) {
                          <td>
                            @if (row.checked) {
                              <input
                                class="gp-input cell"
                                type="number"
                                inputmode="decimal"
                                min="0"
                                step="0.25"
                                [attr.aria-label]="
                                  (field === 'weightMin'
                                    ? 'gyms.equipment.weightMin'
                                    : 'gyms.equipment.weightMax'
                                  ) | translate
                                "
                                [value]="weight(row, field) ?? ''"
                                (change)="setWeight(row.key, field, $any($event.target).value)"
                              />
                            }
                          </td>
                        }
                      </tr>
                    }
                  </tbody>
                </table>
              } @else {
                <ul class="rows">
                  @for (row of group.rows; track row.key) {
                    <li class="row" [class.checked]="row.checked">
                      <label class="check">
                        <input
                          type="checkbox"
                          class="box"
                          [checked]="row.checked"
                          [attr.data-testid]="'stock-' + row.key"
                          (change)="toggle(row.key)"
                        />
                        <gp-equipment-pictogram
                          [typeId]="row.model.typeId"
                          [deviceTypeId]="row.model.deviceTypeId"
                        />
                        <span class="text">
                          <span class="name">{{ row.model.name }}</span>
                          <span class="sub">{{ rowText(row) }}</span>
                        </span>
                      </label>
                      @if (row.checked) {
                        <gp-number-input
                          class="quantity"
                          compact
                          [label]="
                            'gyms.equipment.quantityOf' | translate: { name: row.model.name }
                          "
                          [unit]="'gyms.equipment.quantityUnit' | translate"
                          [min]="1"
                          [max]="maxQuantity"
                          [value]="row.values.quantity ?? 1"
                          (valueChange)="setQuantity(row.key, $event)"
                        />
                      }
                    </li>
                  }
                </ul>
              }
              <button gpButton="text" type="button" (click)="addOther(group.group)">
                <gp-icon name="plus" />{{ 'gyms.checklist.addOther' | translate }}
              </button>
            </details>
          } @empty {
            <gp-empty-state
              icon="location"
              [title]="'gyms.stock.emptyTitle' | translate"
              [text]="'gyms.stock.empty' | translate"
            />
            <button gpButton="secondary" type="button" (click)="addOther(null)">
              <gp-icon name="plus" />{{ 'gyms.checklist.addOther' | translate }}
            </button>
          }
        </section>
        @if (wide()) {
          <aside class="preview" aria-labelledby="stock-preview">
            <h3 id="stock-preview" class="label">{{ 'gyms.page.tabExercises' | translate }}</h3>
            <gp-executable-list [gymId]="id()" [items]="chosenItems()" [preview]="true" />
          </aside>
        }
      </div>
      <div class="footer">
        <button
          gpButton="primary"
          type="button"
          data-testid="stock-done"
          [disabled]="busy()"
          (click)="done()"
        >
          {{ 'gyms.new.done' | translate }}
        </button>
      </div>
    } @else if (unavailable()) {
      <gp-empty-state
        icon="cloud-off"
        [title]="'gyms.stock.unavailableTitle' | translate"
        [text]="'gyms.stock.unavailable' | translate"
      />
      <button gpButton="secondary" type="button" (click)="toTemplate()">
        {{ 'gyms.makers.unknown' | translate }}
      </button>
    } @else {
      <gp-skeleton />
    }
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
    }

    .step,
    .label {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .sub,
    .hint {
      display: block;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .counter {
      color: var(--gp-color-action-text);
      font-weight: 600;
    }

    .layout {
      display: grid;
      gap: var(--gp-space-6);
    }

    .layout.wide {
      grid-template-columns: 3fr 2fr;
    }

    .main,
    .preview {
      display: grid;
      align-content: start;
      gap: var(--gp-space-3);
      min-width: 0;
    }

    .chips {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }

    .area {
      display: grid;
      gap: var(--gp-space-2);
    }

    .area summary {
      display: flex;
      align-items: center;
      min-height: var(--gp-touch-min);
      cursor: pointer;
    }

    .rows {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .row {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--gp-space-3);
      padding: var(--gp-space-3) var(--gp-space-4);
      border: 1px solid transparent;
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface);
    }

    .row.checked,
    tr.checked td {
      border-color: var(--gp-color-action);
    }

    .check {
      --gp-pictogram-size: 36px;
      display: flex;
      flex: 1 1 12rem;
      align-items: center;
      gap: var(--gp-space-3);
      min-height: var(--gp-touch-min);
      cursor: pointer;
    }

    /* Großes Kontrollkästchen (Touch-Ziel) */
    .box {
      flex: none;
      width: 28px;
      height: 28px;
      accent-color: var(--gp-color-action);
    }

    .model {
      --gp-pictogram-size: 36px;
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
    }

    .text {
      display: grid;
      min-width: 0;
    }

    .name {
      font: var(--gp-text-title-m);
      overflow-wrap: anywhere;
    }

    .quantity {
      flex: none;
    }

    .table {
      width: 100%;
      border-collapse: collapse;
    }

    .table th {
      font: var(--gp-text-label);
      color: var(--gp-color-text-muted);
      text-align: start;
      padding: var(--gp-space-1) var(--gp-space-2);
    }

    .table td {
      padding: var(--gp-space-2);
      border-bottom: 1px solid var(--gp-color-outline);
      vertical-align: middle;
    }

    .cell {
      width: 6rem;
    }

    .visually-hidden {
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip-path: inset(50%);
      white-space: nowrap;
    }

    .footer {
      position: sticky;
      bottom: 0;
      display: flex;
      justify-content: flex-end;
      padding: var(--gp-space-3) 0;
      background: var(--gp-color-ground);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class GymStock {
  private readonly stock = inject(GymStockService);
  private readonly equipment = inject(EquipmentStore);
  private readonly gyms = inject(GymStore);
  private readonly catalog = inject(EquipmentCatalogService);
  private readonly executability = inject(ExecutabilityService);
  private readonly sheets = inject(SheetService);
  private readonly backStack = inject(BackStackService);
  private readonly router = inject(Router);
  private readonly toast = inject(ToastService);
  private readonly translate = inject(TranslateService);
  private readonly format = inject(FormatService);
  private readonly text = inject(EquipmentText);
  protected readonly offline = inject(ConnectivityService).offline;

  /** Routenparameter. */
  readonly id = input.required<string>();
  /** `?template=`: Abhakliste aus einer Vorlage statt aus den Herstellern. */
  readonly template = input<string | undefined>(undefined);

  protected readonly wide = toSignal(
    inject(BreakpointObserver)
      .observe('(min-width: 900px)')
      .pipe(map((state) => state.matches)),
    { initialValue: false },
  );

  protected readonly maxQuantity = EQUIPMENT_LIMITS.quantity;
  protected readonly rangeFields: readonly WeightField[] = ['weightMin', 'weightMax'];
  protected readonly rows = signal<readonly StockRow[] | null>(null);
  protected readonly unavailable = signal(false);
  protected readonly busy = signal(false);
  protected readonly filter = signal<string | null>(null);
  protected readonly makers = signal<readonly MakerFilter[]>([]);
  protected readonly sourceText = signal<string | null>(null);
  private loading = false;

  protected readonly groups = computed(() => {
    const filter = this.filter();
    const rows = (this.rows() ?? []).filter(
      (row) => filter === null || row.manufacturerId === filter || row.manufacturerId === null,
    );
    return stockGroups(rows);
  });

  /** Abgehakte Zeilen als gedachte Gym-Geräte (Zähler und Vorschau der ausführbaren Übungen). */
  protected readonly chosenItems = computed<GymEquipment[]>(() =>
    (this.rows() ?? [])
      .filter((row) => row.checked)
      .map((row) => ({
        id: row.key,
        ...adoptedEquipment(this.id(), row.model, row.values),
      })),
  );

  protected readonly countText = computed(() => {
    const items = this.chosenItems();
    const devices = items.length;
    const deviceText =
      devices === 1
        ? this.t('gyms.checklist.countOne')
        : this.t('gyms.checklist.count', { count: devices });
    const executable = this.executability.preview(items, this.id());
    if (executable === null) return deviceText;
    return `${deviceText} · ${
      executable.length === 1
        ? this.t('gyms.setup.exercisesOne')
        : this.t('gyms.setup.exercises', { count: executable.length })
    }`;
  });

  constructor() {
    effect(() => {
      const id = this.id();
      const template = this.template();
      // Der Katalog kann nach dem ersten Lesen noch eintreffen (erster Start)
      const catalog = this.catalog.catalog();
      untracked(() => {
        if (this.rows() === null && !this.loading) void this.load(id, template, catalog !== null);
      });
    });
  }

  protected rowText(row: StockRow): string {
    const parts: string[] = [];
    if (row.typeName) parts.push(row.typeName);
    const range = this.text.range(row.model);
    parts.push(range || this.t('gyms.checklist.noRange'));
    if (row.discontinued) parts.push(this.t('gyms.stock.discontinued'));
    return parts.join(' · ');
  }

  protected weight(row: StockRow, field: WeightField): number | null {
    const value = row.values[field];
    return value === undefined ? row.model[field] : value;
  }

  protected toggle(key: string): void {
    this.update(key, (row) => ({ ...row, checked: !row.checked }));
  }

  protected setQuantity(key: string, quantity: number): void {
    this.update(key, (row) => ({ ...row, values: { ...row.values, quantity } }));
  }

  protected setWeight(key: string, field: WeightField, raw: string): void {
    const value = raw === '' ? null : Number(raw);
    if (value !== null && (!Number.isFinite(value) || value < 0)) return;
    this.update(key, (row) => ({ ...row, values: { ...row.values, [field]: value } }));
  }

  /** „Anderes Gerät hinzufügen“: Auswahl wie beim Einrichten, kommt abgehakt in den Bereich. */
  protected async addOther(group: string | null): Promise<void> {
    const areas = [...new Set((this.rows() ?? []).map((row) => row.group))];
    const result = await this.sheets.open<EquipmentAddResult, EquipmentAddData>(EquipmentAddSheet, {
      label: this.t('gyms.checklist.addOther'),
      data: { gymId: this.id(), area: group, mode: 'pick', areas },
    }).result;
    if (result?.kind === 'picked')
      for (const item of result.items) this.append(item.model, item.values, group);
    if (result?.kind === 'new')
      this.toast.show(this.t('gyms.checklist.newLater', { name: result.name }));
  }

  protected async toTemplate(): Promise<void> {
    await this.router.navigate(['/gyms', this.id(), 'template'], { replaceUrl: true });
  }

  protected async done(): Promise<void> {
    const chosen = (this.rows() ?? []).filter((row) => row.checked);
    this.busy.set(true);
    try {
      if (chosen.length === 0) {
        await this.router.navigate(['/gyms', this.id(), 'setup'], { replaceUrl: true });
        return;
      }
      const result = await this.equipment.adoptAll(
        this.id(),
        chosen.map((row) => ({
          model: row.model,
          values: { ...row.values, area: blankToNull(row.values.area ?? row.group) },
        })),
      );
      if (result.kind === 'queued')
        this.toast.show(this.t('gyms.checklist.queued', { count: result.adopted }));
      else
        this.toast.show(
          this.t(result.failed > 0 ? 'gyms.checklist.copiedFailed' : 'gyms.checklist.copied', {
            count: result.adopted,
            failed: result.failed,
          }),
        );
      const choice = await this.sheets.open<FinishChoice>(FinishSheet, {
        label: this.t('gyms.new.finishTitle'),
      }).result;
      if (choice === 'home') await this.gyms.setHomeGym(this.id());
      if (choice === 'favorite') await this.gyms.toggleFavorite(this.id());
      await this.backStack.beforeNavigation();
      await this.router.navigate(['/gyms', this.id()], { replaceUrl: true });
    } catch {
      this.toast.show(this.t('gyms.stock.failed'));
    } finally {
      this.busy.set(false);
    }
  }

  private append(model: EquipmentModel, values: EquipmentValues, group: string | null): void {
    const row: StockRow = {
      key: crypto.randomUUID(),
      model,
      group: blankToNull(values.area) ?? group ?? this.t('gyms.equipment.noArea'),
      manufacturerId: null,
      typeName: null,
      discontinued: false,
      checked: true,
      values,
    };
    this.rows.update((rows) => [...(rows ?? []), row]);
  }

  private update(key: string, change: (row: StockRow) => StockRow): void {
    this.rows.update((rows) => (rows ?? []).map((row) => (row.key === key ? change(row) : row)));
  }

  private async load(
    id: string,
    templateId: string | undefined,
    catalogReady: boolean,
  ): Promise<void> {
    this.loading = true;
    try {
      await this.fill(id, templateId, catalogReady);
    } finally {
      this.loading = false;
    }
  }

  private async fill(
    id: string,
    templateId: string | undefined,
    catalogReady: boolean,
  ): Promise<void> {
    this.unavailable.set(false);
    const language = this.format.language();
    if (templateId) {
      const catalog = this.catalog.catalog();
      const template = catalog?.templates?.find((item) => item.id === templateId);
      if (!catalog || !template) {
        if (catalogReady || this.offline()) this.unavailable.set(true);
        return;
      }
      this.sourceText.set(
        this.t('gyms.stock.template', {
          name: localized(template.nameDe, template.nameEn, language),
        }),
      );
      this.rows.set(templateRows(template, catalog, language));
      return;
    }
    const assigned = await this.stock.manufacturers(id).catch(() => null);
    if (id !== this.id()) return;
    if (!assigned || assigned.assigned.length === 0) {
      this.unavailable.set(true);
      return;
    }
    const rows: StockRow[] = [];
    const makers: MakerFilter[] = [];
    for (const maker of assigned.assigned) {
      const models = await this.stock.models(maker.id).catch(() => null);
      if (!models) continue;
      const list = manufacturerRows(
        maker.id,
        models.name,
        models.models,
        this.catalog.catalog(),
        language,
        (kind) => this.t(`gyms.type.${kind}`),
      );
      rows.push(...list);
      makers.push({ id: maker.id, name: maker.name, count: list.length });
    }
    if (id !== this.id()) return;
    if (makers.length === 0) {
      this.unavailable.set(true);
      return;
    }
    this.sourceText.set(
      this.t('gyms.stock.makers', { names: makers.map((maker) => maker.name).join(', ') }),
    );
    this.makers.set(makers);
    this.rows.set(rows);
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
