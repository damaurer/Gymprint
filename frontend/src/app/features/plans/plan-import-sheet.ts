import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import type { LibraryExercise } from '../../core/exercises/exercise-library';
import { PlanFileError, type PlanFileErrorCode } from '../../core/plans/plan-file';
import { PlanFileService, type PlanImportPreview } from '../../core/plans/plan-file.service';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

export interface PlanImportSheetData {
  /** Gewählte oder über das Teilen-Menü übergebene Datei; `null`, wenn das Teilen keine Datei mitbrachte. */
  readonly file: Blob | null;
}

type ViewState =
  | { readonly kind: 'loading' }
  | { readonly kind: 'error'; readonly code: PlanFileErrorCode | 'noFile' | 'failed' }
  | { readonly kind: 'preview'; readonly preview: PlanImportPreview };

/**
 * Import-Dialog (#63, FA-PLAN-09) aus `Plaene`: liest die Datei und gleicht sie trocken ab, zeigt Planname, Anzahl
 * Übungen, neu anzulegende eigene Übungen und zugeordnete vorhandene (Dubletten), dann „Importieren“. Alles lokal,
 * also auch offline. Schließt mit der ID des neuen Plans.
 */
@Component({
  selector: 'gp-plan-import-sheet',
  imports: [Button, Icon, TranslatePipe],
  template: `
    <h2 class="title">{{ 'plans.import.title' | translate }}</h2>
    @let view = state();
    @switch (view.kind) {
      @case ('loading') {
        <p class="hint" role="status">{{ 'plans.import.reading' | translate }}</p>
      }
      @case ('error') {
        <p class="error" role="alert" data-testid="plan-import-error">
          {{ 'plans.import.error.' + view.code | translate }}
        </p>
        <div class="buttons">
          <button gpButton="secondary" type="button" (click)="ref.close()">
            {{ 'plans.import.close' | translate }}
          </button>
        </div>
      }
      @case ('preview') {
        @let preview = view.preview;
        <section class="preview" data-testid="plan-import-preview" aria-labelledby="import-name">
          @if (preview.resolved.format === 'localift') {
            <p class="eyebrow">{{ 'plans.import.fromLocalift' | translate }}</p>
          }
          <h3 id="import-name" class="name">{{ preview.name }}</h3>
          <p class="hint">
            {{
              preview.exerciseCount === 1
                ? ('plans.list.exercisesOne' | translate)
                : ('plans.list.exercises' | translate: { count: preview.exerciseCount })
            }}
          </p>
          @if (preview.nameTaken) {
            <p class="note" data-testid="plan-import-name-taken">
              {{ 'plans.import.nameTaken' | translate: { name: preview.name } }}
            </p>
          }
          @if (preview.newExercises.length > 0) {
            <h4 class="subtitle">{{ 'plans.import.newExercises' | translate }}</h4>
            <ul class="list" role="list" data-testid="plan-import-new">
              @for (name of preview.newExercises; track $index) {
                <li>{{ name }}</li>
              }
            </ul>
          }
          @if (preview.matchedExercises.length > 0) {
            <h4 class="subtitle">{{ 'plans.import.matchedExercises' | translate }}</h4>
            <ul class="list" role="list" data-testid="plan-import-matched">
              @for (exercise of preview.matchedExercises; track exercise.id) {
                <li>{{ name(exercise) }}</li>
              }
            </ul>
          }
          <p class="hint">{{ 'plans.import.copyHint' | translate }}</p>
        </section>
        <div class="buttons">
          <button
            gpButton
            type="button"
            data-testid="plan-import-confirm"
            [disabled]="busy()"
            (click)="confirm(preview)"
          >
            <gp-icon name="check" />
            {{ 'plans.import.confirm' | translate }}
          </button>
          <button gpButton="secondary" type="button" (click)="ref.close()">
            {{ 'plans.import.cancel' | translate }}
          </button>
        </div>
      }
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

    .preview {
      display: grid;
      gap: var(--gp-space-2);
    }

    .eyebrow {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .name {
      font: var(--gp-text-title-m);
      overflow-wrap: anywhere;
    }

    .subtitle {
      margin-top: var(--gp-space-2);
      font: var(--gp-text-body);
    }

    .hint {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .note {
      padding: var(--gp-space-2) var(--gp-space-3);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
      font: var(--gp-text-body-s);
    }

    .error {
      color: var(--gp-color-error-text);
    }

    .list {
      display: grid;
      gap: var(--gp-space-1);
      margin: 0;
      padding-left: var(--gp-space-5);
      font: var(--gp-text-body-s);
      overflow-wrap: anywhere;
    }

    .buttons {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PlanImportSheet {
  private readonly data = inject<PlanImportSheetData>(SHEET_DATA);
  protected readonly ref = inject<SheetRef<string>>(SheetRef);
  private readonly files = inject(PlanFileService);
  private readonly language = inject(PreferencesService).language;

  protected readonly state = signal<ViewState>({ kind: 'loading' });
  protected readonly busy = signal(false);

  constructor() {
    void this.read();
  }

  protected name(exercise: LibraryExercise): string {
    return this.language() === 'de'
      ? exercise.nameDe || exercise.nameEn
      : exercise.nameEn || exercise.nameDe;
  }

  protected async confirm(preview: PlanImportPreview): Promise<void> {
    if (this.busy()) return;
    this.busy.set(true);
    try {
      const id = await this.files.import(preview.resolved);
      this.ref.close(id);
    } catch {
      this.state.set({ kind: 'error', code: 'failed' });
    } finally {
      this.busy.set(false);
    }
  }

  private async read(): Promise<void> {
    if (!this.data.file) {
      this.state.set({ kind: 'error', code: 'noFile' });
      return;
    }
    try {
      this.state.set({ kind: 'preview', preview: await this.files.preview(this.data.file) });
    } catch (error) {
      this.state.set({
        kind: 'error',
        code: error instanceof PlanFileError ? error.code : 'failed',
      });
    }
  }
}
