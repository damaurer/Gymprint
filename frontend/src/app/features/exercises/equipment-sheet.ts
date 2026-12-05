import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import {
  SETTING_LIMITS,
  changedEntries,
  cleanEntries,
  type EquipmentEntry,
} from '../../core/exercises/exercise-settings';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Chip } from '../../shared/ui/chip/chip';
import { Field, Input } from '../../shared/ui/form/field';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

export interface EquipmentSheetData {
  /** Name der Übung für den Untertitel. */
  readonly name: string;
  readonly entries: readonly EquipmentEntry[];
  /** Stand vor dem Training: Abweichende Einträge tragen „geändert“. */
  readonly base?: readonly EquipmentEntry[];
}

/** Häufige verstellbare Punkte als Vorschlag (Übersetzung `exercises.equipment.suggest.<key>`). */
const SUGGESTIONS = ['seat', 'backrest', 'grip', 'cable', 'pad'] as const;

/**
 * Geräteeinstellungen einer Übung bearbeiten (#71, FA-SET-EX-02): frei benannte Werte wie „Sitz 5“, je Zeile Name und
 * Wert. Liefert die bereinigte Liste; Abbrechen liefert nichts. Gilt im Training sofort und wird beim Abschluss
 * gespeichert, im Konfigurator und in der Bibliothek sofort.
 */
@Component({
  selector: 'gp-equipment-sheet',
  imports: [Button, Chip, Field, Icon, Input, TranslatePipe],
  template: `
    <h2 class="title">{{ 'exercises.equipment.title' | translate }}</h2>
    <p class="lead">{{ 'exercises.equipment.lead' | translate: { name: data.name } }}</p>
    @if (rows().length === 0) {
      <p class="hint">{{ 'exercises.equipment.empty' | translate }}</p>
    }
    <ul class="rows" role="list">
      @for (row of rows(); track row.key; let index = $index) {
        <li class="row" data-testid="equipment-row">
          <gp-field [label]="'exercises.equipment.name' | translate">
            <input
              gpInput
              type="text"
              data-testid="equipment-name"
              [maxLength]="limit"
              [value]="row.name"
              (input)="edit(index, 'name', $event)"
            />
          </gp-field>
          <gp-field [label]="'exercises.equipment.value' | translate">
            <input
              gpInput
              type="text"
              data-testid="equipment-value"
              [maxLength]="limit"
              [value]="row.value"
              (input)="edit(index, 'value', $event)"
            />
          </gp-field>
          <button
            gpButton="icon"
            type="button"
            class="remove"
            [attr.aria-label]="'exercises.equipment.remove' | translate: { index: index + 1 }"
            (click)="remove(index)"
          >
            <gp-icon name="close" />
          </button>
          @if (changed().has(row.name.trim())) {
            <span class="changed">{{ 'exercises.equipment.changed' | translate }}</span>
          }
        </li>
      }
    </ul>
    @if (rows().length < max) {
      <div
        class="chips"
        role="group"
        [attr.aria-label]="'exercises.equipment.suggestions' | translate"
      >
        @for (key of suggestions; track key) {
          <button gpChip type="button" [attr.data-suggest]="key" (click)="add(key)">
            {{ 'exercises.equipment.suggest.' + key | translate }}
          </button>
        }
        <button gpChip type="button" data-testid="equipment-add" (click)="add()">
          <gp-icon name="plus" />
          {{ 'exercises.equipment.add' | translate }}
        </button>
      </div>
    }
    <div class="buttons">
      <button gpButton type="button" data-testid="equipment-save" (click)="save()">
        {{ 'exercises.equipment.save' | translate }}
      </button>
      <button gpButton="secondary" type="button" (click)="ref.close()">
        {{ 'exercises.equipment.cancel' | translate }}
      </button>
    </div>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .lead,
    .hint {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .rows {
      display: grid;
      gap: var(--gp-space-3);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .row {
      display: grid;
      grid-template-columns: 1fr 1fr auto;
      align-items: end;
      gap: var(--gp-space-2);
    }

    .changed {
      grid-column: 1 / -1;
      color: var(--gp-color-action-text);
      font: var(--gp-text-label);
    }

    .chips {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }

    .buttons {
      display: grid;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class EquipmentSheet {
  protected readonly data = inject<EquipmentSheetData>(SHEET_DATA);
  protected readonly ref = inject<SheetRef<EquipmentEntry[]>>(SheetRef);
  private readonly translate = inject(TranslateService);

  protected readonly suggestions = SUGGESTIONS;
  protected readonly limit = SETTING_LIMITS.entryText;
  protected readonly max = SETTING_LIMITS.entries;
  private next = 0;
  protected readonly rows = signal(
    this.data.entries.map((entry) => ({ key: this.next++, name: entry.name, value: entry.value })),
  );
  protected readonly changed = computed(() =>
    this.data.base === undefined
      ? new Set<string>()
      : changedEntries(this.data.base, cleanEntries(this.rows())),
  );

  protected edit(index: number, field: 'name' | 'value', event: Event): void {
    const text = (event.target as HTMLInputElement).value;
    this.rows.update((rows) =>
      rows.map((row, i) => (i === index ? { ...row, [field]: text } : row)),
    );
  }

  protected remove(index: number): void {
    this.rows.update((rows) => rows.filter((_, i) => i !== index));
  }

  protected add(suggestion?: (typeof SUGGESTIONS)[number]): void {
    const name = suggestion ? this.label(suggestion) : '';
    this.rows.update((rows) => [...rows, { key: this.next++, name, value: '' }]);
  }

  protected save(): void {
    this.ref.close(cleanEntries(this.rows()));
  }

  private label(key: string): string {
    return this.translate.instant(`exercises.equipment.suggest.${key}`) as string;
  }
}
