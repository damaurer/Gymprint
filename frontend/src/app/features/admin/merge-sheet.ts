import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { type LibraryExercise, isListed } from '../../core/exercises/exercise-library';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { ExerciseSearchIndex } from '../../core/exercises/exercise-search';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { Button } from '../../shared/ui/button/button';
import { Field, Input } from '../../shared/ui/form/field';
import { OriginBadge } from '../exercises/origin-badge';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

export interface MergeSheetData {
  /** Die Übung, die in eine andere aufgeht. */
  readonly source: LibraryExercise;
  /** Vorbelegter Suchtext, z. B. der Name einer ähnlichen Übung. */
  readonly query?: string;
}

/** Höchstens so viele Treffer zur Auswahl. */
const MAX_RESULTS = 8;

/**
 * Ziel einer Zusammenführung wählen (#57, Benutzerhandbuch 12.1): Suche über die gespiegelte Bibliothek (nur
 * auswählbare Übungen für alle, ohne die Quelle). Schließt mit der gewählten Übung.
 */
@Component({
  selector: 'gp-merge-sheet',
  imports: [Button, Field, Input, OriginBadge, TranslatePipe],
  template: `
    <div class="sheet">
      <h2 class="title">{{ 'admin.review.mergeTitle' | translate }}</h2>
      <p class="hint">
        {{ 'admin.review.mergeHint' | translate: { name: name(data.source) } }}
      </p>
      <gp-field [label]="'admin.review.mergeSearch' | translate">
        <input
          gpInput
          type="search"
          autocomplete="off"
          data-testid="merge-search"
          [value]="query()"
          (input)="query.set($any($event.target).value)"
        />
      </gp-field>
      <ul class="results" role="list">
        @for (exercise of results(); track exercise.id) {
          <li class="result">
            <span class="name">{{ name(exercise) }}</span>
            <gp-origin-badge [exercise]="exercise" />
            <button gpButton="secondary" type="button" (click)="ref.close(exercise)">
              {{ 'admin.review.mergeChoose' | translate }}
            </button>
          </li>
        } @empty {
          @if (query().trim()) {
            <li class="hint">{{ 'admin.review.mergeNone' | translate }}</li>
          }
        }
      </ul>
      <div class="buttons">
        <button gpButton="secondary" type="button" (click)="ref.close()">
          {{ 'exercises.form.cancel' | translate }}
        </button>
      </div>
    </div>
  `,
  styles: `
    .sheet {
      display: grid;
      gap: var(--gp-space-4);
    }

    .title {
      font: var(--gp-text-title-m);
    }

    .hint {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    .results {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .result {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--gp-space-2) var(--gp-space-3);
    }

    .name {
      flex: 1;
      min-width: 8rem;
      font-weight: 600;
    }

    .buttons {
      display: flex;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class MergeSheet {
  protected readonly ref = inject<SheetRef<LibraryExercise>>(SheetRef);
  protected readonly data = inject<MergeSheetData>(SHEET_DATA);
  private readonly library = inject(ExerciseLibraryService);
  private readonly lang = inject(PreferencesService).language;

  protected readonly query = signal(this.data.query ?? '');

  private readonly index = computed(() => {
    const all = this.library.exercises() ?? [];
    return new ExerciseSearchIndex(
      all.filter(
        (exercise) =>
          exercise.visibility === 'public' &&
          isListed(exercise) &&
          exercise.id !== this.data.source.id,
      ),
    );
  });

  protected readonly results = computed(() =>
    this.query().trim()
      ? this.index().search(this.query(), { lang: this.lang() }).slice(0, MAX_RESULTS)
      : [],
  );

  protected name(exercise: Pick<LibraryExercise, 'nameDe' | 'nameEn'>): string {
    return this.lang() === 'de' ? exercise.nameDe : exercise.nameEn;
  }
}
