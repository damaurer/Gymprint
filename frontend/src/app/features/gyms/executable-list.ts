import {
  ChangeDetectionStrategy,
  Component,
  type WritableSignal,
  computed,
  inject,
  input,
  signal,
} from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import {
  type LibraryExercise,
  MUSCLE_FILTERS,
  isListed,
} from '../../core/exercises/exercise-library';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { ExerciseSearchIndex } from '../../core/exercises/exercise-search';
import type { GymEquipment } from '../../core/gyms/equipment';
import type { Executable } from '../../core/gyms/executability';
import { ExecutabilityService } from '../../core/gyms/executability.service';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Chip } from '../../shared/ui/chip/chip';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';
import { ToastService } from '../../shared/ui/toast/toast.service';

/** So viele Zeilen zeigt die Liste zuerst; „Mehr anzeigen“ lädt weitere. */
const PAGE = 40;

interface Row {
  readonly exercise: LibraryExercise;
  readonly via: string;
}

/**
 * Reiter „Ausführbare Übungen“ der Gym-Seite (#85, docs/04 §5.18, FA-GYM-05): Liste nach Regel FR-11 mit
 * Muskelgruppen-Filter und Suche, je Übung „über Kabelturm, Latzug“ bzw. „ohne Gerät“. „Hier nicht möglich“ schließt
 * eine Übung im ganzen Gym aus; ausgeschlossene stehen zugeklappt darunter mit „Wieder zulassen“. Rechnet lokal und
 * aktualisiert sich bei jeder Änderung am Bestand (ab Tablet live neben den Geräten).
 */
@Component({
  selector: 'gp-executable-list',
  imports: [Button, Chip, EmptyState, Icon, TranslatePipe],
  template: `
    @if (executable() === null) {
      <p class="hint" role="status">{{ 'gyms.exercises.loading' | translate }}</p>
    } @else {
      <label class="search">
        <gp-icon name="search" />
        <input
          class="gp-input"
          type="search"
          autocomplete="off"
          data-testid="executable-search"
          [attr.aria-label]="'gyms.exercises.searchLabel' | translate"
          [placeholder]="'gyms.exercises.searchPlaceholder' | translate"
          [value]="query()"
          (input)="query.set($any($event.target).value)"
        />
      </label>
      <div class="chips" role="group" [attr.aria-label]="'gyms.exercises.filtersLabel' | translate">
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
      </div>
      <p class="hint" role="status" data-testid="executable-count">
        {{ 'gyms.exercises.count' | translate: { count: rows().length } }}
      </p>
      @if (rows().length > 0) {
        <ul class="items" role="list" data-testid="executable-list">
          @for (row of visible(); track row.exercise.id) {
            <li class="item" data-testid="executable-row" [attr.data-exercise]="row.exercise.id">
              <span class="text">
                <span class="name">{{ name(row.exercise) }}</span>
                <span class="meta">{{ row.via }}</span>
              </span>
              @if (editable() && shared(row.exercise)) {
                <button
                  gpButton="text"
                  type="button"
                  class="exclude"
                  data-testid="executable-exclude"
                  [attr.aria-label]="
                    'gyms.exercises.excludeLabel' | translate: { name: name(row.exercise) }
                  "
                  (click)="exclude(row.exercise)"
                >
                  {{ 'gyms.exercises.exclude' | translate }}
                </button>
              }
            </li>
          }
        </ul>
        @if (rows().length > visible().length) {
          <button gpButton="secondary" type="button" (click)="shown.set(shown() + page)">
            {{ 'gyms.exercises.more' | translate: { count: rows().length - visible().length } }}
          </button>
        }
      } @else {
        <gp-empty-state
          icon="plans"
          [title]="'gyms.page.exercisesEmptyTitle' | translate"
          [text]="'gyms.page.exercisesEmpty' | translate"
        />
      }
      @if (excluded().length > 0) {
        <details class="excluded" data-testid="executable-excluded">
          <summary>
            {{ 'gyms.exercises.excluded' | translate: { count: excluded().length } }}
          </summary>
          <ul class="items" role="list">
            @for (exercise of excluded(); track exercise.id) {
              <li class="item">
                <span class="name">{{ name(exercise) }}</span>
                @if (editable()) {
                  <button
                    gpButton="text"
                    type="button"
                    data-testid="executable-allow"
                    [attr.aria-label]="
                      'gyms.exercises.allowLabel' | translate: { name: name(exercise) }
                    "
                    (click)="allow(exercise)"
                  >
                    {{ 'gyms.exercises.allow' | translate }}
                  </button>
                }
              </li>
            }
          </ul>
        </details>
      }
    }
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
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
      padding-left: calc(var(--gp-space-4) + 28px);
    }

    .chips {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }

    .hint {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .items {
      display: grid;
      gap: var(--gp-space-1);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .item {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: var(--gp-space-3);
      min-height: 56px;
      padding: var(--gp-space-2) var(--gp-space-3);
      border-bottom: 1px solid var(--gp-color-outline);
    }

    .text {
      display: grid;
      gap: 2px;
      min-width: 0;
    }

    .name {
      font: var(--gp-text-body);
      font-weight: 600;
      overflow-wrap: anywhere;
    }

    .meta {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .item button {
      flex-shrink: 0;
      min-width: 44px;
      min-height: 44px;
    }

    .excluded summary {
      min-height: 44px;
      padding: var(--gp-space-2) 0;
      color: var(--gp-color-text-secondary);
      cursor: pointer;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ExecutableList {
  private readonly executability = inject(ExecutabilityService);
  private readonly library = inject(ExerciseLibraryService);
  private readonly language = inject(PreferencesService).language;
  private readonly translate = inject(TranslateService);
  private readonly toast = inject(ToastService);

  readonly gymId = input.required<string>();
  /** Geräte des Gyms (für die Namen in „über …“). */
  readonly items = input.required<readonly GymEquipment[]>();
  readonly editable = input(false);
  /** Vorschau eines gedachten Bestands (Abhakliste, #135): rechnet mit `items` statt mit dem Bestand des Gyms. */
  readonly preview = input(false);

  protected readonly page = PAGE;
  protected readonly muscleFilters = Object.keys(MUSCLE_FILTERS);
  protected readonly query = signal('');
  protected readonly muscles = signal<readonly string[]>([]);
  protected readonly shown = signal(PAGE);

  protected readonly executable = computed<Executable[] | null>(() =>
    this.preview()
      ? this.executability.preview(this.items(), this.gymId())
      : this.executability.executableIn(this.gymId()),
  );

  private readonly byId = computed(() => {
    const map = new Map<string, LibraryExercise>();
    for (const exercise of this.library.exercises() ?? []) map.set(exercise.id, exercise);
    return map;
  });

  private readonly index = computed(() => {
    const executable = this.executable();
    if (!executable) return null;
    const byId = this.byId();
    return new ExerciseSearchIndex(
      executable.map((item) => byId.get(item.exerciseId)).filter((item) => item !== undefined),
    );
  });

  protected readonly rows = computed<Row[]>(() => {
    const index = this.index();
    const executable = this.executable();
    if (!index || !executable) return [];
    const muscles = new Set(this.muscles().flatMap((key) => MUSCLE_FILTERS[key] ?? []));
    const via = new Map(executable.map((item) => [item.exerciseId, item]));
    const names = new Map(this.items().map((item) => [item.id, item.name]));
    return index
      .search(this.query(), {
        lang: this.language(),
        filter: (exercise) =>
          muscles.size === 0 || exercise.muscleGroups.some((muscle) => muscles.has(muscle)),
      })
      .map((exercise) => ({ exercise, via: this.viaText(via.get(exercise.id)!, names) }));
  });

  protected readonly visible = computed(() => this.rows().slice(0, this.shown()));

  /** Im ganzen Gym ausgeschlossene Übungen. */
  protected readonly excluded = computed(() => {
    const byId = this.byId();
    return this.executability
      .overridesOf(this.gymId())
      .filter((item) => item.kind === 'excluded' && item.equipmentId === null)
      .map((item) => byId.get(item.exerciseId))
      .filter((item): item is LibraryExercise => item !== undefined && isListed(item))
      .sort((a, b) => this.name(a).localeCompare(this.name(b)));
  });

  /**
   * Nur Übungen für alle lassen sich im Gym ausschließen: Eine eigene, nicht vorgeschlagene Übung (z. B. Körpergewicht)
   * sieht nur ihr Eigentümer, der Server lehnt eine Anpassung dafür ab (`equipment-exercise-unavailable`).
   */
  protected shared(exercise: LibraryExercise): boolean {
    return exercise.visibility !== 'private';
  }

  protected name(exercise: LibraryExercise): string {
    return (this.language() === 'de' ? exercise.nameDe : exercise.nameEn) || exercise.nameDe;
  }

  protected toggle(list: WritableSignal<readonly string[]>, value: string): void {
    list.update((values) =>
      values.includes(value) ? values.filter((v) => v !== value) : [...values, value],
    );
    this.shown.set(PAGE);
  }

  protected async exclude(exercise: LibraryExercise): Promise<void> {
    await this.executability.setOverride(this.gymId(), exercise.id, null, 'excluded');
    this.toast.show(this.t('gyms.exercises.excludedToast', { name: this.name(exercise) }));
  }

  protected async allow(exercise: LibraryExercise): Promise<void> {
    await this.executability.setOverride(this.gymId(), exercise.id, null, null);
    this.toast.show(this.t('gyms.exercises.allowedToast', { name: this.name(exercise) }));
  }

  private viaText(item: Executable, names: ReadonlyMap<string, string>): string {
    const devices = [...new Set(item.equipmentIds.map((id) => names.get(id)).filter(Boolean))];
    if (devices.length > 0) return this.t('gyms.exercises.via', { devices: devices.join(', ') });
    return this.t('gyms.exercises.anywhere');
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
