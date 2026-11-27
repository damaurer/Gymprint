import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  input,
  model,
  signal,
} from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import {
  CATEGORIES,
  type LibraryExercise,
  MOVEMENT_PATTERNS,
  MUSCLE_GROUPS,
  isListed,
} from '../../core/exercises/exercise-library';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { ExerciseSearchIndex } from '../../core/exercises/exercise-search';
import { OwnExerciseService } from '../../core/exercises/own-exercise.service';
import { EQUIPMENT_LIMITS } from '../../core/gyms/equipment';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Chip } from '../../shared/ui/chip/chip';
import { Field, Input } from '../../shared/ui/form/field';
import { ToastService } from '../../shared/ui/toast/toast.service';

/** So viele Übungen zeigt die Liste; die Suche grenzt weiter ein. */
const LIST_LIMIT = 40;

interface OwnDraft {
  readonly name: string;
  readonly muscle: string;
  readonly pattern: string;
  readonly category: string;
}

/**
 * Übungen einem Gerät zuordnen (#84, FA-GYM-33, `GeraetNeu` Schritt 3 und „Übungen ergänzen“): gewählte Übungen als
 * Chips oben (Antippen entfernt), „Übung suchen“, darunter ohne Suche die zur Art passenden Übungen der gespiegelten
 * Bibliothek („PASSEND ZU ‚KABELZUG‘“) mit Muskelgruppen und Mehrfachauswahl; keine automatische Zuordnung. Fehlt eine
 * Übung, wird sie inline als eigene Übung angelegt (#56) und gleich gewählt; ein Hinweis sagt, dass eigene Übungen an
 * Geräten für alle vorgeschlagen werden (FA-EXER-10).
 */
@Component({
  selector: 'gp-exercise-chooser',
  imports: [Button, Chip, Field, Icon, Input, TranslatePipe],
  template: `
    @if (chosen().length > 0) {
      <div class="chips" role="group" [attr.aria-label]="'gyms.newEquipment.chosen' | translate">
        @for (exercise of chosen(); track exercise.id) {
          <button
            gpChip
            type="button"
            [selected]="true"
            [attr.aria-label]="
              'gyms.newEquipment.unchoose' | translate: { name: exerciseName(exercise) }
            "
            (click)="toggle(exercise.id)"
          >
            {{ exerciseName(exercise) }}<gp-icon name="close" />
          </button>
        }
      </div>
    }
    <gp-field [label]="'gyms.newEquipment.searchExercise' | translate">
      <input
        gpInput
        type="search"
        autocomplete="off"
        maxlength="100"
        data-testid="equipment-exercise-search"
        [value]="exerciseQuery()"
        (input)="exerciseQuery.set($any($event.target).value)"
      />
    </gp-field>
    <h3 class="label" id="equipment-new-matching">
      @if (exerciseQuery().trim()) {
        {{ 'gyms.newEquipment.results' | translate }}
      } @else {
        {{
          'gyms.newEquipment.matching' | translate: { type: ('gyms.type.' + typeId() | translate) }
        }}
      }
    </h3>
    @if (index() === null) {
      <p class="hint" role="status">{{ 'gyms.newEquipment.loading' | translate }}</p>
    } @else {
      <ul
        class="exercises"
        aria-labelledby="equipment-new-matching"
        data-testid="equipment-exercises"
      >
        @for (exercise of candidates(); track exercise.id) {
          @let picked = selected().includes(exercise.id);
          <li>
            <button
              type="button"
              class="exercise"
              [class.selected]="picked"
              [attr.aria-pressed]="picked"
              [disabled]="!picked && selected().length >= limit()"
              (click)="toggle(exercise.id)"
            >
              <span class="text">
                <span class="name">{{ exerciseName(exercise) }}</span>
                <span class="meta">{{ muscles(exercise) }}</span>
              </span>
              <span class="mark" aria-hidden="true">
                <gp-icon [name]="picked ? 'check' : 'plus'" />
              </span>
            </button>
          </li>
        } @empty {
          <li class="hint">{{ 'gyms.newEquipment.noExercises' | translate }}</li>
        }
      </ul>
    }

    @if (ownDraft(); as draft) {
      <form
        class="own"
        (submit)="$event.preventDefault(); createOwn()"
        data-testid="equipment-own-form"
      >
        <h3 class="label">{{ 'gyms.newEquipment.ownTitle' | translate }}</h3>
        <gp-field [label]="'gyms.newEquipment.ownName' | translate" [required]="true">
          <input
            gpInput
            type="text"
            maxlength="200"
            [value]="draft.name"
            (input)="updateOwn({ name: $any($event.target).value })"
          />
        </gp-field>
        <gp-field [label]="'gyms.newEquipment.ownMuscle' | translate">
          <select
            gpInput
            [value]="draft.muscle"
            (change)="updateOwn({ muscle: $any($event.target).value })"
          >
            @for (value of muscleGroups; track value) {
              <option [value]="value">
                {{ 'exercises.value.muscleGroup.' + value | translate }}
              </option>
            }
          </select>
        </gp-field>
        <gp-field [label]="'gyms.newEquipment.ownPattern' | translate">
          <select
            gpInput
            [value]="draft.pattern"
            (change)="updateOwn({ pattern: $any($event.target).value })"
          >
            @for (value of patterns; track value) {
              <option [value]="value">
                {{ 'exercises.value.movementPattern.' + value | translate }}
              </option>
            }
          </select>
        </gp-field>
        <gp-field [label]="'gyms.newEquipment.ownCategory' | translate">
          <select
            gpInput
            [value]="draft.category"
            (change)="updateOwn({ category: $any($event.target).value })"
          >
            @for (value of categories; track value) {
              <option [value]="value">{{ 'exercises.value.category.' + value | translate }}</option>
            }
          </select>
        </gp-field>
        <div class="actions">
          <button gpButton="text" type="button" (click)="ownDraft.set(null)">
            {{ 'gyms.newEquipment.ownCancel' | translate }}
          </button>
          <button gpButton="secondary" type="submit" [disabled]="draft.name.trim() === ''">
            {{ 'gyms.newEquipment.ownCreate' | translate }}
          </button>
        </div>
      </form>
    } @else {
      <button gpButton="text" type="button" data-testid="equipment-own" (click)="startOwn()">
        <gp-icon name="plus" />
        @if (exerciseQuery().trim()) {
          {{ 'gyms.newEquipment.ownNamed' | translate: { name: exerciseQuery().trim() } }}
        } @else {
          {{ 'gyms.newEquipment.own' | translate }}
        }
      </button>
    }
    <p class="hint" role="note">{{ 'gyms.newEquipment.shareHint' | translate }}</p>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-4);
    }

    .label {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }

    .hint,
    .meta {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .actions {
      display: flex;
      flex-wrap: wrap;
      justify-content: flex-end;
      gap: var(--gp-space-3);
    }

    .chips {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }

    .exercises {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .exercise {
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
      width: 100%;
      min-height: var(--gp-touch-min);
      padding: var(--gp-space-2) var(--gp-space-3) var(--gp-space-2) var(--gp-space-4);
      border: 1px solid transparent;
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
      color: var(--gp-color-text);
      text-align: start;
      cursor: pointer;
    }

    .exercise.selected {
      border-color: var(--gp-color-action);
    }

    .exercise:disabled {
      cursor: not-allowed;
      opacity: 0.6;
    }

    .text {
      display: grid;
      flex: 1;
      min-width: 0;
    }

    .name {
      font-weight: 600;
    }

    .mark {
      display: grid;
      flex: none;
      place-items: center;
      width: 32px;
      height: 32px;
      border: 1px solid var(--gp-color-action);
      border-radius: var(--gp-radius-s);
      color: var(--gp-color-action-text);
      --gp-icon-size: 18px;
    }

    .selected .mark {
      background: var(--gp-color-action);
      color: var(--gp-color-on-action);
    }

    .own {
      display: grid;
      gap: var(--gp-space-3);
      padding: var(--gp-space-4);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ExerciseChooser {
  private readonly library = inject(ExerciseLibraryService);
  private readonly own = inject(OwnExerciseService);
  private readonly language = inject(PreferencesService).language;
  private readonly toast = inject(ToastService);
  private readonly translate = inject(TranslateService);

  /** Gewählte Übungen in der Reihenfolge der Auswahl. */
  readonly selected = model<readonly string[]>([]);
  /** Art des Geräts (Überschrift der Vorsortierung). */
  readonly typeId = input<string | null>(null);
  /** Equipment-Werte der Bibliothek, die zur Art passen (`EquipmentType.libraryEquipment`). */
  readonly libraryEquipment = input<readonly string[]>([]);
  /** Übungen, die das Gerät schon hat; sie stehen nicht zur Wahl. */
  readonly exclude = input<readonly string[]>([]);
  /** Höchstzahl wählbarer Übungen. */
  readonly limit = input<number>(EQUIPMENT_LIMITS.exercises);

  protected readonly muscleGroups = MUSCLE_GROUPS;
  protected readonly patterns = MOVEMENT_PATTERNS;
  protected readonly categories = CATEGORIES;
  protected readonly exerciseQuery = signal('');
  protected readonly ownDraft = signal<OwnDraft | null>(null);

  protected readonly index = computed(() => {
    const all = this.library.exercises();
    return all === null ? null : new ExerciseSearchIndex(all.filter(isListed));
  });

  /** Ohne Suche die zur Art passenden Übungen (FA-GYM-33), mit Suche alle Treffer. */
  protected readonly candidates = computed(() => {
    const index = this.index();
    if (!index) return [];
    const query = this.exerciseQuery().trim();
    const matching = new Set(this.libraryEquipment());
    const excluded = new Set(this.exclude());
    return index
      .search(query, {
        lang: this.language(),
        filter: (exercise) =>
          !excluded.has(exercise.id) && (query !== '' || matching.has(exercise.equipment)),
      })
      .slice(0, LIST_LIMIT);
  });

  protected readonly chosen = computed(() => {
    const all = this.library.exercises() ?? [];
    return this.selected()
      .map((id) => all.find((exercise) => exercise.id === id))
      .filter((exercise): exercise is LibraryExercise => exercise !== undefined);
  });

  constructor() {
    void this.library.refresh();
  }

  protected exerciseName(exercise: LibraryExercise): string {
    return this.language() === 'de' ? exercise.nameDe : exercise.nameEn;
  }

  protected muscles(exercise: LibraryExercise): string {
    return exercise.muscleGroups
      .slice(0, 2)
      .map((muscle) => this.text(`exercises.value.muscleGroup.${muscle}`))
      .join(', ');
  }

  protected toggle(id: string): void {
    this.selected.update((ids) =>
      ids.includes(id)
        ? ids.filter((item) => item !== id)
        : ids.length >= this.limit()
          ? ids
          : [...ids, id],
    );
  }

  protected startOwn(): void {
    this.ownDraft.set({
      name: this.exerciseQuery().trim(),
      muscle: 'chest',
      pattern: 'horizontal_press',
      category: 'push',
    });
  }

  protected updateOwn(change: Partial<OwnDraft>): void {
    const draft = this.ownDraft();
    if (draft) this.ownDraft.set({ ...draft, ...change });
  }

  /** Eigene Übung (#56) mit der Ausrüstung der Art; danach gleich gewählt. */
  protected async createOwn(): Promise<void> {
    const draft = this.ownDraft();
    if (!draft || draft.name.trim() === '') return;
    const name = draft.name.trim();
    const tracking = this.typeId() === 'eq-cardio' ? 'endurance' : 'reps_weight';
    const id = await this.own.create({
      nameDe: name,
      nameEn: name,
      descriptionDe: null,
      descriptionEn: null,
      aliases: [],
      category: draft.category,
      movementPattern: draft.pattern,
      equipment: this.libraryEquipment()[0] ?? 'other',
      muscleGroups: [draft.muscle],
      difficulty: null,
      defaultTrackingType: tracking,
      trackingTypes: [tracking],
      unilateral: false,
    });
    this.ownDraft.set(null);
    this.exerciseQuery.set('');
    this.toggle(id);
    this.toast.show(this.text('gyms.newEquipment.ownCreated', { name }));
  }

  private text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
