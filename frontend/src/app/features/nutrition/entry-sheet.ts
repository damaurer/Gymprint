import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import {
  type FoodEntry,
  type FoodInput,
  type Meal,
  NAME_MAX,
  invalidFields,
} from '../../core/nutrition/nutrition';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Field, Input } from '../../shared/ui/form/field';
import { Segmented } from '../../shared/ui/form/segmented';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

export interface EntrySheetData {
  /** Vorhandener Eintrag zum Bearbeiten; ohne ihn ein neuer. */
  readonly entry?: FoodEntry;
  /** Vorbelegte Mahlzeit für einen neuen Eintrag (nach Uhrzeit). */
  readonly meal: Meal;
}

export type EntrySheetResult =
  { readonly action: 'save'; readonly input: FoodInput } | { readonly action: 'delete' };

/** Zahl aus dem Feld: Komma oder Punkt als Dezimaltrennzeichen; leer = `null`, ungültig = NaN. */
export function parseAmount(text: string): number | null {
  const trimmed = text.trim().replace(/\s/g, '');
  if (trimmed === '') return null;
  if (!/^\d+([.,]\d+)?$/.test(trimmed)) return Number.NaN;
  return Number(trimmed.replace(',', '.'));
}

function text(value: number | null | undefined): string {
  return value === null || value === undefined ? '' : String(value);
}

/**
 * Bottom Sheet `ErnaehrungEintrag` (#93, docs/04 §5.10, FA-NUTR-02): Mahlzeit (vorbelegt nach Uhrzeit), Bezeichnung,
 * Kalorien und Makronährstoffe. Zahlenfelder öffnen die Zifferntastatur (`inputmode="decimal"`), Komma und Punkt
 * gehen beide. Beim Bearbeiten zusätzlich „Löschen“ (mit Rückgängig auf der Seite).
 */
@Component({
  selector: 'gp-nutrition-entry-sheet',
  imports: [Button, Field, Icon, Input, Segmented, TranslatePipe],
  template: `
    <form class="form" novalidate (submit)="$event.preventDefault(); save()">
      <h2 class="title">
        {{ (data.entry ? 'nutrition.entry.editTitle' : 'nutrition.entry.addTitle') | translate }}
      </h2>
      <gp-segmented
        [label]="'nutrition.entry.meal' | translate"
        [options]="[
          { value: 'breakfast', label: 'nutrition.meal.breakfast' | translate },
          { value: 'lunch', label: 'nutrition.meal.lunch' | translate },
          { value: 'dinner', label: 'nutrition.meal.dinner' | translate },
          { value: 'snack', label: 'nutrition.meal.snack' | translate },
        ]"
        [value]="meal()"
        (valueChange)="meal.set($any($event))"
      />
      <gp-field
        [label]="'nutrition.entry.name' | translate"
        [required]="true"
        [error]="shown('name') ? ('nutrition.entry.nameError' | translate) : null"
      >
        <input
          gpInput
          type="text"
          name="name"
          autocomplete="off"
          enterkeyhint="next"
          [attr.maxlength]="nameMax"
          [value]="name()"
          (input)="name.set($any($event.target).value)"
          (blur)="touch('name')"
        />
      </gp-field>
      <div class="grid">
        <gp-field
          [label]="'nutrition.entry.kcal' | translate"
          [required]="true"
          [error]="shown('kcal') ? ('nutrition.entry.kcalError' | translate) : null"
        >
          <input
            gpInput
            type="text"
            name="kcal"
            inputmode="decimal"
            autocomplete="off"
            [value]="kcal()"
            (input)="kcal.set($any($event.target).value)"
            (blur)="touch('kcal')"
          />
        </gp-field>
        @for (field of macroFields; track field) {
          <gp-field
            [label]="'nutrition.entry.' + field | translate"
            [error]="shown(field) ? ('nutrition.entry.gramsError' | translate) : null"
          >
            <input
              gpInput
              type="text"
              inputmode="decimal"
              autocomplete="off"
              [name]="field"
              [value]="macros()[field]"
              (input)="setMacro(field, $any($event.target).value)"
              (blur)="touch(field)"
            />
          </gp-field>
        }
      </div>
      <div class="actions">
        @if (data.entry) {
          <button
            gpButton="danger"
            type="button"
            data-testid="nutrition-entry-delete"
            (click)="remove()"
          >
            <gp-icon name="trash" />{{ 'nutrition.entry.delete' | translate }}
          </button>
        }
        <button gpButton type="submit" size="training" data-testid="nutrition-entry-save">
          {{ (data.entry ? 'nutrition.entry.save' : 'nutrition.entry.add') | translate }}
        </button>
      </div>
    </form>
  `,
  styles: `
    .form {
      display: grid;
      gap: var(--gp-space-4);
    }
    .title {
      margin: 0;
      font: var(--gp-text-title-l);
      color: var(--gp-color-text-strong);
    }
    .grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: var(--gp-space-3);
    }
    .actions {
      display: grid;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class NutritionEntrySheet {
  protected readonly data = inject<EntrySheetData>(SHEET_DATA);
  private readonly ref = inject<SheetRef<EntrySheetResult>>(SheetRef);

  protected readonly nameMax = NAME_MAX;
  protected readonly macroFields = ['proteinG', 'carbsG', 'fatG'] as const;

  protected readonly meal = signal<Meal>(this.data.entry?.meal ?? this.data.meal);
  protected readonly name = signal(this.data.entry?.name ?? '');
  protected readonly kcal = signal(text(this.data.entry?.kcal));
  protected readonly macros = signal<Record<'proteinG' | 'carbsG' | 'fatG', string>>({
    proteinG: text(this.data.entry?.proteinG),
    carbsG: text(this.data.entry?.carbsG),
    fatG: text(this.data.entry?.fatG),
  });
  private readonly touched = signal<ReadonlySet<string>>(new Set());
  private readonly submitted = signal(false);

  private readonly input = computed<FoodInput>(() => {
    const kcal = parseAmount(this.kcal());
    const macros = this.macros();
    return {
      name: this.name(),
      meal: this.meal(),
      kcal: kcal === null ? Number.NaN : kcal,
      proteinG: parseAmount(macros.proteinG),
      carbsG: parseAmount(macros.carbsG),
      fatG: parseAmount(macros.fatG),
    };
  });

  private readonly invalid = computed(() => new Set(invalidFields(this.input())));

  protected shown(field: string): boolean {
    return (
      (this.submitted() || this.touched().has(field)) &&
      this.invalid().has(field as keyof FoodInput)
    );
  }

  protected touch(field: string): void {
    this.touched.update((set) => new Set([...set, field]));
  }

  protected setMacro(field: 'proteinG' | 'carbsG' | 'fatG', value: string): void {
    this.macros.update((macros) => ({ ...macros, [field]: value }));
  }

  protected save(): void {
    this.submitted.set(true);
    if (this.invalid().size > 0) return;
    this.ref.close({ action: 'save', input: this.input() });
  }

  protected remove(): void {
    this.ref.close({ action: 'delete' });
  }
}
