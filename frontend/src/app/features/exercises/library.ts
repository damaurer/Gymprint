import { ScrollingModule } from '@angular/cdk/scrolling';
import { ChangeDetectionStrategy, Component, DOCUMENT, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { NavigationEnd, Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { filter, map } from 'rxjs';

import {
  type LibraryExercise,
  MUSCLE_FILTERS,
  isListed,
} from '../../core/exercises/exercise-library';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { ExerciseSearchIndex } from '../../core/exercises/exercise-search';
import { DatePipe, NumberPipe } from '../../core/format/format.pipes';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { ListDetail } from '../../layout/list-detail';
import { Icon } from '../../shared/icon/icon';
import { ActionBar } from '../../shared/ui/action-bar/action-bar';
import { Button } from '../../shared/ui/button/button';
import { Chip } from '../../shared/ui/chip/chip';
import { AskCoach } from '../../shared/ask-coach/ask-coach';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';
import { DIALOG_QUERY, SheetService } from '../../shared/ui/sheet/sheet.service';
import { Skeleton } from '../../shared/ui/skeleton/skeleton';
import { ExerciseDetail, type ExerciseDetailData, muscleText } from './exercise-detail';
import { ExerciseFilterSheet, filterLabel } from './filter-sheet';
import { ExerciseLibraryView } from './library-view';
import { OriginBadge } from './origin-badge';

/** Höhe einer Zeile samt Abstand; die Liste ist virtualisiert und braucht sie fest (docs/04 §9). */
const ROW_HEIGHT = 76;

/**
 * Bildschirme `Bibliothek` und `BibliothekLeer` (#55, docs/04 §5.9): Suchfeld, Filter-Chips in einer wischbaren
 * Reihe, virtualisierte Liste mit Name, Muskelgruppen und Herkunftskennzeichen. Sucht im Spiegel auf dem Gerät, also
 * auch offline, bei jeder Eingabe. Antippen öffnet das Detail auf dem Smartphone als Sheet, ab Tablet rechts daneben.
 */
@Component({
  selector: 'gp-exercise-library',
  imports: [
    ActionBar,
    AskCoach,
    Button,
    Chip,
    DatePipe,
    EmptyState,
    Icon,
    ListDetail,
    NumberPipe,
    OnlineOnly,
    OriginBadge,
    RouterLink,
    ScrollingModule,
    Skeleton,
    TranslatePipe,
  ],
  template: `
    <gp-list-detail
      [listLabel]="'exercises.library.list' | translate"
      [detailLabel]="'exercises.library.detail' | translate"
    >
      <!-- Smartphone: schwebend über der Navigation; ab Stufe L rechts über dem Suchfeld -->
      <gp-action-bar class="new">
        <a gpButton data-testid="exercise-new" routerLink="/exercises/new">
          <gp-icon name="plus" />
          {{ 'exercises.library.new' | translate }}
        </a>
      </gp-action-bar>
      <div class="tools">
        <label class="search">
          <gp-icon name="search" />
          <input
            class="gp-input"
            type="search"
            data-gp-search
            data-testid="exercise-search"
            autocomplete="off"
            enterkeyhint="search"
            [attr.aria-label]="'exercises.library.searchLabel' | translate"
            [placeholder]="'exercises.library.searchPlaceholder' | translate"
            [value]="view.query()"
            (input)="view.query.set($any($event.target).value)"
          />
        </label>
        <div
          class="chips"
          role="group"
          [attr.aria-label]="'exercises.library.filtersLabel' | translate"
        >
          <button
            gpChip
            type="button"
            aria-haspopup="dialog"
            data-testid="exercise-filters"
            [selected]="view.activeCount() > 0"
            (click)="openFilters()"
          >
            {{
              (view.activeCount() > 0
                ? 'exercises.library.filterCount'
                : 'exercises.library.filters'
              ) | translate: { count: view.activeCount() }
            }}
          </button>
          @for (muscle of muscleFilters; track muscle) {
            <button
              gpChip
              type="button"
              [selected]="view.isSelected('muscle', muscle)"
              (click)="view.toggle('muscle', muscle)"
            >
              {{ 'exercises.muscleFilter.' + muscle | translate }}
            </button>
          }
          @for (active of otherFilters(); track active.group + active.value) {
            <button
              gpChip
              type="button"
              [selected]="true"
              [attr.aria-label]="
                'exercises.library.removeFilter'
                  | translate: { name: label(active.group, active.value) | translate }
              "
              (click)="view.toggle(active.group, active.value)"
            >
              {{ label(active.group, active.value) | translate }}
              <gp-icon name="close" />
            </button>
          }
        </div>
      </div>

      @if (library.failed() && library.mirror(); as mirror) {
        <p class="hint" role="status">
          {{ 'exercises.library.stale' | translate: { date: mirror.checkedAt | gpDate: 'year' } }}
        </p>
      }

      @switch (status()) {
        @case ('loading') {
          <div class="loading" aria-busy="true">
            <p class="hint" role="status">{{ 'exercises.library.loading' | translate }}</p>
            <gp-skeleton class="row" />
            <gp-skeleton class="row" />
            <gp-skeleton class="row" />
          </div>
        }
        @case ('missing') {
          <gp-empty-state
            icon="cloud-off"
            [title]="'exercises.library.missingTitle' | translate"
            [text]="'exercises.library.missingText' | translate"
          >
            <button gpButton gpEmptyAction gpOnlineOnly type="button" (click)="retry()">
              {{ 'exercises.library.retry' | translate }}
            </button>
          </gp-empty-state>
        }
        @default {
          <p class="count" role="status" data-testid="exercise-count">
            {{
              results().length === 1
                ? ('exercises.library.resultsOne' | translate)
                : ('exercises.library.results' | translate: { count: results().length | gpNumber })
            }}
          </p>
          @if (results().length > 0) {
            <cdk-virtual-scroll-viewport
              scrollWindow
              class="viewport"
              [itemSize]="rowHeight"
              [minBufferPx]="rowHeight * 6"
              [maxBufferPx]="rowHeight * 12"
            >
              <ul class="items" role="list" data-testid="exercise-list">
                <li
                  *cdkVirtualFor="let exercise of results(); trackBy: trackId; let index = index"
                  class="item"
                  [attr.aria-setsize]="results().length"
                  [attr.aria-posinset]="index + 1"
                >
                  <a
                    class="row"
                    [href]="'/exercises/' + exercise.id"
                    [attr.aria-current]="exercise.id === selectedId() ? 'page' : null"
                    (click)="open($event, exercise)"
                  >
                    <span class="text">
                      <span class="name">{{ name(exercise) }}</span>
                      <span class="muscles">{{ muscles(exercise) }}</span>
                    </span>
                    <gp-origin-badge [exercise]="exercise" />
                  </a>
                </li>
              </ul>
            </cdk-virtual-scroll-viewport>
          } @else {
            <div class="empty" data-testid="exercise-empty">
              <p class="empty-text">
                {{
                  view.query().trim()
                    ? ('exercises.empty.text' | translate: { query: view.query().trim() })
                    : ('exercises.empty.textFilters' | translate)
                }}
              </p>
              <a
                gpButton
                class="big"
                data-testid="exercise-create-own"
                routerLink="/exercises/new"
                [queryParams]="view.query().trim() ? { name: view.query().trim() } : {}"
              >
                <gp-icon name="plus" />
                {{ 'exercises.empty.createOwn' | translate }}
              </a>
              @if (view.query().trim(); as query) {
                <!-- Unbekannte Übung: der Trainer sucht sie im Web (#102) -->
                <gp-ask-coach [query]="query" />
              }
              <button gpButton="secondary" type="button" (click)="view.reset()">
                {{ 'exercises.empty.reset' | translate }}
              </button>
            </div>
          }
        }
      }

      <p gpDetailEmpty class="pick">{{ 'exercises.library.pickHint' | translate }}</p>
    </gp-list-detail>
  `,
  styles: `
    @use 'breakpoints' as bp;

    .tools {
      display: grid;
      gap: var(--gp-space-3);
      margin-bottom: var(--gp-space-3);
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
      margin: 0 calc(-1 * var(--gp-space-4));
      padding: var(--gp-space-2) var(--gp-space-4);
      overflow-x: auto;
      scrollbar-width: none;
    }

    .chips > * {
      flex: none;
    }

    .chips gp-icon {
      --gp-icon-size: 16px;
    }

    .hint,
    .count,
    .pick {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    .count {
      margin-bottom: var(--gp-space-2);
    }

    .loading {
      display: grid;
      gap: var(--gp-space-2);
    }

    .loading .row {
      height: 64px;
    }

    .items {
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .item {
      height: var(--exercise-row-height);
      padding-bottom: var(--gp-space-2);
    }

    .row {
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
      height: 100%;
      padding: 0 var(--gp-space-4);
      border: 1px solid transparent;
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface);
      color: var(--gp-color-text);
      text-decoration: none;
    }

    .row:hover {
      border-color: var(--gp-color-outline);
    }

    .row[aria-current='page'] {
      border-color: var(--gp-color-action);
    }

    .text {
      display: grid;
      flex: 1;
      min-width: 0;
    }

    .name,
    .muscles {
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    .name {
      font-weight: 600;
    }

    .muscles {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .empty {
      display: grid;
      gap: var(--gp-space-4);
      justify-items: stretch;
    }

    .big {
      min-height: 64px;
    }

    /* Platz unter der Liste für die schwebende Schaltfläche „Neue Übung“ */
    :host {
      display: block;
      padding-bottom: calc(var(--gp-space-8) * 2);
    }

    @include bp.from(bp.$large) {
      :host {
        padding-bottom: 0;
      }

      .new {
        margin-bottom: var(--gp-space-3);
      }
    }

    .empty-text {
      font: var(--gp-text-body);
    }

    .pick {
      padding: var(--gp-space-8) var(--gp-space-4);
      text-align: center;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '[style.--exercise-row-height]': "rowHeight + 'px'" },
})
export class ExerciseLibrary {
  protected readonly library = inject(ExerciseLibraryService);
  protected readonly view = inject(ExerciseLibraryView);
  private readonly language = inject(PreferencesService).language;
  private readonly sheets = inject(SheetService);
  private readonly router = inject(Router);
  private readonly translate = inject(TranslateService);
  private readonly view$ = inject(DOCUMENT).defaultView;

  protected readonly rowHeight = ROW_HEIGHT;
  protected readonly muscleFilters = Object.keys(MUSCLE_FILTERS);
  protected readonly label = filterLabel;

  /** Index über alle sichtbaren Übungen; neu nur, wenn sich der Spiegel ändert. */
  private readonly index = computed(() => {
    const all = this.library.exercises();
    return all === null ? null : new ExerciseSearchIndex(all.filter(isListed));
  });

  protected readonly status = computed(() => {
    const index = this.index();
    if (index === null) return 'loading';
    if (index.size > 0) return 'ready';
    return this.library.loading() ? 'loading' : 'missing';
  });

  protected readonly results = computed(
    () =>
      this.index()?.search(this.view.query(), {
        lang: this.language(),
        filter: this.view.predicate(),
      }) ?? [],
  );

  /** Filter außer Muskelgruppen erscheinen als entfernbare Chips in der Reihe. */
  protected readonly otherFilters = computed(() =>
    this.view.active().filter((active) => active.group !== 'muscle'),
  );

  /** Übung, die ab Tablet rechts offen ist (für die Markierung in der Liste). */
  protected readonly selectedId = toSignal(
    this.router.events.pipe(
      filter((event) => event instanceof NavigationEnd),
      map(() => this.idFromUrl()),
    ),
    { initialValue: this.idFromUrl() },
  );

  constructor() {
    // Beim Öffnen prüfen, ob es eine neue Fassung gibt (höchstens alle fünf Minuten)
    void this.library.refresh();
  }

  protected name(exercise: LibraryExercise): string {
    return this.language() === 'de' ? exercise.nameDe : exercise.nameEn;
  }

  /** Bis zu zwei Muskelgruppen, Hauptmuskel zuerst. */
  protected muscles(exercise: LibraryExercise): string {
    return muscleText(this.translate, exercise);
  }

  protected trackId(_: number, exercise: LibraryExercise): string {
    return exercise.id;
  }

  protected openFilters(): void {
    this.sheets.open(ExerciseFilterSheet, {
      label: this.translate.instant('exercises.filter.title'),
    });
  }

  protected retry(): void {
    void this.library.refresh({ force: true });
  }

  /**
   * Smartphone: Detail als Sheet über der Liste, die Liste behält Suche und Scrollposition. Ab Tablet: eigene Route
   * rechts daneben, damit Links und Neuladen funktionieren. Mit Strg/Cmd oder Mittelklick öffnet der Browser selbst.
   */
  protected open(event: MouseEvent, exercise: LibraryExercise): void {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button !== 0)
      return;
    event.preventDefault();
    if (this.view$?.matchMedia(DIALOG_QUERY).matches) {
      void this.router.navigate(['/exercises', exercise.id]);
      return;
    }
    this.sheets.open<unknown, ExerciseDetailData>(ExerciseDetail, {
      label: this.name(exercise),
      data: { id: exercise.id },
    });
  }

  private idFromUrl(): string | null {
    return /^\/exercises\/([^/?#]+)/.exec(this.router.url)?.[1] ?? null;
  }
}
