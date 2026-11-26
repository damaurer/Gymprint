import { ChangeDetectionStrategy, Component, computed, inject, input, output } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { LocaleService } from '../../../core/i18n/locale.service';
import { kgToUnit, unitToKg } from '../../../core/format/weight';
import type { SetTemplate } from '../../../core/plans/plan';
import { fieldMax, fieldMin, type SetField, type SetRow } from '../../../core/plans/set-fields';
import { Icon } from '../../../shared/icon/icon';
import { parseNumberInput } from '../../../shared/ui/number-input/number-input';
import { fieldKey, type SetCardContext } from './set-card';

/** Eine Zeile der Tabelle: ein Satz bzw. eine Seite eines einseitigen Satzes. */
interface TableLine {
  readonly index: number;
  readonly side?: 'left' | 'right';
  readonly set: SetTemplate;
  readonly first: boolean;
  readonly span: number;
}

/** Änderung einer Zelle; `side` fehlt bei Sätzen ohne Seiten. */
export interface SetTableChange {
  readonly index: number;
  readonly side?: 'left' | 'right';
  readonly set: SetTemplate;
}

/**
 * Sätze als Tabelle mit direkt editierbaren Zellen (Konfigurator ab Tablet, docs/04 §5.6). Leere Zellen in optionalen
 * Spalten bleiben leer; ein Pflichtwert springt beim Leeren auf den alten Wert zurück. Einseitig hat jeder Satz eine
 * Zeile je Seite, die Pause steht auf der rechten Seite.
 */
@Component({
  selector: 'gp-set-table',
  imports: [Icon, TranslatePipe],
  template: `
    <table class="table" data-testid="set-table">
      <caption class="gp-sr-only">
        {{
          'plans.config.tableCaption' | translate
        }}
      </caption>
      <thead>
        <tr>
          <th scope="col">{{ 'plans.config.set' | translate }}</th>
          @if (unilateral()) {
            <th scope="col">{{ 'plans.config.side' | translate }}</th>
          }
          @for (field of fields(); track field) {
            <th scope="col">
              {{ fieldKey(field, context().type, 'label') | translate }}
              <span class="unit">{{ unit(field) }}</span>
            </th>
          }
          <th scope="col">
            <span class="gp-sr-only">{{ 'plans.config.actions' | translate }}</span>
          </th>
        </tr>
      </thead>
      <tbody>
        @for (line of lines(); track line.index + (line.side ?? '')) {
          <tr [class.pair]="line.side === 'right'">
            @if (line.first) {
              <th scope="row" [attr.rowspan]="line.span">
                {{ 'plans.config.setNumber' | translate: { number: line.index + 1 } }}
              </th>
            }
            @if (line.side) {
              <td class="side">{{ 'plans.config.sideValue.' + line.side | translate }}</td>
            }
            @for (field of fields(); track field) {
              <td>
                @if (field === 'restSeconds' && line.side === 'left') {
                  <span class="none" aria-hidden="true">–</span>
                } @else {
                  <input
                    class="cell gp-num"
                    type="text"
                    size="5"
                    inputmode="decimal"
                    autocomplete="off"
                    [attr.aria-label]="cellLabel(line, field)"
                    [value]="cellValue(line.set, field)"
                    (change)="commit(line, field, $any($event.target))"
                    (keydown.enter)="$any($event.target).blur()"
                  />
                }
              </td>
            }
            @if (line.first) {
              <td class="actions" [attr.rowspan]="line.span">
                <button
                  type="button"
                  class="action"
                  [disabled]="full()"
                  [attr.aria-label]="'plans.config.copySet' | translate: { number: line.index + 1 }"
                  (click)="copyRequest.emit(line.index)"
                >
                  <gp-icon name="copy" />
                </button>
                <button
                  type="button"
                  class="action"
                  [disabled]="lines().length <= line.span"
                  [attr.aria-label]="
                    'plans.config.removeSet' | translate: { number: line.index + 1 }
                  "
                  (click)="removeRequest.emit(line.index)"
                >
                  <gp-icon name="trash" />
                </button>
              </td>
            }
          </tr>
        }
      </tbody>
    </table>
  `,
  styles: `
    :host {
      display: block;
      overflow-x: auto;
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface);
    }

    .table {
      width: 100%;
      border-collapse: collapse;
    }

    th,
    td {
      padding: var(--gp-space-2) var(--gp-space-1);
      border-bottom: 1px solid var(--gp-color-outline);
      text-align: start;
      vertical-align: middle;
    }

    thead th {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      white-space: nowrap;
    }

    .unit {
      color: var(--gp-color-text-muted);
      text-transform: none;
    }

    tbody th {
      font-weight: 600;
      white-space: nowrap;
    }

    .side {
      color: var(--gp-color-text-secondary);
    }

    .cell {
      width: 100%;
      min-width: 56px;
      max-width: 112px;
      min-height: var(--gp-touch-min);
      padding: 0 var(--gp-space-2);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-s);
      background: var(--gp-color-surface-alt);
      color: var(--gp-color-text-strong);
      font: var(--gp-text-body);
      font-weight: 600;
    }

    .cell:focus-visible {
      border-color: var(--gp-color-action);
    }

    .none {
      color: var(--gp-color-text-muted);
    }

    .actions {
      width: 1%;
      white-space: nowrap;
    }

    .action {
      display: inline-grid;
      place-items: center;
      width: var(--gp-touch-min);
      height: var(--gp-touch-min);
      border: 0;
      border-radius: var(--gp-radius-s);
      background: none;
      color: var(--gp-color-text-secondary);
      cursor: pointer;
    }

    .action:disabled {
      color: var(--gp-color-text-muted);
      cursor: not-allowed;
    }

    .action:hover:not(:disabled) {
      background: var(--gp-color-action-tint);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SetTable {
  readonly rows = input.required<readonly SetRow[]>();
  /** Spalten der Planübung (Pflicht- und optionale Werte, Dauer/Distanz nach Wahl). */
  readonly fields = input.required<readonly SetField[]>();
  readonly context = input.required<SetCardContext>();
  readonly optional = input.required<readonly SetField[]>();
  /** Keine weiteren Sätze möglich (Grenze 30 Satzvorlagen). */
  readonly full = input(false);
  readonly changed = output<SetTableChange>();
  readonly copyRequest = output<number>();
  readonly removeRequest = output<number>();

  private readonly translate = inject(TranslateService);
  private readonly language = inject(LocaleService).language;
  protected readonly fieldKey = fieldKey;

  protected readonly unilateral = computed(() => this.rows().some((row) => row.right));
  protected readonly lines = computed<TableLine[]>(() =>
    this.rows().flatMap((row, index) =>
      row.right
        ? [
            { index, side: 'left', set: row.left, first: true, span: 2 } as TableLine,
            { index, side: 'right', set: row.right, first: false, span: 2 } as TableLine,
          ]
        : [{ index, set: row.left, first: true, span: 1 } as TableLine],
    ),
  );

  private readonly numbers = computed(
    () =>
      new Intl.NumberFormat(this.language(), {
        maximumFractionDigits: 1,
        useGrouping: false,
      }),
  );

  protected unit(field: SetField): string {
    if (field === 'weightKg') return this.context().unit;
    if (field === 'durationSeconds' || field === 'restSeconds')
      return this.translate.instant('plans.config.timeUnit');
    if (field === 'intensityValue')
      return this.translate.instant(`plans.config.intensityUnit.${this.context().intensityUnit}`);
    if (field === 'distanceMeters') return 'm';
    return '';
  }

  protected cellLabel(line: TableLine, field: SetField): string {
    const set = this.translate.instant('plans.config.setNumber', { number: line.index + 1 });
    const side = line.side
      ? `, ${this.translate.instant('plans.config.sideValue.' + line.side)}`
      : '';
    const label = this.translate.instant(fieldKey(field, this.context().type, 'label'));
    const unit = this.unit(field);
    return `${set}${side}: ${label}${unit ? ` (${unit})` : ''}`;
  }

  protected cellValue(set: SetTemplate, field: SetField): string {
    const value = set[field];
    if (value === undefined) return '';
    if (field === 'weightKg') return this.numbers().format(kgToUnit(value, this.context().unit));
    if (field === 'durationSeconds' || field === 'restSeconds') {
      const seconds = Math.round(value);
      return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
    }
    return this.numbers().format(value);
  }

  protected commit(line: TableLine, field: SetField, target: HTMLInputElement): void {
    const time = field === 'durationSeconds' || field === 'restSeconds';
    const parsed = parseNumberInput(target.value, time ? 'duration' : 'number');
    const next: Record<string, unknown> = { ...line.set };
    if (parsed === null) {
      if (target.value.trim() !== '' || !this.optional().includes(field)) {
        target.value = this.cellValue(line.set, field);
        return;
      }
      delete next[field];
      if (field === 'intensityValue') delete next['intensityUnit'];
    } else {
      const max =
        field === 'weightKg' ? kgToUnit(fieldMax(field), this.context().unit) : fieldMax(field);
      const clamped = Math.min(max, Math.max(fieldMin(field), parsed));
      next[field] =
        field === 'weightKg'
          ? unitToKg(clamped, this.context().unit)
          : field === 'distanceMeters' || field === 'intensityValue'
            ? Math.round(clamped * 10) / 10
            : Math.round(clamped);
      if (field === 'intensityValue') next['intensityUnit'] = this.context().intensityUnit;
    }
    target.value = this.cellValue(next as SetTemplate, field);
    this.changed.emit({ index: line.index, side: line.side, set: next as SetTemplate });
  }
}
