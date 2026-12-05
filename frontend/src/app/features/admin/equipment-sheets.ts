import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { EQUIPMENT } from '../../core/exercises/exercise-library';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { WEIGHT_KINDS } from '../../core/gyms/equipment';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { Button } from '../../shared/ui/button/button';
import { Chip } from '../../shared/ui/chip/chip';
import { Field, Input } from '../../shared/ui/form/field';
import {
  AdminApi,
  type AdminEquipmentModel,
  type AdminEquipmentType,
  type EquipmentModelFields,
  type SimilarEquipment,
} from './admin-api';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

type WeightKey = 'weightMin' | 'weightMax' | 'weightStep';
const WEIGHT_KEYS: readonly WeightKey[] = ['weightMin', 'weightMax', 'weightStep'];

/** Zahl aus einem Eingabefeld (Komma oder Punkt); leer = `null`, ungültig = `undefined`. */
export function parseWeight(text: string): number | null | undefined {
  const trimmed = text.trim().replace(',', '.');
  if (!trimmed) return null;
  const value = Number(trimmed);
  return Number.isFinite(value) && value >= 0 ? Math.round(value * 100) / 100 : undefined;
}

/** Bereich gültig: alle Zahlen lesbar und Minimum nicht über Maximum. */
function rangeValid(values: Record<WeightKey, number | null | undefined>): boolean {
  if (WEIGHT_KEYS.some((key) => values[key] === undefined)) return false;
  const min = values.weightMin;
  const max = values.weightMax;
  return min === null || max === null || min === undefined || max === undefined || min <= max;
}

function weightText(value: number | null | undefined): string {
  return value === null || value === undefined ? '' : String(value);
}

/** Gewichtsbereich als Text, z. B. „5,0–100,0 kg · 2,5 kg“. */
export function rangeText(
  item: { weightMin: number | null; weightMax: number | null; weightStep: number | null },
  weight: (kg: number) => string,
): string {
  const parts: string[] = [];
  if (item.weightMin !== null || item.weightMax !== null) {
    const min = item.weightMin === null ? '…' : weight(Number(item.weightMin));
    const max = item.weightMax === null ? '…' : weight(Number(item.weightMax));
    parts.push(`${min} – ${max}`);
  }
  if (item.weightStep !== null) parts.push(`± ${weight(Number(item.weightStep))}`);
  return parts.join(' · ') || '–';
}

export interface EquipmentModelSheetData {
  readonly model: AdminEquipmentModel;
  /** `true`: nach dem Speichern freigeben (Prüfliste). */
  readonly approve: boolean;
}

export interface EquipmentModelSheetResult {
  readonly fields: EquipmentModelFields;
  readonly removeExerciseIds: readonly string[];
}

/**
 * Gerätedatensatz korrigieren (#90, FA-ADM-02, FA-HERST-07): Name, Hersteller, Modell, Gewichtsart und -bereich;
 * zugeordnete Übungen kann nur die Administration entfernen. Schließt mit den geänderten Feldern.
 */
@Component({
  selector: 'gp-equipment-model-sheet',
  imports: [Button, Chip, Field, Input, TranslatePipe],
  template: `
    <form class="sheet" (submit)="$event.preventDefault(); save()">
      <h2 class="title">{{ 'admin.equipment.edit.title' | translate }}</h2>
      <gp-field [label]="'admin.equipment.edit.name' | translate" [required]="true">
        <input
          gpInput
          type="text"
          autocomplete="off"
          maxlength="120"
          data-testid="equipment-name"
          [value]="name()"
          (input)="name.set($any($event.target).value)"
        />
      </gp-field>
      <div class="pair">
        <gp-field [label]="'admin.equipment.edit.manufacturer' | translate">
          <input
            gpInput
            type="text"
            autocomplete="off"
            maxlength="120"
            [value]="manufacturer()"
            (input)="manufacturer.set($any($event.target).value)"
          />
        </gp-field>
        <gp-field [label]="'admin.equipment.edit.model' | translate">
          <input
            gpInput
            type="text"
            autocomplete="off"
            maxlength="120"
            [value]="modelText()"
            (input)="modelText.set($any($event.target).value)"
          />
        </gp-field>
      </div>
      <gp-field [label]="'admin.equipment.edit.weightKind' | translate">
        <select gpInput (change)="weightKind.set($any($event.target).value || null)">
          <option value="" [selected]="weightKind() === null">–</option>
          @for (kind of weightKinds; track kind) {
            <option [value]="kind" [selected]="weightKind() === kind">
              {{ 'gyms.weightKind.' + kind | translate }}
            </option>
          }
        </select>
      </gp-field>
      <div class="pair">
        @for (key of weightKeys; track key) {
          <gp-field
            [label]="'admin.equipment.edit.' + key | translate"
            [error]="
              weights()[key] === undefined ? ('admin.equipment.edit.invalid' | translate) : null
            "
          >
            <input
              gpInput
              type="text"
              inputmode="decimal"
              autocomplete="off"
              [value]="weightTexts()[key]"
              (input)="setWeight(key, $any($event.target).value)"
            />
          </gp-field>
        }
      </div>
      @if (rangeError()) {
        <p class="error" role="alert">{{ 'admin.equipment.edit.range' | translate }}</p>
      }
      @if (exercises().length > 0) {
        <fieldset class="choices">
          <legend class="group-label">{{ 'admin.equipment.edit.exercises' | translate }}</legend>
          <p class="hint">{{ 'admin.equipment.edit.exercisesHint' | translate }}</p>
          <div class="chips">
            @for (exercise of exercises(); track exercise.id) {
              <button
                gpChip
                type="button"
                [selected]="!removed().has(exercise.id)"
                (click)="toggle(exercise.id)"
              >
                {{ exercise.name }}
              </button>
            }
          </div>
        </fieldset>
      }
      <div class="buttons">
        <button gpButton type="submit" [disabled]="!valid()">
          {{
            (data.approve ? 'admin.equipment.edit.saveApprove' : 'admin.equipment.edit.save')
              | translate
          }}
        </button>
        <button gpButton="secondary" type="button" (click)="ref.close()">
          {{ 'admin.moderation.cancel' | translate }}
        </button>
      </div>
    </form>
  `,
  styleUrl: './admin-sheet.scss',
  styles: `
    .choices {
      border: 0;
    }

    .error {
      color: var(--gp-color-error-text);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class EquipmentModelSheet {
  protected readonly ref = inject<SheetRef<EquipmentModelSheetResult>>(SheetRef);
  protected readonly data = inject<EquipmentModelSheetData>(SHEET_DATA);
  private readonly library = inject(ExerciseLibraryService);
  private readonly lang = inject(PreferencesService).language;

  protected readonly weightKinds = WEIGHT_KINDS;
  protected readonly weightKeys = WEIGHT_KEYS;
  private readonly model = this.data.model.model;
  protected readonly name = signal(this.model.name);
  protected readonly manufacturer = signal(this.model.manufacturerText ?? '');
  protected readonly modelText = signal(this.model.modelText ?? '');
  protected readonly weightKind = signal<string | null>(this.model.weightKind);
  protected readonly weightTexts = signal<Record<WeightKey, string>>({
    weightMin: weightText(this.model.weightMin),
    weightMax: weightText(this.model.weightMax),
    weightStep: weightText(this.model.weightStep),
  });
  protected readonly weights = computed(() => {
    const texts = this.weightTexts();
    return {
      weightMin: parseWeight(texts.weightMin),
      weightMax: parseWeight(texts.weightMax),
      weightStep: parseWeight(texts.weightStep),
    };
  });
  protected readonly removed = signal<ReadonlySet<string>>(new Set());
  /** Alle Zahlen lesbar, aber Minimum über Maximum. */
  protected readonly rangeError = computed(
    () =>
      WEIGHT_KEYS.every((key) => this.weights()[key] !== undefined) && !rangeValid(this.weights()),
  );
  protected readonly valid = computed(
    () => this.name().trim().length > 0 && rangeValid(this.weights()),
  );

  /** Zugeordnete Übungen mit Namen aus dem Spiegel der Bibliothek. */
  protected readonly exercises = computed(() => {
    const byId = new Map(
      (this.library.exercises() ?? []).map((exercise) => [exercise.id, exercise]),
    );
    return this.model.exercises.map(({ exerciseId }) => {
      const exercise = byId.get(exerciseId);
      const name = exercise
        ? this.lang() === 'de'
          ? exercise.nameDe
          : exercise.nameEn
        : exerciseId;
      return { id: exerciseId, name };
    });
  });

  protected setWeight(key: WeightKey, text: string): void {
    this.weightTexts.update((texts) => ({ ...texts, [key]: text }));
  }

  protected toggle(id: string): void {
    this.removed.update((set) => {
      const next = new Set(set);
      if (!next.delete(id)) next.add(id);
      return next;
    });
  }

  protected save(): void {
    if (!this.valid()) return;
    const fields: Record<string, unknown> = {};
    const text = (value: string): string | null => value.trim() || null;
    if (this.name().trim() !== this.model.name) fields['name'] = this.name().trim();
    if (text(this.manufacturer()) !== this.model.manufacturerText)
      fields['manufacturerText'] = text(this.manufacturer());
    if (text(this.modelText()) !== this.model.modelText)
      fields['modelText'] = text(this.modelText());
    if (this.weightKind() !== this.model.weightKind) fields['weightKind'] = this.weightKind();
    for (const key of WEIGHT_KEYS) {
      const value = this.weights()[key];
      if (value !== (this.model[key] === null ? null : Number(this.model[key])))
        fields[key] = value;
    }
    this.ref.close({
      fields: fields as EquipmentModelFields,
      removeExerciseIds: [...this.removed()],
    });
  }
}

export interface EquipmentPickData {
  readonly source: AdminEquipmentModel;
  readonly similar: readonly SimilarEquipment[];
}

/** Gewählter Zieldatensatz einer Zusammenführung. */
export interface EquipmentPick {
  readonly id: string;
  readonly name: string;
}

/**
 * Ziel einer Zusammenführung von Gerätedatensätzen wählen (#90): ähnliche Datensätze zuerst (mit Hinweis, wenn der
 * Gewichtsbereich abweicht), sonst Suche über die geprüften Datensätze.
 */
@Component({
  selector: 'gp-equipment-pick-sheet',
  imports: [Button, Field, Input, TranslatePipe],
  template: `
    <div class="sheet">
      <h2 class="title">{{ 'admin.equipment.merge.title' | translate }}</h2>
      <p class="hint">
        {{ 'admin.equipment.merge.hint' | translate: { name: data.source.model.name } }}
      </p>
      <gp-field [label]="'admin.equipment.merge.search' | translate">
        <input
          gpInput
          type="search"
          autocomplete="off"
          data-testid="equipment-merge-search"
          [value]="query()"
          (input)="search($any($event.target).value)"
        />
      </gp-field>
      <ul class="results" role="list">
        @for (hit of results(); track hit.id) {
          <li class="result">
            <span class="name">
              {{ hit.name }}
              @if (hit.rangeDiffers) {
                <span class="muted">· {{ 'admin.equipment.merge.rangeDiffers' | translate }}</span>
              }
            </span>
            <button
              gpButton="secondary"
              type="button"
              (click)="ref.close({ id: hit.id, name: hit.name })"
            >
              {{ 'admin.equipment.merge.choose' | translate }}
            </button>
          </li>
        } @empty {
          <li class="hint">{{ 'admin.equipment.merge.none' | translate }}</li>
        }
      </ul>
      <div class="buttons">
        <button gpButton="secondary" type="button" (click)="ref.close()">
          {{ 'admin.moderation.cancel' | translate }}
        </button>
      </div>
    </div>
  `,
  styleUrl: './admin-sheet.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class EquipmentPickSheet {
  protected readonly ref = inject<SheetRef<EquipmentPick>>(SheetRef);
  protected readonly data = inject<EquipmentPickData>(SHEET_DATA);
  private readonly api = inject(AdminApi);

  protected readonly query = signal('');
  private readonly hits = signal<{ id: string; name: string; rangeDiffers: boolean }[] | null>(
    null,
  );
  protected readonly results = computed(
    () =>
      this.hits() ??
      this.data.similar.map((item) => ({
        id: item.id,
        name: item.name,
        rangeDiffers: item.rangeDiffers,
      })),
  );
  private request = 0;

  protected async search(query: string): Promise<void> {
    this.query.set(query);
    const request = ++this.request;
    if (!query.trim()) {
      this.hits.set(null);
      return;
    }
    const page = await this.api
      .equipmentModels(query.trim(), 'reviewed')
      .catch(() => ({ items: [] as AdminEquipmentModel[] }));
    if (request !== this.request) return;
    this.hits.set(
      page.items
        .filter((item) => item.model.id !== this.data.source.model.id)
        .map((item) => ({ id: item.model.id, name: item.model.name, rangeDiffers: false })),
    );
  }
}

export interface EquipmentTypeSheetData {
  readonly type: AdminEquipmentType;
}

export type EquipmentTypeSheetResult = Omit<AdminEquipmentType, 'id' | 'version'>;

/**
 * Art im Gerätekatalog pflegen (#90, FA-ADM-02): Equipment-Klassen der Bibliothek für die Vorsortierung der Übungen,
 * Gewichtsart und Standardbereich für neue Geräte. Der Name steht in den Übersetzungen.
 */
@Component({
  selector: 'gp-equipment-type-sheet',
  imports: [Button, Chip, Field, Input, TranslatePipe],
  template: `
    <form class="sheet" (submit)="$event.preventDefault(); save()">
      <h2 class="title">{{ 'gyms.type.' + data.type.id | translate }}</h2>
      <fieldset class="choices">
        <legend class="group-label">{{ 'admin.catalog.libraryEquipment' | translate }}</legend>
        <div class="chips">
          @for (value of equipment; track value) {
            <button
              gpChip
              type="button"
              [selected]="library().includes(value)"
              (click)="toggle(value)"
            >
              {{ 'exercises.value.equipment.' + value | translate }}
            </button>
          }
        </div>
      </fieldset>
      <gp-field [label]="'admin.equipment.edit.weightKind' | translate">
        <select gpInput (change)="weightKind.set($any($event.target).value || null)">
          <option value="" [selected]="weightKind() === null">–</option>
          @for (kind of weightKinds; track kind) {
            <option [value]="kind" [selected]="weightKind() === kind">
              {{ 'gyms.weightKind.' + kind | translate }}
            </option>
          }
        </select>
      </gp-field>
      <div class="pair">
        @for (key of weightKeys; track key) {
          <gp-field
            [label]="'admin.equipment.edit.' + key | translate"
            [error]="
              weights()[key] === undefined ? ('admin.equipment.edit.invalid' | translate) : null
            "
          >
            <input
              gpInput
              type="text"
              inputmode="decimal"
              autocomplete="off"
              [value]="weightTexts()[key]"
              (input)="setWeight(key, $any($event.target).value)"
            />
          </gp-field>
        }
      </div>
      <div class="buttons">
        <button gpButton type="submit" [disabled]="!valid()">
          {{ 'admin.equipment.edit.save' | translate }}
        </button>
        <button gpButton="secondary" type="button" (click)="ref.close()">
          {{ 'admin.moderation.cancel' | translate }}
        </button>
      </div>
    </form>
  `,
  styleUrl: './admin-sheet.scss',
  styles: `
    .choices {
      border: 0;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class EquipmentTypeSheet {
  protected readonly ref = inject<SheetRef<EquipmentTypeSheetResult>>(SheetRef);
  protected readonly data = inject<EquipmentTypeSheetData>(SHEET_DATA);

  protected readonly equipment = EQUIPMENT;
  protected readonly weightKinds = WEIGHT_KINDS;
  protected readonly weightKeys = WEIGHT_KEYS;
  protected readonly library = signal<readonly string[]>(this.data.type.libraryEquipment);
  protected readonly weightKind = signal<string | null>(this.data.type.weightKind);
  protected readonly weightTexts = signal<Record<WeightKey, string>>({
    weightMin: weightText(this.data.type.weightMin),
    weightMax: weightText(this.data.type.weightMax),
    weightStep: weightText(this.data.type.weightStep),
  });
  protected readonly weights = computed(() => {
    const texts = this.weightTexts();
    return {
      weightMin: parseWeight(texts.weightMin),
      weightMax: parseWeight(texts.weightMax),
      weightStep: parseWeight(texts.weightStep),
    };
  });
  protected readonly valid = computed(() => rangeValid(this.weights()));

  protected toggle(value: string): void {
    this.library.update((list) =>
      list.includes(value) ? list.filter((item) => item !== value) : [...list, value],
    );
  }

  protected setWeight(key: WeightKey, text: string): void {
    this.weightTexts.update((texts) => ({ ...texts, [key]: text }));
  }

  protected save(): void {
    if (!this.valid()) return;
    const weights = this.weights();
    this.ref.close({
      libraryEquipment: EQUIPMENT.filter((value) => this.library().includes(value)),
      weightKind: this.weightKind(),
      weightMin: weights.weightMin ?? null,
      weightMax: weights.weightMax ?? null,
      weightStep: weights.weightStep ?? null,
    });
  }
}
