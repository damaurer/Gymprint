import { ScrollingModule } from '@angular/cdk/scrolling';
import {
  ChangeDetectionStrategy,
  Component,
  type WritableSignal,
  computed,
  inject,
  signal,
} from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import {
  EQUIPMENT,
  type LibraryExercise,
  MUSCLE_FILTERS,
  isListed,
} from '../../core/exercises/exercise-library';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { ExerciseSearchIndex } from '../../core/exercises/exercise-search';
import { NumberPipe } from '../../core/format/format.pipes';
import { ExecutabilityService } from '../../core/gyms/executability.service';
import { PLAN_LIMITS } from '../../core/plans/plan';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { Icon } from '../../shared/icon/icon';
import { ExerciseThumb } from '../exercises/exercise-thumb';
import { HowToSheet, type HowToSheetData, howToData } from '../exercises/how-to-sheet';
import { AskCoach } from '../../shared/ask-coach/ask-coach';
import { Button } from '../../shared/ui/button/button';
import { Chip } from '../../shared/ui/chip/chip';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';
import { SheetService } from '../../shared/ui/sheet/sheet.service';

export interface ExercisePickerData {
  /** Übungen, die schon im Plan stehen (Kennzeichen „im Plan“). */
  readonly inPlan: readonly string[];
  /** Wie viele Übungen der Plan noch aufnehmen kann. */
  readonly remaining: number;
}

/** Höhe einer Zeile samt Abstand; die Liste ist virtualisiert und braucht sie fest. */
const ROW_HEIGHT = 72;

/**
 * Bildschirm `UebungAuswahl` (#59, docs/04 §5.5, FA-PLAN-04): Suche und Filter-Chips (Muskelgruppe, Equipment) über den
 * Index auf dem Gerät, also auch offline; Mehrfachauswahl mit Zähler. Schließt mit den gewählten Übungs-IDs in der
 * Reihenfolge der Auswahl. Erster Chip ist „in meinem Gym ausführbar“ (#85, FR-11 über
 * `ExecutabilityService.inMyGym`); ohne festes Gym fehlt er, ein Hinweis sagt warum. Jede Zeile zeigt vorn die
 * Ausführung als Vorschaubild, das Clip und Beschreibung groß öffnet (ADR 0118).
 */
@Component({
  selector: 'gp-exercise-picker',
  imports: [
    AskCoach,
    Button,
    Chip,
    ExerciseThumb,
    Icon,
    NumberPipe,
    ScrollingModule,
    TranslatePipe,
  ],
  template: `
    <h2 class="title">{{ 'plans.picker.title' | translate }}</h2>
    <p class="counter" role="status" data-testid="picker-count">
      @switch (selected().length) {
        @case (0) {
          {{ 'plans.picker.selectedNone' | translate }}
        }
        @case (1) {
          {{ 'plans.picker.selectedOne' | translate }}
        }
        @default {
          {{ 'plans.picker.selected' | translate: { count: selected().length } }}
        }
      }
    </p>
    <label class="search">
      <gp-icon name="search" />
      <input
        class="gp-input"
        type="search"
        autocomplete="off"
        enterkeyhint="search"
        data-testid="picker-search"
        [attr.aria-label]="'plans.picker.searchLabel' | translate"
        [placeholder]="'plans.picker.searchPlaceholder' | translate"
        [value]="query()"
        (input)="query.set($any($event.target).value)"
      />
    </label>
    <div class="chips" role="group" [attr.aria-label]="'plans.picker.filtersLabel' | translate">
      @if (inMyGym() !== null) {
        <button
          gpChip
          type="button"
          data-testid="picker-my-gym"
          [selected]="myGymOnly()"
          (click)="myGymOnly.set(!myGymOnly())"
        >
          {{ 'plans.picker.myGym' | translate }}
        </button>
      }
      @for (muscle of muscleFilters; track muscle) {
        <button
          gpChip
          type="button"
          [selected]="muscles().includes(muscle)"
          (click)="toggle(muscles, muscle)"
        >
          {{ 'exercises.muscleFilter.' + muscle | translate }}
        </button>
      }
      @for (value of equipmentFilters; track value) {
        <button
          gpChip
          type="button"
          [selected]="equipment().includes(value)"
          (click)="toggle(equipment, value)"
        >
          {{ 'exercises.value.equipment.' + value | translate }}
        </button>
      }
    </div>
    @if (!hasGym()) {
      <p class="hint" data-testid="picker-no-gym">{{ 'plans.picker.noGym' | translate }}</p>
    }

    @if (index() === null) {
      <p class="hint" role="status">{{ 'plans.picker.loading' | translate }}</p>
    } @else {
      <p class="hint" data-testid="picker-results">
        {{
          results().length === 1
            ? ('plans.picker.resultsOne' | translate)
            : ('plans.picker.results' | translate: { count: results().length | gpNumber })
        }}
        ·
        @if (left() > 0) {
          {{ 'plans.picker.limit' | translate: { count: left() } }}
        } @else {
          {{ 'plans.picker.limitReached' | translate: { max: maxExercises } }}
        }
      </p>
      @if (results().length > 0) {
        <cdk-virtual-scroll-viewport
          class="viewport"
          [itemSize]="rowHeight"
          [minBufferPx]="rowHeight * 6"
          [maxBufferPx]="rowHeight * 12"
        >
          <ul class="items" role="list" data-testid="picker-list">
            <li
              *cdkVirtualFor="let exercise of results(); trackBy: trackId; let i = index"
              class="item"
              [attr.aria-setsize]="results().length"
              [attr.aria-posinset]="i + 1"
            >
              @let chosen = selected().includes(exercise.id);
              <!-- Ausführung vor der Wahl ansehen (ADR 0118): Vorschaubild öffnet Clip und Beschreibung groß -->
              <button
                type="button"
                class="thumb"
                data-testid="picker-how-to"
                [attr.aria-label]="'workout.howToOpen' | translate: { name: name(exercise) }"
                (click)="showHowTo(exercise)"
              >
                <gp-exercise-thumb [exercise]="exercise" />
              </button>
              <button
                type="button"
                class="row"
                data-testid="picker-row"
                [class.chosen]="chosen"
                [attr.aria-pressed]="chosen"
                [disabled]="!chosen && left() === 0"
                (click)="toggleExercise(exercise.id)"
              >
                <span class="text">
                  <span class="name">{{ name(exercise) }}</span>
                  <span class="meta">
                    {{ meta(exercise) }}
                    @if (inPlan.has(exercise.id)) {
                      · {{ 'plans.picker.inPlan' | translate }}
                    }
                  </span>
                </span>
                <span class="mark" aria-hidden="true">
                  <gp-icon [name]="chosen ? 'check' : 'plus'" />
                </span>
              </button>
            </li>
          </ul>
        </cdk-virtual-scroll-viewport>
      } @else {
        <p class="hint" data-testid="picker-empty">{{ 'plans.picker.empty' | translate }}</p>
        @if (query().trim(); as search) {
          <!-- Unbekannte Übung: der Trainer sucht sie im Web (#102) -->
          <gp-ask-coach [query]="search" (asked)="done()" />
        }
      }
    }

    <button gpButton type="button" class="done" data-testid="picker-done" (click)="done()">
      @switch (selected().length) {
        @case (0) {
          {{ 'plans.picker.done' | translate }}
        }
        @case (1) {
          {{ 'plans.picker.addOne' | translate }}
        }
        @default {
          {{ 'plans.picker.add' | translate: { count: selected().length } }}
        }
      }
    </button>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .counter {
      color: var(--gp-color-action-text);
      font: var(--gp-text-body-s);
      font-weight: 600;
    }

    .search {
      position: relative;
      display: block;
    }

    .search gp-icon {
      position: absolute;
      top: 50%;
      left: var(--gp-space-4);
      color: var(--gp-color-text-muted);
      transform: translateY(-50%);
      pointer-events: none;
    }

    .search input {
      padding-left: calc(var(--gp-space-4) * 2 + 20px);
    }

    .chips {
      display: flex;
      gap: var(--gp-space-2);
      padding: var(--gp-space-2) 0;
      overflow-x: auto;
      scrollbar-width: none;
    }

    .chips > * {
      flex: none;
    }

    .hint {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .viewport {
      height: min(48dvh, 440px);
    }

    .items {
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .item {
      display: flex;
      gap: var(--gp-space-2);
      height: var(--picker-row-height);
      padding-bottom: var(--gp-space-2);
    }

    .thumb {
      flex: none;
      padding: 0;
      border: 1px solid transparent;
      border-radius: var(--gp-radius-m);
      background: none;
      cursor: pointer;
      --gp-thumb-size: calc(var(--picker-row-height) - var(--gp-space-2) - 2px);
    }

    .thumb:hover {
      border-color: var(--gp-color-outline);
    }

    .row {
      display: flex;
      flex: 1;
      align-items: center;
      gap: var(--gp-space-3);
      min-width: 0;
      height: 100%;
      padding: 0 var(--gp-space-3) 0 var(--gp-space-4);
      border: 1px solid transparent;
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
      color: var(--gp-color-text);
      text-align: start;
      cursor: pointer;
    }

    .row:hover:not(:disabled) {
      border-color: var(--gp-color-outline);
    }

    .row:disabled {
      cursor: not-allowed;
      opacity: 0.6;
    }

    .row.chosen {
      border-color: var(--gp-color-action);
    }

    .text {
      display: grid;
      flex: 1;
      min-width: 0;
    }

    .name,
    .meta {
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    .name {
      font-weight: 600;
    }

    .meta {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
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

    .chosen .mark {
      background: var(--gp-color-action);
      color: var(--gp-color-on-action);
    }

    .done {
      width: 100%;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '[style.--picker-row-height]': "rowHeight + 'px'" },
})
export class ExercisePicker {
  private readonly data = inject<ExercisePickerData>(SHEET_DATA);
  private readonly ref = inject<SheetRef<string[]>>(SheetRef);
  private readonly library = inject(ExerciseLibraryService);
  private readonly language = inject(PreferencesService).language;
  private readonly translate = inject(TranslateService);
  private readonly executability = inject(ExecutabilityService);
  private readonly sheets = inject(SheetService);

  protected readonly rowHeight = ROW_HEIGHT;
  protected readonly maxExercises = PLAN_LIMITS.exercises;
  protected readonly muscleFilters = Object.keys(MUSCLE_FILTERS);
  protected readonly equipmentFilters = EQUIPMENT;
  protected readonly inPlan = new Set(this.data.inPlan);

  protected readonly query = signal('');
  protected readonly muscles = signal<readonly string[]>([]);
  protected readonly equipment = signal<readonly string[]>([]);
  protected readonly selected = signal<readonly string[]>([]);
  protected readonly myGymOnly = signal(false);
  protected readonly inMyGym = this.executability.inMyGym;
  protected readonly hasGym = computed(() => this.executability.myGymId() !== null);
  protected readonly left = computed(() => this.data.remaining - this.selected().length);

  protected readonly index = computed(() => {
    const all = this.library.exercises();
    return all === null ? null : new ExerciseSearchIndex(all.filter(isListed));
  });

  protected readonly results = computed(() => {
    const muscles = new Set(this.muscles().flatMap((key) => MUSCLE_FILTERS[key] ?? []));
    const equipment = this.equipment();
    const gym = this.myGymOnly() ? this.inMyGym() : null;
    return (
      this.index()?.search(this.query(), {
        lang: this.language(),
        filter: (exercise) =>
          (muscles.size === 0 || exercise.muscleGroups.some((m) => muscles.has(m))) &&
          (equipment.length === 0 || equipment.includes(exercise.equipment)) &&
          (gym === null || gym.has(exercise.id)),
      }) ?? []
    );
  });

  constructor() {
    void this.library.refresh();
  }

  protected name(exercise: LibraryExercise): string {
    return this.language() === 'de' ? exercise.nameDe : exercise.nameEn;
  }

  /** Hauptmuskel und Equipment wie im Artboard („Rücken · Kabelturm“). */
  protected meta(exercise: LibraryExercise): string {
    const parts = [];
    if (exercise.muscleGroups[0])
      parts.push(this.translate.instant(`exercises.value.muscleGroup.${exercise.muscleGroups[0]}`));
    parts.push(this.translate.instant(`exercises.value.equipment.${exercise.equipment}`));
    return parts.join(' · ');
  }

  protected trackId(_: number, exercise: LibraryExercise): string {
    return exercise.id;
  }

  protected toggle(list: WritableSignal<readonly string[]>, value: string): void {
    list.update((values) =>
      values.includes(value) ? values.filter((v) => v !== value) : [...values, value],
    );
  }

  protected toggleExercise(id: string): void {
    if (!this.selected().includes(id) && this.left() <= 0) return;
    this.toggle(this.selected, id);
  }

  /** Ausführung groß mit Beschreibung; die Auswahl bleibt darunter offen. */
  protected showHowTo(exercise: LibraryExercise): void {
    const data = howToData(exercise, this.language());
    this.sheets.open<void, HowToSheetData>(HowToSheet, { data, label: data.name });
  }

  protected done(): void {
    this.ref.close([...this.selected()]);
  }
}
