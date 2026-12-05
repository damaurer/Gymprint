import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import {
  CATEGORIES,
  DIFFICULTIES,
  EQUIPMENT,
  type LibraryExercise,
  MOVEMENT_PATTERNS,
  MUSCLE_GROUPS,
  TRACKING_TYPES,
} from '../../core/exercises/exercise-library';
import {
  DRAFT_FIELDS,
  type ExerciseDraft,
  MAX_DESCRIPTION,
  MAX_NAME,
  draftOf,
} from '../../core/exercises/own-exercise';
import { Button } from '../../shared/ui/button/button';
import { Chip } from '../../shared/ui/chip/chip';
import { Field, Input } from '../../shared/ui/form/field';
import { Switch } from '../../shared/ui/form/switch';
import type { ExerciseFields } from './admin-api';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

/** `create`: neue Übung für alle; `change`: Übung ändern; `correct`: Vorschlag korrigieren und freigeben. */
export type ExerciseEditMode = 'create' | 'change' | 'correct';

export interface ExerciseEditData {
  readonly mode: ExerciseEditMode;
  readonly exercise?: LibraryExercise;
}

/** Ergebnis: nur geänderte Felder (beim Anlegen alle). */
export interface ExerciseEditResult {
  readonly fields: ExerciseFields;
}

/** Höchstens so viele Aliasnamen wie auf dem Server (`ExerciseSyncHandler.MAX_ALIASES`). */
const MAX_ALIASES = 10;

/**
 * Erfassungsmaske der Administration für Übungen (#57, Benutzerhandbuch 12.1 und 12.6): beide Sprachen, Aliasnamen,
 * alle Zuordnungen. Als Sheet über `SheetService`; prüft dieselben Pflichtfelder wie der Server.
 */
@Component({
  selector: 'gp-exercise-edit-sheet',
  imports: [Button, Chip, Field, Input, Switch, TranslatePipe],
  template: `
    <form class="form" novalidate (submit)="$event.preventDefault(); submit()">
      <h2 class="title">{{ 'admin.exercises.edit.' + data.mode | translate }}</h2>

      <div class="pair">
        <gp-field
          [label]="'admin.exercises.edit.nameDe' | translate"
          [required]="true"
          [error]="errorFor('nameDe')"
        >
          <input
            gpInput
            type="text"
            lang="de"
            autocomplete="off"
            [attr.maxlength]="maxName"
            [value]="draft().nameDe"
            (input)="set('nameDe', $any($event.target).value)"
          />
        </gp-field>
        <gp-field
          [label]="'admin.exercises.edit.nameEn' | translate"
          [required]="true"
          [error]="errorFor('nameEn')"
        >
          <input
            gpInput
            type="text"
            lang="en"
            autocomplete="off"
            [attr.maxlength]="maxName"
            [value]="draft().nameEn"
            (input)="set('nameEn', $any($event.target).value)"
          />
        </gp-field>
      </div>

      <gp-field
        [label]="'admin.exercises.edit.aliases' | translate"
        [hint]="'admin.exercises.edit.aliasesHint' | translate"
      >
        <input
          gpInput
          type="text"
          autocomplete="off"
          [value]="aliasText()"
          (input)="aliasText.set($any($event.target).value)"
        />
      </gp-field>

      <div class="pair">
        <gp-field [label]="'exercises.form.category' | translate" [required]="true">
          <select gpInput (change)="set('category', $any($event.target).value)">
            <option value="" disabled [selected]="!draft().category">
              {{ 'exercises.form.choose' | translate }}
            </option>
            @for (value of categories; track value) {
              <option [value]="value" [selected]="value === draft().category">
                {{ 'exercises.value.category.' + value | translate }}
              </option>
            }
          </select>
        </gp-field>
        <gp-field [label]="'exercises.form.movementPattern' | translate" [required]="true">
          <select gpInput (change)="set('movementPattern', $any($event.target).value)">
            <option value="" disabled [selected]="!draft().movementPattern">
              {{ 'exercises.form.choose' | translate }}
            </option>
            @for (value of movementPatterns; track value) {
              <option [value]="value" [selected]="value === draft().movementPattern">
                {{ 'exercises.value.movementPattern.' + value | translate }}
              </option>
            }
          </select>
        </gp-field>
        <gp-field [label]="'exercises.form.equipment' | translate" [required]="true">
          <select gpInput (change)="set('equipment', $any($event.target).value)">
            <option value="" disabled [selected]="!draft().equipment">
              {{ 'exercises.form.choose' | translate }}
            </option>
            @for (value of equipments; track value) {
              <option [value]="value" [selected]="value === draft().equipment">
                {{ 'exercises.value.equipment.' + value | translate }}
              </option>
            }
          </select>
        </gp-field>
        <gp-field [label]="'exercises.form.difficulty' | translate">
          <select gpInput (change)="set('difficulty', $any($event.target).value || null)">
            <option value="" [selected]="!draft().difficulty">
              {{ 'admin.exercises.edit.none' | translate }}
            </option>
            @for (value of difficulties; track value) {
              <option [value]="value" [selected]="value === draft().difficulty">
                {{ 'exercises.value.difficulty.' + value | translate }}
              </option>
            }
          </select>
        </gp-field>
      </div>

      <fieldset class="group">
        <legend class="label">
          {{ 'exercises.form.muscles' | translate }}
          <span class="required">{{ 'exercises.form.required' | translate }}</span>
        </legend>
        <p class="hint">
          @if (draft().muscleGroups[0]; as primary) {
            {{
              'exercises.form.primaryIs'
                | translate: { name: 'exercises.value.muscleGroup.' + primary | translate }
            }}
          } @else {
            {{ 'exercises.form.musclesHint' | translate }}
          }
        </p>
        <div class="chips">
          @for (value of muscles; track value) {
            <button
              gpChip
              type="button"
              [selected]="draft().muscleGroups.includes(value)"
              (click)="toggle('muscleGroups', value)"
            >
              {{ 'exercises.value.muscleGroup.' + value | translate }}
            </button>
          }
        </div>
        @if (errorFor('muscleGroups'); as error) {
          <p class="error" role="alert">{{ error }}</p>
        }
      </fieldset>

      <gp-field [label]="'exercises.form.tracking' | translate" [required]="true">
        <select gpInput (change)="setDefaultTracking($any($event.target).value)">
          @for (value of trackingTypes; track value) {
            <option [value]="value" [selected]="value === draft().defaultTrackingType">
              {{ 'exercises.value.trackingType.' + value | translate }}
            </option>
          }
        </select>
      </gp-field>

      <fieldset class="group">
        <legend class="label">{{ 'admin.exercises.edit.trackingTypes' | translate }}</legend>
        <div class="chips">
          @for (value of trackingTypes; track value) {
            <button
              gpChip
              type="button"
              [selected]="draft().trackingTypes.includes(value)"
              [disabled]="value === draft().defaultTrackingType"
              (click)="toggle('trackingTypes', value)"
            >
              {{ 'exercises.value.trackingType.' + value | translate }}
            </button>
          }
        </div>
      </fieldset>

      <gp-switch
        [label]="'exercises.form.unilateral' | translate"
        [value]="draft().unilateral"
        (valueChange)="set('unilateral', $event)"
      />

      <gp-field [label]="'admin.exercises.edit.descriptionDe' | translate">
        <textarea
          gpInput
          rows="4"
          lang="de"
          [attr.maxlength]="maxDescription"
          [value]="draft().descriptionDe ?? ''"
          (input)="set('descriptionDe', $any($event.target).value || null)"
        ></textarea>
      </gp-field>
      <gp-field [label]="'admin.exercises.edit.descriptionEn' | translate">
        <textarea
          gpInput
          rows="4"
          lang="en"
          [attr.maxlength]="maxDescription"
          [value]="draft().descriptionEn ?? ''"
          (input)="set('descriptionEn', $any($event.target).value || null)"
        ></textarea>
      </gp-field>

      @if (submitted() && unchanged()) {
        <p class="hint" role="status">{{ 'admin.exercises.edit.unchanged' | translate }}</p>
      }

      <div class="buttons">
        <button gpButton type="submit" data-testid="exercise-edit-save">
          {{ 'admin.exercises.edit.save.' + data.mode | translate }}
        </button>
        <button gpButton="secondary" type="button" (click)="ref.close()">
          {{ 'exercises.form.cancel' | translate }}
        </button>
      </div>
    </form>
  `,
  styles: `
    @use 'breakpoints' as bp;

    .form {
      display: grid;
      gap: var(--gp-space-4);
    }

    .title {
      font: var(--gp-text-title-m);
    }

    .pair {
      display: grid;
      gap: var(--gp-space-4);
    }

    @include bp.from(bp.$medium) {
      .pair {
        grid-template-columns: 1fr 1fr;
      }
    }

    .group {
      display: grid;
      gap: var(--gp-space-2);
      min-width: 0;
      margin: 0;
      padding: 0;
      border: 0;
    }

    .label {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .required {
      margin-left: var(--gp-space-1);
      text-transform: none;
    }

    .chips {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }

    .hint {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    .error {
      color: var(--gp-color-error-text);
      font: var(--gp-text-body-s);
    }

    .buttons {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ExerciseEditSheet {
  protected readonly ref = inject<SheetRef<ExerciseEditResult>>(SheetRef);
  protected readonly data = inject<ExerciseEditData>(SHEET_DATA);
  private readonly translate = inject(TranslateService);

  protected readonly maxName = MAX_NAME;
  protected readonly maxDescription = MAX_DESCRIPTION;
  protected readonly categories = CATEGORIES;
  protected readonly movementPatterns = MOVEMENT_PATTERNS;
  protected readonly muscles = MUSCLE_GROUPS;
  protected readonly equipments = EQUIPMENT;
  protected readonly difficulties = DIFFICULTIES;
  protected readonly trackingTypes = TRACKING_TYPES;

  private readonly original: ExerciseDraft | null = this.data.exercise
    ? draftOf(this.data.exercise)
    : null;

  protected readonly draft = signal<ExerciseDraft>(
    this.original
      ? { ...this.original }
      : {
          nameDe: '',
          nameEn: '',
          descriptionDe: null,
          descriptionEn: null,
          aliases: [],
          category: '',
          movementPattern: '',
          equipment: '',
          muscleGroups: [],
          difficulty: null,
          defaultTrackingType: 'reps_weight',
          trackingTypes: ['reps_weight'],
          unilateral: false,
        },
  );
  protected readonly aliasText = signal((this.original?.aliases ?? []).join(', '));
  protected readonly submitted = signal(false);

  private readonly result = computed<ExerciseDraft>(() => ({
    ...this.draft(),
    nameDe: this.draft().nameDe.trim(),
    nameEn: this.draft().nameEn.trim(),
    descriptionDe: this.draft().descriptionDe?.trim() || null,
    descriptionEn: this.draft().descriptionEn?.trim() || null,
    aliases: [
      ...new Set(
        this.aliasText()
          .split(',')
          .map((alias) => alias.trim())
          .filter(Boolean),
      ),
    ].slice(0, MAX_ALIASES),
  }));

  private readonly errors = computed(() => {
    const draft = this.result();
    const errors = new Set<string>();
    if (!draft.nameDe) errors.add('nameDe');
    if (!draft.nameEn) errors.add('nameEn');
    if (!draft.category || !draft.movementPattern || !draft.equipment) errors.add('choice');
    if (draft.muscleGroups.length === 0) errors.add('muscleGroups');
    return errors;
  });

  /** Geänderte Felder; beim Anlegen alle. */
  private readonly changed = computed<ExerciseFields>(() => {
    const result = this.result();
    const fields: Record<string, unknown> = {};
    for (const field of DRAFT_FIELDS) {
      if (
        !this.original ||
        JSON.stringify(this.original[field]) !== JSON.stringify(result[field])
      ) {
        fields[field] = result[field];
      }
    }
    return fields as ExerciseFields;
  });

  protected readonly unchanged = computed(
    () => this.data.mode === 'change' && Object.keys(this.changed()).length === 0,
  );

  protected errorFor(field: 'nameDe' | 'nameEn' | 'muscleGroups'): string | null {
    if (!this.submitted() || !this.errors().has(field)) return null;
    return this.translate.instant(
      field === 'muscleGroups' ? 'exercises.form.musclesMissing' : 'error.field.notBlank',
    ) as string;
  }

  protected set<K extends keyof ExerciseDraft>(field: K, value: ExerciseDraft[K]): void {
    this.draft.update((draft) => ({ ...draft, [field]: value }));
  }

  protected toggle(field: 'muscleGroups' | 'trackingTypes', value: string): void {
    this.draft.update((draft) => {
      const current = draft[field];
      const next = current.includes(value)
        ? current.filter((item) => item !== value)
        : [...current, value];
      return { ...draft, [field]: next };
    });
  }

  /** Die Standard-Erfassungsart gehört immer zu den erlaubten. */
  protected setDefaultTracking(value: string): void {
    this.draft.update((draft) => ({
      ...draft,
      defaultTrackingType: value,
      trackingTypes: draft.trackingTypes.includes(value)
        ? draft.trackingTypes
        : [...draft.trackingTypes, value],
    }));
  }

  protected submit(): void {
    this.submitted.set(true);
    if (this.errors().size > 0 || this.unchanged()) return;
    this.ref.close({ fields: this.changed() });
  }
}
