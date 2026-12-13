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

import {
  EQUIPMENT_LIMITS,
  type EquipmentModel,
  type EquipmentValues,
  type GymEquipment,
  blankToNull,
  modelOf,
} from '../../core/gyms/equipment';
import { type ChecklistEntry, EquipmentStore } from '../../core/gyms/equipment.service';
import { GymStore } from '../../core/gyms/gym.service';
import { BackStackService } from '../../core/navigation/back-stack.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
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
import { type UncheckedChoice, UncheckedSheet } from './unchecked-sheet';

interface Row extends ChecklistEntry {
  readonly name: string;
  readonly area: string | null;
  /** Wirksame Werte am Quell-Gerät, für die Anzeige. */
  readonly weightMin: number | null;
  readonly weightMax: number | null;
}

/**
 * Bildschirm `GymAbhakliste` (#84, FA-GYM-07): der Bestand des Quell-Gyms nach Bereichen als zuklappbare Abschnitte;
 * jede Zeile mit großem Kontrollkästchen, der Zahlenwähler für die Anzahl erscheint erst nach dem Abhaken. Abhaken
 * bestätigt ein Gerät. Oben „18 Geräte ausgewählt“, live; am Ende jedes Bereichs „Anderes Gerät hinzufügen“; unten
 * fest „Fertig“. Bei „Fertig“ entscheidet die Person, ob nicht abgehakte Geräte wegfallen oder „ungeprüft“ bleiben;
 * alles geht als eine Sammelpflege an den Server (`EquipmentStore.applyChecklist`).
 */
@Component({
  selector: 'gp-gym-checklist',
  imports: [Button, EmptyState, EquipmentPictogramTile, Icon, NumberInput, Skeleton, TranslatePipe],
  template: `
    <p class="step">{{ 'gyms.checklist.step' | translate }}</p>
    <h2 class="title">{{ 'gyms.checklist.title' | translate }}</h2>
    @if (sourceName(); as name) {
      <p class="sub">{{ 'gyms.checklist.source' | translate: { name } }}</p>
    }
    @if (rows(); as list) {
      <p class="counter" role="status" data-testid="checklist-count">{{ countText() }}</p>
      @if (offline()) {
        <p class="hint" role="note">{{ 'gyms.checklist.offline' | translate }}</p>
      }
      @for (group of groups(); track group.area ?? '') {
        <details class="area" open>
          <summary class="label">
            {{ group.area ?? ('gyms.equipment.noArea' | translate) }} · {{ group.rows.length }}
          </summary>
          <ul class="rows" [class.wide]="wide()">
            @for (row of group.rows; track row.key) {
              <li class="row" [class.checked]="row.checked">
                <label class="check">
                  <input
                    type="checkbox"
                    [checked]="row.checked"
                    [attr.data-testid]="'checklist-' + row.key"
                    (change)="toggle(row.key)"
                  />
                  <gp-equipment-pictogram
                    [typeId]="row.model.typeId"
                    [deviceTypeId]="row.model.deviceTypeId"
                  />
                  <span class="text">
                    <span class="name">{{ row.name }}</span>
                    <span class="sub">{{
                      text.range(row) || ('gyms.checklist.noRange' | translate)
                    }}</span>
                  </span>
                </label>
                @if (row.checked) {
                  <gp-number-input
                    class="quantity"
                    compact
                    [label]="'gyms.equipment.quantityOf' | translate: { name: row.name }"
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
          <button gpButton="text" type="button" (click)="addOther(group.area)">
            <gp-icon name="plus" />{{ 'gyms.checklist.addOther' | translate }}
          </button>
        </details>
      } @empty {
        <gp-empty-state
          icon="location"
          [title]="'gyms.checklist.emptyTitle' | translate"
          [text]="'gyms.checklist.empty' | translate"
        />
        <button gpButton="secondary" type="button" (click)="addOther(null)">
          <gp-icon name="plus" />{{ 'gyms.checklist.addOther' | translate }}
        </button>
      }
      <div class="footer">
        <button
          gpButton="primary"
          type="button"
          data-testid="checklist-done"
          [disabled]="busy()"
          (click)="done()"
        >
          {{ 'gyms.checklist.done' | translate }}
        </button>
      </div>
    } @else if (unavailable()) {
      <gp-empty-state
        icon="cloud-off"
        [title]="'gyms.checklist.unavailableTitle' | translate"
        [text]="'gyms.checklist.unavailable' | translate"
      />
    } @else {
      <gp-skeleton />
    }
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
      max-width: 56rem;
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
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .counter {
      color: var(--gp-color-action-text);
      font-weight: 600;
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

    .rows.wide {
      grid-template-columns: repeat(2, minmax(0, 1fr));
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

    .row.checked {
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
    .check input {
      flex: none;
      width: 28px;
      height: 28px;
      accent-color: var(--gp-color-action);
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
export class GymChecklist {
  private readonly store = inject(EquipmentStore);
  private readonly gyms = inject(GymStore);
  private readonly sheets = inject(SheetService);
  private readonly backStack = inject(BackStackService);
  private readonly router = inject(Router);
  private readonly toast = inject(ToastService);
  private readonly translate = inject(TranslateService);
  protected readonly text = inject(EquipmentText);
  protected readonly offline = inject(ConnectivityService).offline;

  /** Routenparameter: neues Gym und Vorlage. */
  readonly id = input.required<string>();
  readonly sourceId = input.required<string>();

  protected readonly wide = toSignal(
    inject(BreakpointObserver)
      .observe('(min-width: 900px)')
      .pipe(map((state) => state.matches)),
    { initialValue: false },
  );

  protected readonly maxQuantity = EQUIPMENT_LIMITS.quantity;
  protected readonly rows = signal<readonly Row[] | null>(null);
  protected readonly unavailable = signal(false);
  protected readonly busy = signal(false);
  protected readonly sourceName = signal<string | null>(null);

  protected readonly groups = computed(() => {
    const areas = new Map<string | null, Row[]>();
    for (const row of this.rows() ?? []) areas.set(row.area, [...(areas.get(row.area) ?? []), row]);
    return [...areas.entries()]
      .sort(([a], [b]) => (a === null ? 1 : b === null ? -1 : a.localeCompare(b)))
      .map(([area, rows]) => ({ area, rows }));
  });

  protected readonly countText = computed(() => {
    const count = (this.rows() ?? []).filter((row) => row.checked).length;
    return count === 1
      ? this.t('gyms.checklist.countOne')
      : this.t('gyms.checklist.count', { count });
  });

  constructor() {
    effect(() => {
      const sourceId = this.sourceId();
      untracked(() => void this.load(sourceId));
    });
  }

  protected toggle(key: string): void {
    this.update(key, (row) => ({ ...row, checked: !row.checked }));
  }

  protected setQuantity(key: string, quantity: number): void {
    this.update(key, (row) => ({ ...row, values: { ...row.values, quantity } }));
  }

  /** „Anderes Gerät hinzufügen“: Auswahl wie beim Einrichten, kommt abgehakt in den Bereich. */
  protected async addOther(area: string | null): Promise<void> {
    const result = await this.sheets.open<EquipmentAddResult, EquipmentAddData>(EquipmentAddSheet, {
      label: this.t('gyms.checklist.addOther'),
      data: {
        gymId: this.id(),
        area,
        mode: 'pick',
        areas: [...new Set((this.rows() ?? []).map((row) => row.area).filter((a) => a !== null))],
      },
    }).result;
    if (result?.kind === 'picked')
      for (const item of result.items) this.append(item.model, item.values);
    if (result?.kind === 'new')
      this.toast.show(this.t('gyms.checklist.newLater', { name: result.name }));
  }

  protected async done(): Promise<void> {
    const rows = this.rows() ?? [];
    let keep = false;
    if (rows.some((row) => row.fromSource && !row.checked)) {
      const choice = await this.sheets.open<UncheckedChoice>(UncheckedSheet, {
        label: this.t('gyms.checklist.uncheckedTitle'),
      }).result;
      if (!choice) return;
      keep = choice === 'keep';
    }
    this.busy.set(true);
    try {
      const result = await this.store.applyChecklist(this.id(), this.sourceId(), rows, keep);
      if (result.kind === 'copied')
        this.toast.show(
          this.t(result.failed > 0 ? 'gyms.checklist.copiedFailed' : 'gyms.checklist.copied', {
            count: result.confirmed,
            kept: result.kept,
            failed: result.failed,
          }),
        );
      else this.toast.show(this.t('gyms.checklist.queued', { count: result.adopted }));
      await this.backStack.beforeNavigation();
      await this.router.navigate(['/gyms', this.id(), 'setup'], { replaceUrl: true });
    } catch {
      this.toast.show(this.t('gyms.checklist.failed'));
    } finally {
      this.busy.set(false);
    }
  }

  private append(model: EquipmentModel, values: EquipmentValues): void {
    const row: Row = {
      key: crypto.randomUUID(),
      model,
      values,
      checked: true,
      fromSource: false,
      name: model.name,
      area: blankToNull(values.area),
      weightMin: values.weightMin ?? model.weightMin,
      weightMax: values.weightMax ?? model.weightMax,
    };
    this.rows.update((rows) => [...(rows ?? []), row]);
  }

  private update(key: string, change: (row: Row) => Row): void {
    this.rows.update((rows) => (rows ?? []).map((row) => (row.key === key ? change(row) : row)));
  }

  private async load(sourceId: string): Promise<void> {
    this.unavailable.set(false);
    void this.gyms
      .load(sourceId)
      .then((loaded) => this.sourceName.set(loaded?.gym.name ?? null))
      .catch(() => undefined);
    const items = await this.store.inventoryOf(sourceId).catch(() => null);
    if (sourceId !== this.sourceId()) return;
    if (items === null) {
      this.unavailable.set(true);
      return;
    }
    this.rows.set(items.map(toRow));
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}

/**
 * Zeile aus einem Gerät der Vorlage: Datensatz, Anzahl, Bereich und nur die abweichenden Werte. Nicht abgehakt: Erst
 * das Abhaken bestätigt, dass das Gerät auch hier steht.
 */
function toRow(item: GymEquipment): Row {
  const values: EquipmentValues = {
    quantity: item.quantity,
    area: item.area,
    weightMin: item.weightMinCustom ? item.weightMin : undefined,
    weightMax: item.weightMaxCustom ? item.weightMax : undefined,
    weightStep: item.weightStepCustom ? item.weightStep : undefined,
  };
  return {
    key: item.id,
    model: modelOf(item),
    values,
    checked: false,
    fromSource: true,
    name: item.name,
    area: item.area,
    weightMin: item.weightMin,
    weightMax: item.weightMax,
  };
}
