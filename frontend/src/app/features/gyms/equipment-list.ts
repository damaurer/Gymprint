import {
  ChangeDetectionStrategy,
  Component,
  booleanAttribute,
  computed,
  inject,
  input,
  signal,
} from '@angular/core';
import { NgTemplateOutlet } from '@angular/common';
import { RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import {
  EQUIPMENT_LIMITS,
  type EquipmentStatus,
  type GymEquipment,
  groupByArea,
} from '../../core/gyms/equipment';
import { EquipmentStore, type LocalEquipmentState } from '../../core/gyms/equipment.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { List } from '../../shared/ui/list/list';
import { Menu, MenuItem, MenuTrigger } from '../../shared/ui/menu/menu';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { EquipmentPictogramTile } from './equipment-pictogram';
import { EquipmentText } from './equipment-text';
import { GymBadge } from './gym-badge';

/** Ab dieser Strecke nach links gilt eine Bewegung auf einer Zeile als Wischen (px). */
const SWIPE_DISTANCE = 56;

/**
 * Geräteliste eines Gyms (#84, docs/04 §5.18): nach Bereichen, je Gerät Anzahl und Gewichtsbereich, Kennzeichen
 * „ungeprüft“ mit „Stimmt“ (ein Tippen, FR-20), „Übungen fehlen“, Status und offene Übertragung. Wischen nach links
 * bietet „Defekt“ und „Nicht mehr da“, dasselbe steht im Zeilenmenü; Antippen öffnet `GeraetBearbeiten`. Ab Tablet
 * (`wide`) eine Tabelle, in der die Anzahl direkt geändert wird (Pfeiltasten wechseln die Zeile, Enter speichert).
 * Bei „Nur ansehen“ eines mitgenutzten Homegyms (`reportOnly`, #89) bleibt nur das Melden von „Defekt“.
 */
@Component({
  selector: 'gp-equipment-list',
  imports: [
    Button,
    EquipmentPictogramTile,
    GymBadge,
    Icon,
    List,
    Menu,
    MenuItem,
    MenuTrigger,
    NgTemplateOutlet,
    RouterLink,
    TranslatePipe,
  ],
  template: `
    @for (group of groups(); track group.area ?? '') {
      <section class="area" [attr.aria-labelledby]="headingId(group.area)">
        <h3 class="label" [id]="headingId(group.area)">
          {{ group.area ?? ('gyms.equipment.noArea' | translate) }} · {{ group.items.length }}
        </h3>
        @if (wide()) {
          <table class="table" data-testid="equipment-table">
            <thead>
              <tr>
                <th scope="col">{{ 'gyms.equipment.column.name' | translate }}</th>
                <th scope="col">{{ 'gyms.equipment.column.quantity' | translate }}</th>
                <th scope="col">{{ 'gyms.equipment.column.weight' | translate }}</th>
                <th scope="col">{{ 'gyms.equipment.column.status' | translate }}</th>
                <th scope="col">
                  <span class="gp-sr-only">{{ 'gyms.equipment.column.actions' | translate }}</span>
                </th>
              </tr>
            </thead>
            <tbody>
              @for (item of group.items; track item.id) {
                <tr>
                  <th scope="row">
                    <span class="name-cell">
                      <gp-equipment-pictogram
                        [typeId]="item.typeId"
                        [deviceTypeId]="item.deviceTypeId"
                      />
                      <a
                        class="name"
                        [routerLink]="
                          reportOnly() ? null : ['/gyms', gymId(), 'equipment', item.id]
                        "
                        >{{ item.name }}</a
                      >
                    </span>
                  </th>
                  <td>
                    @if (editable()) {
                      <input
                        class="gp-input cell"
                        type="text"
                        inputmode="numeric"
                        maxlength="3"
                        data-quantity-cell
                        [attr.aria-label]="
                          'gyms.equipment.quantityOf' | translate: { name: item.name }
                        "
                        [value]="item.quantity"
                        (keydown)="cellKey($event, item)"
                        (change)="setQuantity(item, $any($event.target).value)"
                      />
                    } @else {
                      {{ item.quantity }}
                    }
                  </td>
                  <td>{{ text.range(item) || '–' }}</td>
                  <td>
                    <span class="badges">
                      <ng-container *ngTemplateOutlet="badges; context: { $implicit: item }" />
                    </span>
                  </td>
                  <td class="actions">
                    <ng-container *ngTemplateOutlet="actions; context: { $implicit: item }" />
                  </td>
                </tr>
              }
            </tbody>
          </table>
        } @else {
          <ul gpList>
            @for (item of group.items; track item.id) {
              <li
                class="row"
                [class.swiped]="swiped() === item.id"
                [attr.data-testid]="'equipment-' + item.id"
                (pointerdown)="swipeStart($event)"
                (pointerup)="swipeEnd($event, item)"
                (pointercancel)="swipeX = null"
              >
                <gp-equipment-pictogram [typeId]="item.typeId" [deviceTypeId]="item.deviceTypeId" />
                <a
                  class="main"
                  [routerLink]="reportOnly() ? null : ['/gyms', gymId(), 'equipment', item.id]"
                >
                  <span class="name">{{ item.name }}</span>
                  <span class="sub">{{ text.summary(item) }}</span>
                  <span class="badges">
                    <ng-container *ngTemplateOutlet="badges; context: { $implicit: item }" />
                  </span>
                </a>
                @if (swiped() === item.id && (editable() || reportOnly())) {
                  <span class="swipe-actions">
                    <button gpButton="secondary" type="button" (click)="report(item, 'defective')">
                      {{ 'gyms.equipment.status.defective' | translate }}
                    </button>
                    @if (editable()) {
                      <button gpButton="secondary" type="button" (click)="report(item, 'removed')">
                        {{ 'gyms.equipment.status.removed' | translate }}
                      </button>
                    }
                  </span>
                } @else {
                  <ng-container *ngTemplateOutlet="actions; context: { $implicit: item }" />
                }
              </li>
            }
          </ul>
        }
      </section>
    }

    <ng-template #badges let-item>
      @if (text.unchecked(item)) {
        <gp-gym-badge kind="warning">{{ 'gyms.equipment.unverified' | translate }}</gp-gym-badge>
      }
      @if (item.exercisesMissing) {
        <gp-gym-badge kind="warning">{{
          'gyms.equipment.exercisesMissing' | translate
        }}</gp-gym-badge>
      }
      @if (item.status !== 'available') {
        <gp-gym-badge kind="blocked">{{
          'gyms.equipment.status.' + item.status | translate
        }}</gp-gym-badge>
      } @else if (item.pendingByOthers && item.pendingStatus) {
        <gp-gym-badge kind="warning" [attr.title]="text.report(item)">{{
          'gyms.equipment.pendingBadge' | translate
        }}</gp-gym-badge>
      }
      @if (states().get(item.id); as state) {
        <gp-gym-badge [kind]="state.kind === 'rejected' ? 'blocked' : 'local'">{{
          'gyms.equipment.local.' + state.kind | translate
        }}</gp-gym-badge>
      }
    </ng-template>

    <ng-template #actions let-item>
      @if (editable() || reportOnly()) {
        @if (states().get(item.id); as state) {
          @if (state.kind === 'rejected') {
            <button gpButton="text" type="button" (click)="discard(state)">
              {{ 'gyms.equipment.local.discard' | translate }}
            </button>
          }
        }
        @if (editable() && text.unchecked(item)) {
          <button
            gpButton="secondary"
            type="button"
            data-testid="equipment-confirm"
            [attr.aria-label]="'gyms.equipment.confirmOf' | translate: { name: item.name }"
            (click)="confirm(item)"
          >
            <gp-icon name="check" />{{ 'gyms.equipment.confirm' | translate }}
          </button>
        }
        <button
          gpButton="icon"
          type="button"
          [gpMenuTriggerFor]="menu"
          [attr.aria-label]="'gyms.equipment.menuOf' | translate: { name: item.name }"
        >
          <gp-icon name="more-vertical" />
        </button>
        <ng-template #menu>
          <div gpMenu>
            @if (item.status !== 'available') {
              <button gpMenuItem type="button" (triggered)="report(item, 'available')">
                {{ 'gyms.equipment.status.available' | translate }}
              </button>
            }
            @if (item.status !== 'defective') {
              <button gpMenuItem type="button" (triggered)="report(item, 'defective')">
                {{ 'gyms.equipment.status.defective' | translate }}
              </button>
            }
            @if (editable()) {
              <button gpMenuItem type="button" (triggered)="report(item, 'removed')">
                {{ 'gyms.equipment.status.removed' | translate }}
              </button>
            }
            @if (editable() && item.unverified) {
              <button gpMenuItem type="button" (triggered)="remove(item)">
                {{ 'gyms.equipment.remove' | translate }}
              </button>
            }
          </div>
        </ng-template>
      }
    </ng-template>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-4);
    }

    .area {
      display: grid;
      gap: var(--gp-space-2);
    }

    .label {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }

    .row {
      touch-action: pan-y;
    }

    .main {
      display: grid;
      flex: 1;
      min-width: 0;
      gap: 2px;
      color: inherit;
      text-decoration: none;
    }

    .name {
      font: var(--gp-text-title-m);
      color: var(--gp-color-text);
      overflow-wrap: anywhere;
    }

    .sub {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .badges {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }

    .badges:empty {
      display: none;
    }

    .swipe-actions {
      display: flex;
      gap: var(--gp-space-2);
    }

    .table {
      width: 100%;
      border-collapse: collapse;
    }

    .table th,
    .table td {
      padding: var(--gp-space-2) var(--gp-space-3);
      text-align: start;
      vertical-align: middle;
    }

    .table thead th {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    .table tbody tr:nth-child(odd) {
      background: var(--gp-color-surface);
    }

    .table tbody tr:nth-child(even) {
      background: var(--gp-color-surface-alt);
    }

    .cell {
      width: 6rem;
    }

    .name-cell {
      display: flex;
      min-width: 11rem;
      align-items: center;
      gap: var(--gp-space-3);
      --gp-pictogram-size: 36px;
    }

    .actions {
      white-space: nowrap;
      text-align: end;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class EquipmentList {
  private readonly store = inject(EquipmentStore);
  private readonly toast = inject(ToastService);
  private readonly translate = inject(TranslateService);
  protected readonly text = inject(EquipmentText);

  readonly gymId = input.required<string>();
  readonly items = input.required<readonly GymEquipment[]>();
  /** Pflegeaktionen anbieten (nicht bei gesperrten Gyms). */
  readonly editable = input(true, { transform: booleanAttribute });
  /**
   * Nur melden (#89, mitgenutztes Homegym mit „Nur ansehen“): „Defekt“ und „Wieder verfügbar“, sonst nichts, auch
   * keine Bearbeitungsseite. `editable` ist dann aus.
   */
  readonly reportOnly = input(false, { transform: booleanAttribute });
  /** Tabelle ab Tablet. */
  readonly wide = input(false, { transform: booleanAttribute });

  private readonly maxQuantity = EQUIPMENT_LIMITS.quantity;
  protected readonly groups = computed(() => groupByArea(this.items()));
  protected readonly states = this.store.localStates;
  protected readonly swiped = signal<string | null>(null);
  protected swipeX: number | null = null;

  protected headingId(area: string | null): string {
    return `equipment-area-${this.gymId()}-${encodeURIComponent(area ?? '')}`;
  }

  protected async confirm(item: GymEquipment): Promise<void> {
    await this.store.confirm(item);
    this.toast.show(this.t('gyms.equipment.confirmed', { name: item.name }));
  }

  protected async report(item: GymEquipment, status: EquipmentStatus): Promise<void> {
    this.swiped.set(null);
    if (status === 'removed' && item.unverified) return this.remove(item);
    await this.store.report(item, status);
    this.toast.show(this.t(`gyms.equipment.reported.${status}`, { name: item.name }));
  }

  protected async remove(item: GymEquipment): Promise<void> {
    await this.store.remove(item);
    this.toast.show(this.t('gyms.equipment.removed', { name: item.name }));
  }

  protected discard(state: LocalEquipmentState): void {
    if (state.kind === 'rejected') void this.store.discard(state.conflictId);
  }

  protected async setQuantity(item: GymEquipment, raw: string): Promise<void> {
    const quantity = Math.round(Number(raw));
    if (!Number.isFinite(quantity) || quantity < 1 || quantity > this.maxQuantity) return;
    if (quantity === item.quantity) return;
    await this.store.update(item, { quantity });
  }

  /** Pfeil hoch und runter wechseln zur Anzahl der Nachbarzeile, Enter speichert. */
  protected cellKey(event: KeyboardEvent, item: GymEquipment): void {
    const input = event.target as HTMLInputElement;
    if (event.key === 'Enter') {
      event.preventDefault();
      void this.setQuantity(item, input.value);
      return;
    }
    if (event.key !== 'ArrowUp' && event.key !== 'ArrowDown') return;
    event.preventDefault();
    const cells = [
      ...(
        input.closest('gp-equipment-list') ?? input.ownerDocument
      ).querySelectorAll<HTMLInputElement>('input[data-quantity-cell]'),
    ];
    const next = cells[cells.indexOf(input) + (event.key === 'ArrowDown' ? 1 : -1)];
    next?.focus();
  }

  protected swipeStart(event: PointerEvent): void {
    this.swipeX = event.pointerType === 'mouse' ? null : event.clientX;
  }

  protected swipeEnd(event: PointerEvent, item: GymEquipment): void {
    if (this.swipeX === null) return;
    const dx = event.clientX - this.swipeX;
    this.swipeX = null;
    if (dx <= -SWIPE_DISTANCE) this.swiped.set(item.id);
    else if (dx >= SWIPE_DISTANCE && this.swiped() === item.id) this.swiped.set(null);
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
