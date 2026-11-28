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
import { Router } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import {
  CATEGORIES,
  DIFFICULTIES,
  EQUIPMENT,
  type LibraryExercise,
  MOVEMENT_PATTERNS,
  MUSCLE_GROUPS,
  TRACKING_TYPES,
  isListed,
} from '../../core/exercises/exercise-library';
import { ExerciseDescriptionService } from '../../core/coach/exercise-description.service';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { ExerciseSearchIndex } from '../../core/exercises/exercise-search';
import {
  type ExerciseDraft,
  MAX_DESCRIPTION,
  MAX_NAME,
  draftOf,
} from '../../core/exercises/own-exercise';
import { OwnExerciseService } from '../../core/exercises/own-exercise.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { SettingsService } from '../../core/settings/settings.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Chip } from '../../shared/ui/chip/chip';
import { Field, Input } from '../../shared/ui/form/field';
import { Switch } from '../../shared/ui/form/switch';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { OriginBadge } from './origin-badge';

/** Pflichtfelder des Formulars; die Fehler erscheinen erst nach dem ersten Speichern. */
type FormError = 'name' | 'category' | 'movementPattern' | 'equipment' | 'muscleGroups';

/**
 * Bildschirm `UebungNeu` (#56, docs/04 §5.9): eigene Übung anlegen, bearbeiten oder eine Übung als eigene Variante
 * kopieren (FA-EXER-05, FA-EXER-07). Felder untereinander, Muskelgruppen und Equipment als Auswahl-Chips. Während
 * der Eingabe des Namens prüft es auf dem Gerät auf ähnliche Übungen und bietet sie mit „Diese verwenden“ an
 * (FA-EXER-14). Speichern geht offline; die Übung kommt über die Warteschlange auf die anderen Geräte.
 *
 * „Beschreibung generieren“ (FA-EXER-08) folgt mit dem KI-Trainer (#102).
 */
@Component({
  selector: 'gp-exercise-form',
  imports: [Button, Chip, Field, Icon, Input, OriginBadge, Switch, TranslatePipe],
  template: `
    @if (state() === 'loading') {
      <p class="hint" role="status">{{ 'exercises.library.loading' | translate }}</p>
    } @else if (state() === 'notEditable') {
      <p class="hint" role="status" data-testid="exercise-form-locked">
        {{ 'exercises.form.notEditable' | translate }}
      </p>
    } @else {
      <form
        class="form"
        data-testid="exercise-form"
        novalidate
        (submit)="$event.preventDefault(); save()"
      >
        <h2 class="title">{{ title() | translate }}</h2>

        <gp-field
          [label]="'exercises.form.name' | translate"
          [hint]="'exercises.form.nameHint' | translate"
          [required]="true"
          [error]="errorFor('name')"
        >
          <input
            gpInput
            type="text"
            autocomplete="off"
            data-testid="exercise-form-name"
            [attr.maxlength]="maxName"
            [value]="nameOwn()"
            (input)="nameOwn.set($any($event.target).value)"
          />
        </gp-field>

        @if (similar().length > 0) {
          <section
            class="similar"
            aria-labelledby="exercise-similar"
            data-testid="exercise-similar"
          >
            <h3 id="exercise-similar" class="label">
              {{ 'exercises.form.similarTitle' | translate }}
            </h3>
            <ul class="similar-list" role="list">
              @for (exercise of similar(); track exercise.id) {
                <li class="similar-item">
                  <span class="similar-name">{{ displayName(exercise) }}</span>
                  <gp-origin-badge [exercise]="exercise" />
                  <button gpButton="secondary" type="button" (click)="use(exercise)">
                    {{ 'exercises.form.useThis' | translate }}
                  </button>
                </li>
              }
            </ul>
          </section>
        }

        <gp-field
          [label]="'exercises.form.nameOther' | translate"
          [hint]="'exercises.form.nameOtherHint' | translate"
        >
          <input
            gpInput
            type="text"
            autocomplete="off"
            [attr.lang]="otherLang()"
            [attr.maxlength]="maxName"
            [value]="nameOther()"
            (input)="nameOther.set($any($event.target).value)"
          />
        </gp-field>

        <gp-field
          [label]="'exercises.form.category' | translate"
          [required]="true"
          [error]="errorFor('category')"
        >
          <select
            gpInput
            data-testid="exercise-form-category"
            [value]="category()"
            (change)="category.set($any($event.target).value)"
          >
            <option value="" disabled>{{ 'exercises.form.choose' | translate }}</option>
            @for (value of categories; track value) {
              <option [value]="value" [selected]="value === category()">
                {{ 'exercises.value.category.' + value | translate }}
              </option>
            }
          </select>
        </gp-field>

        <gp-field
          [label]="'exercises.form.movementPattern' | translate"
          [required]="true"
          [error]="errorFor('movementPattern')"
        >
          <select
            gpInput
            data-testid="exercise-form-pattern"
            [value]="movementPattern()"
            (change)="movementPattern.set($any($event.target).value)"
          >
            <option value="" disabled>{{ 'exercises.form.choose' | translate }}</option>
            @for (value of movementPatterns; track value) {
              <option [value]="value" [selected]="value === movementPattern()">
                {{ 'exercises.value.movementPattern.' + value | translate }}
              </option>
            }
          </select>
        </gp-field>

        <fieldset class="group" [attr.aria-describedby]="muscleHintId">
          <legend class="label">
            {{ 'exercises.form.muscles' | translate }}
            <span class="required">{{ 'exercises.form.required' | translate }}</span>
          </legend>
          <p class="hint" [id]="muscleHintId">
            @if (muscleGroups()[0]; as primary) {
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
                [selected]="muscleGroups().includes(value)"
                (click)="toggleMuscle(value)"
              >
                {{ 'exercises.value.muscleGroup.' + value | translate }}
              </button>
            }
          </div>
          @if (errorFor('muscleGroups'); as error) {
            <p class="error" role="alert">{{ error }}</p>
          }
        </fieldset>

        <fieldset class="group">
          <legend class="label">
            {{ 'exercises.form.equipment' | translate }}
            <span class="required">{{ 'exercises.form.required' | translate }}</span>
          </legend>
          <div class="chips">
            @for (value of equipments; track value) {
              <button
                gpChip
                type="button"
                [selected]="equipment() === value"
                (click)="equipment.set(value)"
              >
                {{ 'exercises.value.equipment.' + value | translate }}
              </button>
            }
          </div>
          @if (errorFor('equipment'); as error) {
            <p class="error" role="alert">{{ error }}</p>
          }
        </fieldset>

        <fieldset class="group">
          <legend class="label">{{ 'exercises.form.difficulty' | translate }}</legend>
          <div class="chips">
            @for (value of difficulties; track value) {
              <button
                gpChip
                type="button"
                [selected]="difficulty() === value"
                (click)="difficulty.set(difficulty() === value ? null : value)"
              >
                {{ 'exercises.value.difficulty.' + value | translate }}
              </button>
            }
          </div>
        </fieldset>

        <gp-field [label]="'exercises.form.tracking' | translate" [required]="true">
          <select
            gpInput
            [value]="defaultTrackingType()"
            (change)="defaultTrackingType.set($any($event.target).value)"
          >
            @for (value of trackingTypes; track value) {
              <option [value]="value" [selected]="value === defaultTrackingType()">
                {{ 'exercises.value.trackingType.' + value | translate }}
              </option>
            }
          </select>
        </gp-field>

        <gp-switch
          [label]="'exercises.form.unilateral' | translate"
          [hint]="'exercises.form.unilateralHint' | translate"
          [value]="unilateral()"
          (valueChange)="unilateral.set($event)"
        />

        <gp-field [label]="'exercises.form.description' | translate">
          <textarea
            gpInput
            rows="5"
            [attr.maxlength]="maxDescription"
            [value]="description()"
            (input)="description.set($any($event.target).value)"
          ></textarea>
        </gp-field>

        <div class="generate" data-testid="exercise-generate">
          <button
            gpButton="secondary"
            type="button"
            [disabled]="generating() || !aiEnabled() || !online() || !nameOwn().trim()"
            [attr.aria-describedby]="generateHint() ? generateHintId : null"
            (click)="generate()"
          >
            <gp-icon name="sparkle" />
            {{
              (generating() ? 'exercises.form.generating' : 'exercises.form.generate') | translate
            }}
          </button>
          @if (generateHint(); as hint) {
            <p class="hint" [id]="generateHintId">{{ hint | translate }}</p>
          }
          @if (suggestion(); as text) {
            <div
              class="suggestion"
              role="region"
              [attr.aria-label]="'exercises.form.suggestion' | translate"
            >
              <p class="suggestion-label">{{ 'exercises.form.suggestion' | translate }}</p>
              <p class="suggestion-text">{{ text }}</p>
              <div class="buttons">
                <button gpButton type="button" (click)="useSuggestion()">
                  {{ 'exercises.form.suggestionUse' | translate }}
                </button>
                <button gpButton="secondary" type="button" (click)="suggestion.set(null)">
                  {{ 'exercises.form.suggestionDiscard' | translate }}
                </button>
              </div>
            </div>
          }
          @if (generateError(); as error) {
            <p class="error" role="alert">
              {{ 'exercises.form.generateError.' + error | translate }}
            </p>
          }
        </div>

        @if (failed()) {
          <p class="error" role="alert">{{ 'exercises.form.saveFailed' | translate }}</p>
        }

        <div class="buttons">
          <button gpButton type="submit" data-testid="exercise-form-save" [disabled]="busy()">
            {{ 'exercises.form.save' | translate }}
          </button>
          <button gpButton="secondary" type="button" (click)="cancel()">
            {{ 'exercises.form.cancel' | translate }}
          </button>
        </div>
      </form>
    }
  `,
  styles: `
    :host {
      display: block;
    }

    .form {
      display: grid;
      gap: var(--gp-space-5);
    }

    .title {
      font: var(--gp-text-title-l);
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

    .similar {
      display: grid;
      gap: var(--gp-space-2);
      padding: var(--gp-space-3) var(--gp-space-4);
      border-radius: var(--gp-radius-m);
      background:
        linear-gradient(var(--gp-color-notice-tint), var(--gp-color-notice-tint)),
        var(--gp-color-surface);
    }

    .similar-list {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .similar-item {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--gp-space-2) var(--gp-space-3);
    }

    .similar-name {
      flex: 1;
      min-width: 8rem;
      font-weight: 600;
    }

    .generate {
      display: grid;
      gap: var(--gp-space-2);
      justify-items: start;
    }

    .hint {
      margin: 0;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .suggestion {
      display: grid;
      gap: var(--gp-space-2);
      width: 100%;
      padding: var(--gp-space-3);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
    }

    .suggestion-label {
      margin: 0;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .suggestion-text {
      margin: 0;
      white-space: pre-line;
    }

    .buttons {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ExerciseForm {
  private readonly library = inject(ExerciseLibraryService);
  private readonly own = inject(OwnExerciseService);
  private readonly router = inject(Router);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);
  protected readonly lang = inject(PreferencesService).language;
  private readonly describer = inject(ExerciseDescriptionService);
  protected readonly aiEnabled = inject(SettingsService).aiEnabled;
  protected readonly online = inject(ConnectivityService).online;

  /** Eigene Übung bearbeiten (`/exercises/:id/edit`). */
  readonly id = input<string>();
  /** Übung als eigene Variante kopieren (`/exercises/new?copy=…`). */
  readonly copy = input<string>();
  /** Vorbelegter Name, z. B. aus dem leeren Suchergebnis (`/exercises/new?name=…`). */
  readonly name = input<string>('');

  protected readonly maxName = MAX_NAME;
  protected readonly maxDescription = MAX_DESCRIPTION;
  protected readonly categories = CATEGORIES;
  protected readonly movementPatterns = MOVEMENT_PATTERNS;
  protected readonly muscles = MUSCLE_GROUPS;
  protected readonly equipments = EQUIPMENT;
  protected readonly difficulties = DIFFICULTIES;
  protected readonly trackingTypes = TRACKING_TYPES;
  protected readonly muscleHintId = 'exercise-form-muscles-hint';

  protected readonly nameOwn = signal('');
  protected readonly nameOther = signal('');
  protected readonly description = signal('');
  protected readonly category = signal('');
  protected readonly movementPattern = signal('');
  protected readonly equipment = signal('');
  protected readonly muscleGroups = signal<string[]>([]);
  protected readonly difficulty = signal<string | null>(null);
  protected readonly defaultTrackingType = signal('reps_weight');
  protected readonly unilateral = signal(false);
  protected readonly submitted = signal(false);
  protected readonly busy = signal(false);
  protected readonly failed = signal(false);
  /** „Beschreibung generieren“ (#102): Vorschlag, den die Person übernimmt oder verwirft. */
  protected readonly generating = signal(false);
  protected readonly suggestion = signal<string | null>(null);
  protected readonly generateError = signal<string | null>(null);
  protected readonly generateHintId = 'exercise-form-generate-hint';
  // Nicht über gpOnlineOnly: das setzt „disabled“ selbst und überschriebe die übrigen Gründe
  protected readonly generateHint = computed(() =>
    !this.aiEnabled()
      ? 'exercises.form.generateDisabled'
      : !this.online()
        ? 'ui.onlineOnly.reason'
        : !this.nameOwn().trim()
          ? 'exercises.form.generateNeedsName'
          : null,
  );

  /** Übung, aus der das Formular gefüllt wurde (Bearbeiten oder Kopie); bewahrt Felder, die es nicht zeigt. */
  private readonly source = signal<LibraryExercise | null>(null);
  private filled = false;

  protected readonly otherLang = computed(() => (this.lang() === 'de' ? 'en' : 'de'));

  protected readonly title = computed(() =>
    this.id()
      ? 'exercises.form.titleEdit'
      : this.copy()
        ? 'exercises.form.titleCopy'
        : 'exercises.form.titleNew',
  );

  /** Ausgangsübung aus Spiegel oder eigener Tabelle; `undefined`, solange die Datenbank liest. */
  private readonly origin = computed(() => {
    const id = this.id() ?? this.copy();
    if (!id) return null;
    const all = this.library.exercises();
    return all === null ? undefined : (all.find((exercise) => exercise.id === id) ?? null);
  });

  protected readonly state = computed(() => {
    const origin = this.origin();
    if (origin === undefined) return 'loading';
    if (this.id() && (origin === null || origin.visibility !== 'private')) return 'notEditable';
    return 'ready';
  });

  private readonly index = computed(() => {
    const all = this.library.exercises();
    return all === null ? null : new ExerciseSearchIndex(all.filter(isListed));
  });

  /** „Meinst du …?“: nur beim Anlegen, nicht beim Bearbeiten der eigenen Übung. */
  protected readonly similar = computed(() => {
    if (this.id()) return [];
    const exclude = new Set([this.copy() ?? '']);
    return (
      this.index()?.similar([this.nameOwn(), this.nameOther()], { lang: this.lang(), exclude }) ??
      []
    );
  });

  private readonly errors = computed(() => {
    const errors = new Set<FormError>();
    if (!this.nameOwn().trim() && !this.nameOther().trim()) errors.add('name');
    if (!this.category()) errors.add('category');
    if (!this.movementPattern()) errors.add('movementPattern');
    if (!this.equipment()) errors.add('equipment');
    if (this.muscleGroups().length === 0) errors.add('muscleGroups');
    return errors;
  });

  constructor() {
    // Einmal füllen, sobald die Ausgangsübung gelesen ist; spätere Abgleiche überschreiben keine Eingaben
    effect(() => {
      const origin = this.origin();
      const preset = this.name();
      if (this.filled || origin === undefined) return;
      untracked(() => {
        this.filled = true;
        if (origin) this.fill(origin);
        else if (preset) this.nameOwn.set(preset.slice(0, MAX_NAME));
      });
    });
  }

  protected errorFor(field: FormError): string | null {
    if (!this.submitted() || !this.errors().has(field)) return null;
    return this.translate.instant(
      field === 'muscleGroups' ? 'exercises.form.musclesMissing' : 'error.field.notBlank',
    ) as string;
  }

  protected displayName(exercise: LibraryExercise): string {
    return this.lang() === 'de' ? exercise.nameDe : exercise.nameEn;
  }

  /** Die erste gewählte Muskelgruppe ist die Hauptmuskelgruppe. */
  protected toggleMuscle(value: string): void {
    this.muscleGroups.update((current) =>
      current.includes(value) ? current.filter((m) => m !== value) : [...current, value],
    );
  }

  /** „Diese verwenden“: zur vorhandenen Übung statt eine neue anzulegen. */
  protected use(exercise: LibraryExercise): void {
    void this.router.navigate(['/exercises', exercise.id]);
  }

  protected async generate(): Promise<void> {
    const name = this.nameOwn().trim();
    if (!name || this.generating()) return;
    this.generating.set(true);
    this.generateError.set(null);
    this.suggestion.set(null);
    try {
      const result = await this.describer.describe({
        name,
        muscleGroups: this.muscleGroups(),
        equipment: this.equipment() || null,
        language: this.lang(),
      });
      if ('description' in result) this.suggestion.set(result.description);
      else this.generateError.set(result.error);
    } finally {
      this.generating.set(false);
    }
  }

  /** Vorschlag übernehmen: ersetzt die Beschreibung, bleibt aber bis zum Speichern änderbar. */
  protected useSuggestion(): void {
    const text = this.suggestion();
    if (text) this.description.set(text.slice(0, this.maxDescription));
    this.suggestion.set(null);
  }

  protected cancel(): void {
    const id = this.id() ?? this.copy();
    void this.router.navigate(id ? ['/exercises', id] : ['/exercises']);
  }

  protected async save(): Promise<void> {
    this.submitted.set(true);
    if (this.errors().size > 0 || this.busy()) return;
    this.busy.set(true);
    this.failed.set(false);
    try {
      const draft = this.draft();
      const editing = this.id();
      let id: string;
      if (editing) {
        await this.own.update(editing, draft);
        id = editing;
      } else {
        id = await this.own.create(draft);
      }
      this.toasts.show(
        this.translate.instant(editing ? 'exercises.form.updated' : 'exercises.form.created'),
      );
      await this.router.navigate(['/exercises', id], { replaceUrl: true });
    } catch {
      this.failed.set(true);
    } finally {
      this.busy.set(false);
    }
  }

  private fill(exercise: LibraryExercise): void {
    const draft = draftOf(exercise);
    const de = this.lang() === 'de';
    const copySuffix = this.copy()
      ? ` (${this.translate.instant('exercises.form.variantSuffix') as string})`
      : '';
    this.source.set(exercise);
    this.nameOwn.set(((de ? draft.nameDe : draft.nameEn) + copySuffix).slice(0, MAX_NAME));
    this.nameOther.set((de ? draft.nameEn : draft.nameDe).slice(0, MAX_NAME));
    this.description.set((de ? draft.descriptionDe : draft.descriptionEn) ?? '');
    this.category.set(draft.category);
    this.movementPattern.set(draft.movementPattern);
    this.equipment.set(draft.equipment);
    this.muscleGroups.set(draft.muscleGroups);
    this.difficulty.set(draft.difficulty);
    this.defaultTrackingType.set(draft.defaultTrackingType);
    this.unilateral.set(draft.unilateral);
  }

  /** Beide Namen sind Pflicht: Ein fehlender kommt aus der anderen Sprache. */
  private draft(): ExerciseDraft {
    const own = this.nameOwn().trim() || this.nameOther().trim();
    const other = this.nameOther().trim() || own;
    const de = this.lang() === 'de';
    const source = this.source();
    const description = this.description().trim() || null;
    // Beschreibung der anderen Sprache nur beim Bearbeiten behalten; eine Kopie bekommt eigene Texte
    const otherDescription =
      this.id() && source ? (de ? source.descriptionEn : source.descriptionDe) : null;
    const tracking = this.defaultTrackingType();
    const sourceTypes = source?.trackingTypes ?? [];
    return {
      nameDe: de ? own : other,
      nameEn: de ? other : own,
      descriptionDe: de ? description : otherDescription,
      descriptionEn: de ? otherDescription : description,
      aliases: this.id() && source ? [...source.aliases] : [],
      category: this.category(),
      movementPattern: this.movementPattern(),
      equipment: this.equipment(),
      muscleGroups: this.muscleGroups(),
      difficulty: this.difficulty(),
      defaultTrackingType: tracking,
      trackingTypes: sourceTypes.includes(tracking) ? [...sourceTypes] : [tracking],
      unilateral: this.unilateral(),
    };
  }
}
