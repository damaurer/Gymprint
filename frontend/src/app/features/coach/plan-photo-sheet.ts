import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  inject,
  signal,
} from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import {
  type PlanPhotoExerciseRef,
  type PlanPhotoRow,
  type PlanPhotoSet,
  type PlanPhotoView,
  adoptedRows,
  canAdopt,
  needsReview,
  planPhotoViews,
} from '../../core/coach/plan-photo';
import { PlanPhotoService } from '../../core/coach/plan-photo.service';
import type { LibraryExercise } from '../../core/exercises/exercise-library';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { FormatService } from '../../core/format/format.service';
import { type PhotoFailure, PhotoRecognitionError } from '../../core/gyms/equipment-photo.service';
import { AreaTranslationLoader } from '../../core/i18n/area-translations';
import { PLAN_LIMITS } from '../../core/plans/plan';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Field, Input } from '../../shared/ui/form/field';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';
import { SheetRef } from '../../shared/ui/sheet/sheet-ref';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import type { ExercisePickerData } from '../plans/exercise-picker';

type ViewState = 'start' | 'working' | 'result' | 'error';

/**
 * „Trainingsplan vom Foto“ im Chat (ADR 0122): Hinweis zum Bild, dann „Foto aufnehmen“ (Kamera erst nach Antippen)
 * oder „Aus Galerie wählen“. Während der Server liest, läuft das Foto als Vorschau mit Lichtstreifen (`gp-scan`).
 * Danach je erkanntem Plan Name, Übernehmen-Schalter und die Übungen in der Reihenfolge des Fotos: der Text vom Foto,
 * die zugeordnete Übung (ähnliche Treffer zum Prüfen markiert, ohne Treffer „Nicht gefunden“) und die Sätze. Je Übung
 * „Ändern“ (Übungsauswahl) und „Weglassen“. „Übernehmen“ legt die Pläne über `PlanService` an und schließt mit ihren
 * IDs; Übungen ohne Zuordnung bleiben weg.
 */
@Component({
  selector: 'gp-plan-photo-sheet',
  imports: [Button, Field, Icon, Input, OnlineOnly, TranslatePipe],
  template: `
    <h2 class="title">{{ 'planPhoto.title' | translate }}</h2>
    @switch (state()) {
      @case ('start') {
        <p class="hint">{{ 'planPhoto.intro' | translate }}</p>
        <p class="hint">{{ 'planPhoto.privacy' | translate }}</p>
        <div class="actions">
          <button
            gpButton="primary"
            type="button"
            gpOnlineOnly="planPhoto.offline"
            data-testid="plan-photo-camera"
            (click)="camera.click()"
          >
            <gp-icon name="camera" />
            {{ 'planPhoto.camera' | translate }}
          </button>
          <button
            gpButton="secondary"
            type="button"
            gpOnlineOnly="planPhoto.offline"
            data-testid="plan-photo-gallery"
            (click)="gallery.click()"
          >
            <gp-icon name="upload" />
            {{ 'planPhoto.gallery' | translate }}
          </button>
        </div>
      }
      @case ('working') {
        <div class="working" role="status" data-testid="plan-photo-working">
          <div class="thumb gp-scan" aria-hidden="true">
            @if (preview(); as url) {
              <img [src]="url" alt="" />
            }
          </div>
          <p class="hint">{{ 'planPhoto.working' | translate }}</p>
        </div>
      }
      @case ('error') {
        <p class="error" role="alert" data-testid="plan-photo-error">
          {{ 'planPhoto.failure.' + failure() | translate }}
        </p>
        <div class="actions">
          @if (failure() !== 'limit') {
            <button gpButton="secondary" type="button" (click)="restart()">
              {{ 'planPhoto.retry' | translate }}
            </button>
          }
          <button gpButton="text" type="button" (click)="ref.close()">
            {{ 'planPhoto.close' | translate }}
          </button>
        </div>
      }
      @case ('result') {
        @if (views().length === 0) {
          <p class="hint" role="status" data-testid="plan-photo-none">
            {{ 'planPhoto.none' | translate }}
          </p>
          <div class="actions">
            <button gpButton="secondary" type="button" (click)="restart()">
              {{ 'planPhoto.retry' | translate }}
            </button>
          </div>
        } @else {
          <p class="hint" role="status">
            {{
              (views().length === 1 ? 'planPhoto.foundOne' : 'planPhoto.found')
                | translate: { count: views().length }
            }}
          </p>
          @for (view of views(); track view.key; let index = $index) {
            <section
              class="plan"
              data-testid="plan-photo-plan"
              [class.off]="!view.adopt"
              [attr.aria-labelledby]="view.key + '-title'"
            >
              <h3 class="plan-title" [id]="view.key + '-title'">
                {{ 'planPhoto.planNumber' | translate: { number: index + 1 } }}
              </h3>
              @if (views().length > 1) {
                <label class="adopt">
                  <input
                    type="checkbox"
                    data-testid="plan-photo-adopt"
                    [checked]="view.adopt"
                    (change)="toggle(view)"
                  />
                  {{ 'planPhoto.adopt' | translate }}
                </label>
              }
              <gp-field [label]="'planPhoto.name' | translate">
                <input
                  gpInput
                  type="text"
                  data-testid="plan-photo-name"
                  [maxLength]="nameLimit"
                  [value]="view.name"
                  [disabled]="!view.adopt"
                  (input)="rename(view, $event)"
                />
              </gp-field>
              <ul class="rows" role="list">
                @for (row of view.rows; track row.key) {
                  <li
                    class="row"
                    data-testid="plan-photo-row"
                    [class.review]="review(row)"
                    [class.missing]="row.exerciseId === null"
                  >
                    <span class="written">
                      {{ 'planPhoto.written' | translate: { text: row.source.text } }}
                    </span>
                    @if (row.exerciseId; as id) {
                      <span class="name" data-testid="plan-photo-exercise">{{
                        nameOf(id, row)
                      }}</span>
                    } @else {
                      <span class="name none" data-testid="plan-photo-missing">
                        {{
                          (row.source.match === 'none' && !row.chosen
                            ? 'planPhoto.notFound'
                            : 'planPhoto.left'
                          ) | translate
                        }}
                      </span>
                    }
                    @if (review(row)) {
                      <span class="badge" data-testid="plan-photo-review">
                        <gp-icon name="warning" />
                        {{ 'planPhoto.check' | translate }}
                      </span>
                    }
                    <span class="sets">{{
                      setsText(row.source.sets, row.source.restSeconds)
                    }}</span>
                    <span class="row-actions">
                      <button
                        gpButton="text"
                        type="button"
                        data-testid="plan-photo-change"
                        [disabled]="!view.adopt"
                        (click)="choose(view, row)"
                      >
                        {{ (row.exerciseId ? 'planPhoto.change' : 'planPhoto.choose') | translate }}
                      </button>
                      @if (row.exerciseId) {
                        <button
                          gpButton="text"
                          type="button"
                          data-testid="plan-photo-remove"
                          [disabled]="!view.adopt"
                          (click)="assign(view, row, null)"
                        >
                          {{ 'planPhoto.remove' | translate }}
                        </button>
                      }
                    </span>
                  </li>
                }
              </ul>
              @if (skipped(view) > 0) {
                <p class="hint" data-testid="plan-photo-skipped">
                  {{ 'planPhoto.skipped' | translate: { count: skipped(view) } }}
                </p>
              }
            </section>
          }
          <p class="hint">{{ 'planPhoto.afterwards' | translate }}</p>
          <div class="actions">
            <button
              gpButton
              type="button"
              data-testid="plan-photo-confirm"
              [disabled]="!ready() || busy()"
              (click)="confirm()"
            >
              <gp-icon name="check" />
              {{ 'planPhoto.confirm' | translate }}
            </button>
            <button gpButton="secondary" type="button" (click)="restart()">
              {{ 'planPhoto.retry' | translate }}
            </button>
          </div>
        }
      }
    }
    <input
      #camera
      class="file"
      type="file"
      accept="image/*"
      capture="environment"
      tabindex="-1"
      aria-hidden="true"
      data-testid="plan-photo-camera-input"
      (change)="picked($event)"
    />
    <input
      #gallery
      class="file"
      type="file"
      accept="image/jpeg,image/png,image/webp,image/heic,image/heif"
      tabindex="-1"
      aria-hidden="true"
      data-testid="plan-photo-file"
      (change)="picked($event)"
    />
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .hint,
    .written,
    .sets {
      margin: 0;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .error {
      color: var(--gp-color-error-text);
    }

    .actions,
    .row-actions {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }

    .file {
      display: none;
    }

    .working {
      display: grid;
      gap: var(--gp-space-3);
      justify-items: center;
    }

    .thumb {
      width: min(240px, 70%);
      aspect-ratio: 3 / 4;
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
      overflow: hidden;
    }

    .thumb img {
      display: block;
      width: 100%;
      height: 100%;
      object-fit: cover;
    }

    .plan {
      display: grid;
      gap: var(--gp-space-2);
    }

    .plan.off .rows {
      opacity: 0.55;
    }

    .plan-title {
      margin: 0;
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-secondary);
    }

    .adopt {
      display: flex;
      align-items: center;
      gap: var(--gp-space-2);
      min-height: var(--gp-touch-min);
      font: var(--gp-text-body);
    }

    .adopt input {
      width: 22px;
      height: 22px;
      margin: 0;
      accent-color: var(--gp-color-action);
    }

    .rows {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .row {
      display: grid;
      gap: var(--gp-space-1);
      padding: var(--gp-space-3) var(--gp-space-4);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
    }

    .row.review {
      border-color: var(--gp-color-notice);
    }

    .name {
      font: var(--gp-text-body);
      overflow-wrap: anywhere;
    }

    .name.none {
      color: var(--gp-color-text-secondary);
      font-style: italic;
    }

    .badge {
      display: inline-flex;
      align-items: center;
      gap: var(--gp-space-1);
      color: var(--gp-color-notice-text);
      font: var(--gp-text-body-s);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PlanPhotoSheet {
  protected readonly ref = inject<SheetRef<string[]>>(SheetRef);
  private readonly service = inject(PlanPhotoService);
  private readonly library = inject(ExerciseLibraryService);
  private readonly sheets = inject(SheetService);
  private readonly translate = inject(TranslateService);
  private readonly areas = inject(AreaTranslationLoader);
  private readonly format = inject(FormatService);
  private readonly language = inject(PreferencesService).language;

  protected readonly nameLimit = PLAN_LIMITS.name;
  protected readonly state = signal<ViewState>('start');
  protected readonly failure = signal<PhotoFailure>('unavailable');
  protected readonly preview = signal<string | null>(null);
  protected readonly views = signal<readonly PlanPhotoView[]>([]);
  protected readonly busy = signal(false);
  protected readonly ready = computed(() => canAdopt(this.views()));
  /** Übungen auf dem Gerät nach ID (Bibliothek und eigene). */
  private readonly byId = computed(
    () => new Map((this.library.exercises() ?? []).map((exercise) => [exercise.id, exercise])),
  );
  /** Namen von Übungen, die das Gerät (noch) nicht kennt, aus der Antwort des Servers. */
  private readonly refs = new Map<string, PlanPhotoExerciseRef>();

  constructor() {
    inject(DestroyRef).onDestroy(() => this.clearPreview());
  }

  protected async picked(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    this.clearPreview();
    this.preview.set(URL.createObjectURL(file));
    this.state.set('working');
    try {
      const result = await this.service.read(file);
      for (const plan of result.plans)
        for (const exercise of plan.exercises)
          for (const ref of [exercise.exercise, ...exercise.alternatives])
            if (ref) this.refs.set(ref.id, ref);
      this.views.set(
        planPhotoViews(result, (number) =>
          number === null
            ? this.translate.instant('planPhoto.defaultName')
            : this.translate.instant('planPhoto.defaultNameNumber', { number }),
        ),
      );
      this.state.set('result');
    } catch (error) {
      this.failure.set(error instanceof PhotoRecognitionError ? error.reason : 'unavailable');
      this.state.set('error');
    } finally {
      this.clearPreview();
    }
  }

  protected restart(): void {
    this.views.set([]);
    this.state.set('start');
  }

  protected review(row: PlanPhotoRow): boolean {
    return needsReview(row);
  }

  protected skipped(view: PlanPhotoView): number {
    return view.adopt ? view.rows.length - adoptedRows(view).length : 0;
  }

  protected nameOf(id: string, row: PlanPhotoRow): string {
    const exercise: Pick<LibraryExercise, 'nameDe' | 'nameEn'> | PlanPhotoExerciseRef | undefined =
      this.byId().get(id) ?? this.refs.get(id);
    if (!exercise) return row.source.text;
    const de = exercise.nameDe ?? '';
    const en = exercise.nameEn ?? '';
    return (this.language() === 'de' ? de || en : en || de) || row.source.text;
  }

  /** „3 Sätze: 10 × 60 kg · 8 × 65 kg · 1:30 Pause“; ohne Sätze „Sätze nach Standard“. */
  protected setsText(sets: readonly PlanPhotoSet[], restSeconds: number | null): string {
    const t = (key: string, params?: Record<string, unknown>) =>
      this.translate.instant(key, params) as string;
    if (sets.length === 0) return t('planPhoto.sets.none');
    const parts = sets.map((set) => {
      const values: string[] = [];
      if (set.reps !== null) values.push(t('planPhoto.sets.reps', { reps: set.reps }));
      if (set.durationSeconds !== null) values.push(this.format.duration(set.durationSeconds));
      if (set.distanceMeters !== null) values.push(this.format.distance(set.distanceMeters));
      if (set.weightKg !== null) values.push(this.format.weight(set.weightKg));
      return values.length > 0 ? values.join(' × ') : '–';
    });
    let text = `${t(sets.length === 1 ? 'planPhoto.sets.countOne' : 'planPhoto.sets.count', { count: sets.length })}: ${parts.join(' · ')}`;
    if (restSeconds !== null)
      text += ` · ${t('planPhoto.sets.rest', { rest: this.format.duration(restSeconds) })}`;
    return text;
  }

  protected toggle(view: PlanPhotoView): void {
    this.update(view, { ...view, adopt: !view.adopt });
  }

  protected rename(view: PlanPhotoView, event: Event): void {
    this.update(view, { ...view, name: (event.target as HTMLInputElement).value });
  }

  protected assign(view: PlanPhotoView, row: PlanPhotoRow, exerciseId: string | null): void {
    const current = this.views().find((item) => item.key === view.key) ?? view;
    this.update(view, {
      ...current,
      rows: current.rows.map((item) =>
        item.key === row.key ? { ...item, exerciseId, chosen: true } : item,
      ),
    });
  }

  /** Übungsauswahl der Pläne; ihre Texte lädt der Chat erst hier (Bereiche `plans` und `exercises`). */
  protected async choose(view: PlanPhotoView, row: PlanPhotoRow): Promise<void> {
    await Promise.all([
      this.areas.register('plans', this.translate),
      this.areas.register('exercises', this.translate),
    ]);
    const { ExercisePicker } = await import('../plans/exercise-picker');
    const current = this.views().find((item) => item.key === view.key) ?? view;
    const picked = await this.sheets.open<string[], ExercisePickerData>(ExercisePicker, {
      label: this.translate.instant('planPhoto.choose'),
      data: {
        inPlan: current.rows.flatMap((item) => (item.exerciseId ? [item.exerciseId] : [])),
        remaining: 1,
      },
    }).result;
    if (picked?.[0]) this.assign(current, row, picked[0]);
  }

  protected async confirm(): Promise<void> {
    if (!this.ready() || this.busy()) return;
    this.busy.set(true);
    try {
      const byId = this.byId();
      const ids = await this.service.adopt(this.views(), (id) => byId.get(id));
      this.ref.close(ids);
    } finally {
      this.busy.set(false);
    }
  }

  private update(view: PlanPhotoView, next: PlanPhotoView): void {
    this.views.update((views) => views.map((item) => (item.key === view.key ? next : item)));
  }

  private clearPreview(): void {
    const url = this.preview();
    if (url) URL.revokeObjectURL(url);
    this.preview.set(null);
  }
}
