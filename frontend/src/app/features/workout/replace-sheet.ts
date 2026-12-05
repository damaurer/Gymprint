import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import type { LibraryExercise } from '../../core/exercises/exercise-library';
import { EquipmentPhotoService } from '../../core/gyms/equipment-photo.service';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

export interface ReplaceSheetData {
  /** Name der Übung, die ersetzt wird. */
  readonly name: string;
  /** Übung aus der Bibliothek (für „gleiches Muster“ und „gleiche Muskelgruppe“); fehlt sie, nur die Suche. */
  readonly original: LibraryExercise | null;
  /** Vorschläge nach `replacementCandidates`. */
  readonly candidates: readonly LibraryExercise[];
}

/** Gewählte Übung, `search` für die Übungsauswahl oder `photo` für „An diesem Gerät“ per Foto (#253). */
export type ReplaceChoice =
  { readonly exerciseId: string } | { readonly search: true } | { readonly photo: true };

/**
 * Ersetzen nur für heute (#72, FA-WORK-13, FR-16): Vorschläge mit gleichem Bewegungsmuster oder gleicher primärer
 * Muskelgruppe aus der Bibliothek auf dem Gerät; „Andere Übung suchen“ öffnet die Übungsauswahl. Der Plan bleibt
 * unverändert.
 */
@Component({
  selector: 'gp-replace-sheet',
  imports: [Button, Icon, OnlineOnly, TranslatePipe],
  template: `
    <h2 class="title">{{ 'workout.replace.title' | translate }}</h2>
    <p class="lead">{{ 'workout.replace.lead' | translate: { name: data.name } }}</p>
    @if (data.candidates.length > 0) {
      <ul class="options" role="list" [attr.aria-label]="'workout.replace.suggestions' | translate">
        @for (exercise of data.candidates; track exercise.id) {
          <li>
            <button
              type="button"
              class="option"
              data-testid="replace-candidate"
              [attr.data-exercise]="exercise.id"
              (click)="choose(exercise.id)"
            >
              <span class="name">{{ name(exercise) }}</span>
              <span class="hint">{{ why(exercise) }}</span>
            </button>
          </li>
        }
      </ul>
    } @else {
      <p class="lead" data-testid="replace-none">{{ 'workout.replace.none' | translate }}</p>
    }
    <button gpButton="secondary" type="button" data-testid="replace-search" (click)="search()">
      <gp-icon name="search" />
      {{ 'workout.replace.search' | translate }}
    </button>
    @if (photoEnabled()) {
      <button
        gpButton="secondary"
        type="button"
        gpOnlineOnly="equipmentPhoto.offline"
        data-testid="replace-photo"
        (click)="photo()"
      >
        <gp-icon name="camera" />
        {{ 'workout.replace.photo' | translate }}
      </button>
    }
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .lead {
      margin: 0;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .options {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .option {
      display: grid;
      gap: var(--gp-space-1);
      width: 100%;
      min-height: 56px;
      padding: var(--gp-space-3);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface-alt);
      color: var(--gp-color-text);
      text-align: start;
      cursor: pointer;
    }

    .option:hover {
      background:
        linear-gradient(var(--gp-color-action-tint), var(--gp-color-action-tint)),
        var(--gp-color-surface-alt);
    }

    .name {
      font: var(--gp-text-body);
      font-weight: 600;
    }

    .hint {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ReplaceSheet {
  protected readonly data = inject<ReplaceSheetData>(SHEET_DATA);
  private readonly ref = inject<SheetRef<ReplaceChoice>>(SheetRef);
  private readonly translate = inject(TranslateService);
  private readonly language = inject(PreferencesService).language;
  /** „An diesem Gerät (Foto)“ nur mit eingeschalteter KI (#253). */
  protected readonly photoEnabled = inject(EquipmentPhotoService).enabled;

  protected name(exercise: LibraryExercise): string {
    return (this.language() === 'de' ? exercise.nameDe : exercise.nameEn) || exercise.nameDe;
  }

  /** Warum vorgeschlagen, als Text (nie nur als Farbe): Muster, Muskelgruppe, Equipment. */
  protected why(exercise: LibraryExercise): string {
    const original = this.data.original;
    const parts: string[] = [];
    if (original && exercise.movementPattern === original.movementPattern)
      parts.push(this.t('workout.replace.samePattern'));
    if (original && exercise.muscleGroups[0] === original.muscleGroups[0])
      parts.push(this.t('workout.replace.sameMuscle'));
    parts.push(this.t(`exercises.value.equipment.${exercise.equipment}`));
    return parts.join(' · ');
  }

  protected choose(exerciseId: string): void {
    this.ref.close({ exerciseId });
  }

  protected search(): void {
    this.ref.close({ search: true });
  }

  protected photo(): void {
    this.ref.close({ photo: true });
  }

  private t(key: string): string {
    return this.translate.instant(key) as string;
  }
}
