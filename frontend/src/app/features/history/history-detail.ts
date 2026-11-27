import { BreakpointObserver } from '@angular/cdk/layout';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { map } from 'rxjs';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { FormatService } from '../../core/format/format.service';
import {
  type HistoryExercise,
  type HistorySet,
  SessionHistory,
  historyDetail,
  valuesOf,
} from '../../core/history/session-history';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { Metric, Metrics } from '../../shared/ui/card/metrics';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { Skeleton } from '../../shared/ui/skeleton/skeleton';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { ExerciseProgress } from '../statistics/exercise-progress';
import { RecordText } from '../workout/record-text';
import { SetEditSheet, type SetEditResult, type SetEditSheetData } from '../workout/set-edit-sheet';
import { SummaryText } from '../workout/summary-text';
import { EndSheet, type EndSheetData } from './end-sheet';
import { HistoryText } from './history-text';

/**
 * Bildschirm `HistorieDetail` (#75, docs/04 §5.8, FA-HIST-02/03): Kennzahlen der Einheit, je Übung alle Sätze als
 * kompakte Zahlenreihe in der Darstellung ihrer Erfassungsart, Volumen und bestes Set, übersprungene und ersetzte
 * Übungen, Bewertung und Notiz. Jeder Satz lässt sich antippen und korrigieren oder löschen, je Übung ein Satz
 * hinzufügen; Ende korrigieren und die Einheit löschen. Alles offline über die Warteschlange; bis der Server neu
 * gerechnet hat, rechnet das Gerät. Ab Desktop steht rechts die Spalte „Fortschritt“ für die gewählte Übung
 * (`gp-exercise-progress`, #79).
 */
@Component({
  selector: 'gp-history-detail',
  imports: [
    Button,
    Card,
    EmptyState,
    ExerciseProgress,
    Icon,
    Metric,
    Metrics,
    RouterLink,
    Skeleton,
    TranslatePipe,
  ],
  template: `
    @switch (detail()) {
      @case (undefined) {
        <gp-skeleton class="loading" />
      }
      @case (null) {
        <gp-empty-state
          icon="statistics"
          data-testid="history-missing"
          [title]="'history.detail.missingTitle' | translate"
          [text]="'history.detail.missingText' | translate"
        >
          <a gpButton gpEmptyAction routerLink="/history">{{
            'history.detail.back' | translate
          }}</a>
        </gp-empty-state>
      }
      @default {
        @if (detail(); as detail) {
          <article class="layout" data-testid="history-detail">
            <div class="main">
              <header class="header">
                <h2 class="title">{{ texts.name(detail.result) }}</h2>
                <p class="when gp-num">
                  {{
                    'history.detail.when'
                      | translate
                        : {
                            date: format.date(detail.result.startedAt, 'long'),
                            start: format.date(detail.result.startedAt, 'time'),
                            end: format.date(detail.result.endedAt, 'time'),
                          }
                  }}
                  @if (detail.endCorrected) {
                    · {{ 'history.detail.endCorrected' | translate }}
                  }
                </p>
              </header>

              <gp-card>
                <gp-metrics>
                  <gp-metric
                    data-testid="history-duration"
                    [label]="'history.detail.duration' | translate"
                    [value]="texts.duration(detail.result.totals.durationSeconds)"
                  />
                  @if (
                    detail.result.totals.volumeKg > 0 || detail.result.totals.workSeconds === 0
                  ) {
                    <gp-metric
                      data-testid="history-volume"
                      [label]="'history.detail.volume' | translate"
                      [value]="format.weight(detail.result.totals.volumeKg)"
                    />
                  }
                  @if (detail.result.totals.workSeconds > 0) {
                    <gp-metric
                      data-testid="history-work"
                      [label]="'history.detail.work' | translate"
                      [value]="format.duration(detail.result.totals.workSeconds)"
                    />
                  }
                  @if (detail.result.totals.distanceMeters > 0) {
                    <gp-metric
                      data-testid="history-distance"
                      [label]="'history.detail.distance' | translate"
                      [value]="format.distance(detail.result.totals.distanceMeters)"
                    />
                  }
                  <gp-metric
                    data-testid="history-sets"
                    [label]="'history.detail.sets' | translate"
                    [value]="format.number(detail.result.totals.setCount)"
                  />
                </gp-metrics>
              </gp-card>
              @if (!detail.result.fromServer) {
                <p class="muted" data-testid="history-local">
                  {{ 'workout.result.localValues' | translate }}
                </p>
              }

              @if (detail.result.records.length > 0) {
                <section aria-labelledby="history-records">
                  <h3 id="history-records" class="section-title">
                    {{ 'history.detail.records' | translate }}
                  </h3>
                  <ul class="records" role="list">
                    @for (record of detail.result.records; track record.setId + record.kind) {
                      <li class="record" data-testid="history-record">
                        <gp-icon name="trophy" class="record-icon" />
                        <span class="record-name">{{ record.exerciseName }}</span>
                        <span class="gp-num">{{ records.describe(record) }}</span>
                      </li>
                    }
                  </ul>
                </section>
              }

              <section aria-labelledby="history-exercises">
                <h3 id="history-exercises" class="section-title">
                  {{ 'history.detail.exercises' | translate }}
                </h3>
                <div class="exercises">
                  @for (exercise of detail.exercises; track exercise.id) {
                    <gp-card
                      class="exercise"
                      data-testid="history-exercise"
                      [class.chosen]="exercise.id === progressId()"
                    >
                      <div class="exercise-head">
                        <h4 class="exercise-name">{{ exercise.exerciseName }}</h4>
                        @if (status(exercise); as status) {
                          <span class="status" data-testid="history-status">{{ status }}</span>
                        }
                        <button
                          type="button"
                          class="progress-button"
                          [attr.aria-pressed]="exercise.id === progressId()"
                          [attr.aria-label]="
                            'history.detail.progressFor'
                              | translate: { name: exercise.exerciseName }
                          "
                          (click)="progressId.set(exercise.id)"
                        >
                          <gp-icon name="statistics" />
                        </button>
                      </div>
                      @if (exercise.sets.length > 0) {
                        <ul class="sets" role="list">
                          @for (set of exercise.sets; track set.id; let index = $index) {
                            <li>
                              <button
                                type="button"
                                class="set gp-num"
                                data-testid="history-set"
                                [class.warmup]="set.setType === 'warmup'"
                                [attr.aria-label]="setButtonLabel(exercise, index)"
                                (click)="editSet(exercise, set, index)"
                              >
                                {{ texts.set(set, exercise.trackingType) }}
                              </button>
                            </li>
                          }
                        </ul>
                        <p class="summary gp-num">{{ summaries.main(exercise) }}</p>
                        @if (summaries.sides(exercise); as sides) {
                          <p class="summary gp-num">{{ sides }}</p>
                        }
                      } @else {
                        <p class="muted">{{ 'history.detail.noSets' | translate }}</p>
                      }
                      @if (exercise.status !== 'skipped') {
                        <button
                          gpButton="text"
                          type="button"
                          class="add"
                          data-testid="history-add-set"
                          (click)="addSet(exercise)"
                        >
                          <gp-icon name="plus" />
                          {{ 'history.detail.addSet' | translate }}
                        </button>
                      }
                    </gp-card>
                  }
                </div>
              </section>

              @if (detail.result.rating !== null || detail.result.note) {
                <gp-card>
                  @if (detail.result.rating !== null) {
                    <p class="rating">
                      {{ 'history.detail.rating' | translate: { value: detail.result.rating } }}
                    </p>
                  }
                  @if (detail.result.note) {
                    <div>
                      <h3 class="section-title">{{ 'history.detail.note' | translate }}</h3>
                      <p class="note">{{ detail.result.note }}</p>
                    </div>
                  }
                </gp-card>
              }

              <div
                class="actions"
                role="group"
                [attr.aria-label]="'history.detail.actions' | translate"
              >
                <button
                  gpButton="secondary"
                  type="button"
                  data-testid="history-correct-end"
                  (click)="correctEnd()"
                >
                  <gp-icon name="edit" />
                  {{ 'history.detail.correctEnd' | translate }}
                </button>
                <button
                  gpButton="danger"
                  type="button"
                  data-testid="history-delete"
                  (click)="remove()"
                >
                  <gp-icon name="trash" />
                  {{ 'history.detail.delete' | translate }}
                </button>
              </div>
            </div>

            <!-- Ab Desktop: Fortschritt der gewählten Übung (#79) -->
            <aside
              class="progress"
              aria-labelledby="history-progress"
              data-testid="history-progress"
            >
              <gp-card>
                <h3 id="history-progress" class="section-title">
                  {{ 'history.detail.progress' | translate }}
                </h3>
                @if (progressExercise(); as exercise) {
                  <p class="progress-name">{{ exercise.exerciseName }}</p>
                  <!-- Nur ab Desktop, wo die Spalte sichtbar ist: sonst lüde der Verlauf umsonst -->
                  @if (wide() && exercise.exerciseId) {
                    <gp-exercise-progress mode="compact" [exerciseId]="exercise.exerciseId" />
                  }
                }
              </gp-card>
            </aside>
          </article>
        }
      }
    }
  `,
  styles: `
    @use 'breakpoints' as bp;

    .loading {
      height: 240px;
    }

    .layout,
    .main,
    .exercises {
      display: grid;
      gap: var(--gp-space-4);
    }

    .progress {
      display: none;
    }

    @include bp.from(bp.$xlarge) {
      .layout {
        grid-template-columns: minmax(0, 2fr) minmax(0, 1fr);
        align-items: start;
      }

      .progress {
        display: block;
        position: sticky;
        top: 0;
      }
    }

    .title {
      margin: 0;
      font: var(--gp-text-title-l);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .when,
    .muted,
    .summary {
      margin: 0;
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    .section-title {
      margin: 0 0 var(--gp-space-2);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }

    .records {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .record {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--gp-space-2);
      color: var(--gp-color-notice-text);
    }

    .record-name {
      font-weight: 600;
    }

    .exercise.chosen {
      outline: 1px solid var(--gp-color-action);
    }

    .exercise-head {
      display: flex;
      align-items: center;
      gap: var(--gp-space-2);
    }

    .exercise-name {
      flex: 1;
      margin: 0;
      font: var(--gp-text-title-m);
    }

    .status {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    .progress-button {
      display: none;
      place-items: center;
      width: var(--gp-touch-min);
      height: var(--gp-touch-min);
      border: 0;
      border-radius: var(--gp-radius-m);
      background: none;
      color: var(--gp-color-text-muted);
      cursor: pointer;
    }

    @include bp.from(bp.$xlarge) {
      .progress-button {
        display: grid;
      }
    }

    .sets {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .set {
      min-height: var(--gp-touch-min);
      padding: 0 var(--gp-space-3);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
      color: var(--gp-color-text);
      font: inherit;
      cursor: pointer;
    }

    .set.warmup {
      color: var(--gp-color-text-muted);
      border-style: dashed;
    }

    .add {
      justify-self: start;
    }

    .note {
      margin: 0;
      white-space: pre-wrap;
    }

    .rating,
    .progress-name {
      margin: 0;
      font-weight: 600;
    }

    .actions {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-3);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class HistoryDetailView {
  private readonly history = inject(SessionHistory);
  private readonly router = inject(Router);
  private readonly translate = inject(TranslateService);
  private readonly sheets = inject(SheetService);
  private readonly confirms = inject(ConfirmService);
  private readonly toasts = inject(ToastService);
  private readonly library = inject(ExerciseLibraryService);
  protected readonly format = inject(FormatService);
  protected readonly texts = inject(HistoryText);
  protected readonly records = inject(RecordText);
  protected readonly summaries = inject(SummaryText);

  /** Die Komponente bleibt beim Wechsel zwischen Einheiten (ab Tablet) dieselbe; die ID kommt live aus der Route. */
  private readonly id = toSignal(
    inject(ActivatedRoute).paramMap.pipe(map((params) => params.get('id') ?? '')),
    { initialValue: '' },
  );
  private readonly all = this.history.records();
  protected readonly detail = computed(() => {
    const all = this.all();
    if (all === undefined) return undefined;
    const record = all.find((item) => item.id === this.id());
    return record ? historyDetail(record, all) : null;
  });

  /** Die Spalte „Fortschritt“ ist sichtbar (ab Desktop, wie `bp.$xlarge`). */
  protected readonly wide = toSignal(
    inject(BreakpointObserver)
      .observe('(min-width: 1200px)')
      .pipe(map((state) => state.matches)),
    { initialValue: false },
  );

  private readonly chosenProgress = signal<string | null>(null);
  /** Übung der Spalte „Fortschritt“: gewählt, sonst die erste mit Sätzen. */
  protected readonly progressId = Object.assign(
    computed(() => {
      const exercises = this.detail()?.exercises ?? [];
      const chosen = this.chosenProgress();
      if (chosen && exercises.some((exercise) => exercise.id === chosen)) return chosen;
      return (exercises.find((exercise) => exercise.sets.length > 0) ?? exercises[0])?.id ?? null;
    }),
    { set: (id: string) => this.chosenProgress.set(id) },
  );
  protected readonly progressExercise = computed(
    () => this.detail()?.exercises.find((exercise) => exercise.id === this.progressId()) ?? null,
  );

  protected status(exercise: HistoryExercise): string | null {
    switch (exercise.status) {
      case 'skipped':
        return exercise.skipReason
          ? this.t('history.detail.skippedReason', {
              reason: this.t(`workout.skip.reason.${exercise.skipReason}`),
            })
          : this.t('history.detail.skipped');
      case 'replaced':
        return this.t('history.detail.replaced', { name: exercise.replacedExerciseName ?? '?' });
      case 'added':
        return this.t('history.detail.added');
      default:
        return null;
    }
  }

  /** „Satz 2“ (Aufwärmsätze zählen nicht mit) bzw. „Aufwärmen“. */
  private label(exercise: HistoryExercise, index: number): string {
    if (exercise.sets[index]?.setType === 'warmup') return this.t('workout.setType.warmup');
    const number = exercise.sets
      .slice(0, index + 1)
      .filter((set) => set.setType !== 'warmup').length;
    return this.t('history.detail.setLabel', { number });
  }

  protected setButtonLabel(exercise: HistoryExercise, index: number): string {
    const set = exercise.sets[index]!;
    return this.t('history.detail.setButton', {
      label: this.label(exercise, index),
      values: this.texts.set(set, exercise.trackingType),
    });
  }

  protected async editSet(
    exercise: HistoryExercise,
    set: HistorySet,
    index: number,
  ): Promise<void> {
    const label = this.label(exercise, index);
    const result = await this.sheets.open<SetEditResult, SetEditSheetData>(SetEditSheet, {
      label: this.t('workout.edit.title', { label }),
      data: {
        exercise: await this.editable(exercise),
        label,
        values: valuesOf(set),
        intensityUnit: set.intensityUnit,
        mark: { setType: set.setType, effort: set.effort, note: set.note },
        showEffort: set.effort !== undefined,
        showNote: set.note !== undefined,
      },
    }).result;
    if (!result) return;
    const sessionId = this.id();
    if (result.action === 'delete') await this.history.deleteSet(sessionId, set.id);
    else
      await this.history.correctSet(
        sessionId,
        exercise.trackingType,
        set,
        result.values,
        result.mark,
      );
    this.toasts.show(this.t('history.detail.corrected'));
  }

  protected async addSet(exercise: HistoryExercise): Promise<void> {
    const label = this.t('history.detail.setLabel', { number: exercise.sets.length + 1 });
    const last = exercise.sets.at(-1);
    const result = await this.sheets.open<SetEditResult, SetEditSheetData>(SetEditSheet, {
      label: this.t('workout.edit.addTitle', { label }),
      data: {
        exercise: await this.editable(exercise),
        label,
        values: valuesOf(last),
        intensityUnit: last?.intensityUnit,
        mark: { setType: 'normal' },
        showEffort: false,
        showNote: false,
        adding: true,
      },
    }).result;
    if (result?.action !== 'save') return;
    await this.history.addSet(this.id(), exercise, result.values, result.mark, last?.intensityUnit);
    this.toasts.show(this.t('history.detail.corrected'));
  }

  protected async correctEnd(): Promise<void> {
    const detail = this.detail();
    if (!detail) return;
    const endedAt = await this.sheets.open<string, EndSheetData>(EndSheet, {
      label: this.t('history.end.title'),
      data: {
        startedAt: detail.result.startedAt,
        endedAt: detail.result.endedAt,
        lastSetEnd: this.history.lastSetEnd(detail),
        now: new Date(),
      },
    }).result;
    if (!endedAt || Date.parse(endedAt) === Date.parse(detail.result.endedAt)) return;
    await this.history.correctEnd(this.id(), detail.result.startedAt, endedAt);
    this.toasts.show(this.t('history.detail.corrected'));
  }

  protected async remove(): Promise<void> {
    const detail = this.detail();
    if (!detail) return;
    const yes = await this.confirms.confirm({
      title: this.t('history.detail.deleteTitle'),
      message: this.t('history.detail.deleteMessage', {
        date: this.format.date(detail.result.startedAt, 'long'),
      }),
      confirmLabel: this.t('history.detail.deleteConfirm'),
      danger: true,
    });
    if (!yes) return;
    await this.history.remove(this.id());
    this.toasts.show(this.t('history.detail.deleted'));
    await this.router.navigate(['/history']);
  }

  /** Name, Erfassungsart und Equipment (Gewichtsschritte) für das Korrektur-Sheet. */
  private async editable(exercise: HistoryExercise) {
    const lookup = await this.library.find(exercise.exerciseId);
    return {
      exerciseName: exercise.exerciseName,
      trackingType: exercise.trackingType,
      ...(lookup?.equipment ? { equipment: lookup.equipment } : {}),
    };
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
