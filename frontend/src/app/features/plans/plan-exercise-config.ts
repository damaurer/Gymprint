import { BreakpointObserver } from '@angular/cdk/layout';
import { NgTemplateOutlet } from '@angular/common';
import { LiveAnnouncer } from '@angular/cdk/a11y';
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  effect,
  inject,
  input,
  signal,
  untracked,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { map } from 'rxjs';

import type { LibraryExercise } from '../../core/exercises/exercise-library';
import type { SettingParams } from '../../core/exercises/exercise-settings';
import { ExerciseSettingsService } from '../../core/exercises/exercise-settings.service';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { FormatService } from '../../core/format/format.service';
import { NumberPipe } from '../../core/format/format.pipes';
import {
  EXERCISE_HISTORY,
  INSIGHT_CALCULATOR,
  type ExerciseInsight,
  type HistorySet,
} from '../../core/history/exercise-insight';
import type { IntensityUnit, Plan, PlanExercise, SetTemplate } from '../../core/plans/plan';
import { groupParam, withoutGroup } from '../../core/plans/plan-groups';
import { PlanService, normalizeDraft } from '../../core/plans/plan.service';
import {
  INTENSITY_UNITS,
  INTERVAL_PRESETS,
  REST_INTENSITY_PARAM,
  TRACKING_SPECS,
  applyIntervalPreset,
  changeTrackingType,
  defaultValue,
  fromRows,
  isTrackingType,
  isUnilateral,
  matchesPreset,
  maxRows,
  shapeSet,
  toRows,
  trackingTypeOf,
  weightStep,
  withSides,
  type IntervalPreset,
  type SetField,
  type SetRow,
  type TrackingType,
} from '../../core/plans/set-fields';
import { Icon } from '../../shared/icon/icon';
import { ActionBar } from '../../shared/ui/action-bar/action-bar';
import { Button } from '../../shared/ui/button/button';
import { Chip } from '../../shared/ui/chip/chip';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';
import { Segmented, type SegmentOption } from '../../shared/ui/form/segmented';
import { NumberInput } from '../../shared/ui/number-input/number-input';
import { MySettings, type PlanSettingValues } from '../exercises/my-settings';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { planMinutes } from './plan-list';
import type { SetCardContext } from './set-cards/set-card';
import { SetCardHost } from './set-cards/set-cards';
import { SetTable, type SetTableChange } from './set-cards/set-table';
import {
  TrackingTypeSheet,
  type TrackingTypeChoice,
  type TrackingTypeSheetData,
} from './tracking-type-sheet';
import { ExerciseMediaView } from '../exercises/exercise-media';
import { HowToRow } from '../exercises/how-to-row';
import { HowToSheet, type HowToSheetData, howToData } from '../exercises/how-to-sheet';

/** Wartezeit nach der letzten Änderung, bevor lokal gespeichert wird. */
const SAVE_DELAY_MS = 600;

/** Ab Tablet (Stufe M) Seitenspalte und Tabelle (docs/04 §3, §5.6). */
const WIDE_QUERY = '(min-width: 600px)';

/** Planübung mit der Gruppe aus dem gespeicherten Stand (Gruppieren und Auflösen geschehen anderswo). */
function withGroupOf(edited: PlanExercise, stored: PlanExercise): PlanExercise {
  const next = withoutGroup(edited);
  if (!stored.groupId) return next;
  return {
    ...next,
    groupId: stored.groupId,
    groupType: stored.groupType,
    ...(stored.groupParams ? { groupParams: stored.groupParams } : {}),
  };
}

/** Ziel bei Ausdauer (Dauer und/oder Distanz) und bei Gewicht und Strecke (Distanz oder Zeit). */
type Target = 'duration' | 'distance' | 'both';

/**
 * Bildschirm `Konfigurator` (#60, docs/04 §5.6): Sätze einer Planübung mit Zielwerten und Pausen nach ihrer
 * Erfassungsart (docs/01 §5a, FA-CONF-01 bis -04, FA-TYPE-02 bis -09). Oben Name, Muskelgruppen und Equipment, dann
 * die Erfassungsart (Sheet `Erfassungsart`), der Insight „LETZTES TRAINING“ aus der lokalen Historie und die Sätze:
 * auf dem Smartphone als Karten mit Plus und Minus, ab Tablet als Tabelle mit editierbaren Zellen neben Insight und
 * Beschreibung. Jede Änderung speichert lokal und über die Warteschlange; „Konfiguration speichern“ schreibt Offenes
 * und kehrt zum Plan zurück.
 */
@Component({
  selector: 'gp-plan-exercise-config',
  imports: [
    ActionBar,
    Button,
    Chip,
    EmptyState,
    ExerciseMediaView,
    HowToRow,
    Icon,
    NgTemplateOutlet,
    NumberInput,
    MySettings,
    NumberPipe,
    RouterLink,
    Segmented,
    SetCardHost,
    SetTable,
    TranslatePipe,
  ],
  template: `
    @switch (state()) {
      @case ('loading') {
        <p class="hint" role="status">{{ 'plans.config.loading' | translate }}</p>
      }
      @case ('missing') {
        <gp-empty-state
          icon="plans"
          [title]="'plans.config.notFoundTitle' | translate"
          [text]="'plans.config.notFoundText' | translate"
        >
          <a gpButton gpEmptyAction [routerLink]="backLink()">
            {{ 'plans.config.toPlan' | translate }}
          </a>
        </gp-empty-state>
      }
      @default {
        <div class="layout" [class.wide]="wide()">
          <div class="main">
            <header class="head">
              <h2 class="title" data-testid="config-name">{{ name() }}</h2>
              @if (tags().length > 0) {
                <ul class="tags" role="list" [attr.aria-label]="'plans.config.tags' | translate">
                  @for (tag of tags(); track tag) {
                    <li class="tag">{{ tag }}</li>
                  }
                </ul>
              }
            </header>

            <!-- Ausführung jederzeit sichtbar (ADR 0118); breit steht sie groß in der Seitenspalte -->
            @if (!wide() && libraryExercise(); as found) {
              <gp-how-to-row [exercise]="found" [name]="name()" (opened)="showHowTo(found)" />
            }

            <button
              class="type"
              type="button"
              aria-haspopup="dialog"
              data-testid="config-type"
              (click)="chooseType()"
            >
              <span class="type-text">
                <span class="type-label">{{
                  ('plans.config.type' | translate) + ' '
                }}</span><strong>{{ 'exercises.value.trackingType.' + type() | translate }}</strong>
                @if (unilateral()) {
                  <span class="type-sides">· {{ 'plans.config.perSide' | translate }}</span>
                }
              </span>
              <gp-icon name="chevron-down" />
            </button>

            @if (exercise()?.groupId; as groupId) {
              <p class="group-note" data-testid="config-group">
                <span>
                  {{ 'plans.group.memberOf' | translate: { group: groupName() } }}
                  {{ 'plans.group.targets.' + exercise()!.groupType | translate }}
                </span>
                <a gpButton="text" [routerLink]="['/plans', id(), 'group', groupId]">
                  {{ 'plans.group.config.open' | translate }}
                </a>
              </p>
            }

            @if (!wide()) {
              <ng-container [ngTemplateOutlet]="insightBlock" />
            }

            @if (type() === 'interval') {
              <fieldset class="group" data-testid="interval-presets">
                <legend class="label">{{ 'plans.config.presets' | translate }}</legend>
                <div class="chips">
                  @for (preset of presets; track preset.key) {
                    <button
                      gpChip
                      type="button"
                      [selected]="presetActive(preset)"
                      (click)="applyPreset(preset)"
                    >
                      {{ 'plans.config.preset.' + preset.key | translate }}
                    </button>
                  }
                </div>
              </fieldset>
            }

            @if (targetOptions().length > 0) {
              <gp-segmented
                data-testid="config-target"
                [label]="'plans.config.target' | translate"
                [options]="targetOptions()"
                [value]="target()"
                (valueChange)="setTarget($any($event))"
              />
            }

            @if (spec().fields.includes('intensityValue')) {
              <div class="group intensity">
                <gp-segmented
                  data-testid="config-intensity-unit"
                  [label]="'plans.config.intensityUnitLabel' | translate"
                  [options]="intensityOptions()"
                  [value]="intensityUnit()"
                  (valueChange)="setIntensityUnit($any($event))"
                />
                @if (spec().phaseIntensity) {
                  @if (restIntensity() !== undefined) {
                    <div class="rest-intensity">
                      <gp-number-input
                        compact
                        [label]="'plans.config.restIntensity' | translate"
                        [unit]="'plans.config.intensityUnit.' + intensityUnit() | translate"
                        [value]="restIntensity()!"
                        [max]="9999"
                        (valueChange)="setRestIntensity($event)"
                      />
                      <button gpButton="text" type="button" (click)="setRestIntensity(undefined)">
                        {{ 'plans.config.removeRestIntensity' | translate }}
                      </button>
                    </div>
                  } @else {
                    <button
                      class="add-value"
                      type="button"
                      (click)="setRestIntensity(defaultIntensity)"
                    >
                      <gp-icon name="plus" />
                      {{ 'plans.config.restIntensity' | translate }}
                    </button>
                  }
                }
              </div>
            }

            <section class="sets" aria-labelledby="config-sets">
              <div class="sets-head">
                <h3 id="config-sets" class="section-title">
                  {{ 'plans.config.sets' | translate }}
                </h3>
                <p class="hint" role="status" data-testid="config-duration">
                  {{ 'plans.config.duration' | translate: { minutes: minutes() | gpNumber } }}
                </p>
              </div>
              @if (wide()) {
                <gp-set-table
                  [rows]="rows()"
                  [fields]="columns()"
                  [optional]="optionalFields()"
                  [context]="context()"
                  [full]="full()"
                  (changed)="changeCell($event)"
                  (copyRequest)="copyRow($event)"
                  (removeRequest)="removeRow($event)"
                />
              } @else {
                <ol class="cards" role="list">
                  @for (row of rows(); track $index; let i = $index) {
                    <li class="card" [attr.data-testid]="'set-card-' + (i + 1)">
                      <div class="card-head">
                        <h4 class="card-title">
                          {{ 'plans.config.setNumber' | translate: { number: i + 1 } }}
                        </h4>
                        <button
                          gpButton="icon"
                          type="button"
                          [disabled]="full()"
                          [attr.aria-label]="'plans.config.copySet' | translate: { number: i + 1 }"
                          (click)="copyRow(i)"
                        >
                          <gp-icon name="copy" />
                        </button>
                        <button
                          gpButton="icon"
                          type="button"
                          [disabled]="rows().length <= 1"
                          [attr.aria-label]="
                            'plans.config.removeSet' | translate: { number: i + 1 }
                          "
                          (click)="removeRow(i)"
                        >
                          <gp-icon name="trash" />
                        </button>
                      </div>
                      @if (row.right) {
                        @for (side of sides; track side) {
                          <p class="side-label">
                            {{ 'plans.config.sideValue.' + side | translate }}
                          </p>
                          <gp-set-card
                            [set]="side === 'left' ? row.left : row.right"
                            [context]="side === 'left' ? leftContext() : context()"
                            [row]="rowLabel(i, side)"
                            (changed)="changeCell({ index: i, side, set: $event })"
                          />
                        }
                      } @else {
                        <gp-set-card
                          [set]="row.left"
                          [context]="context()"
                          [row]="rowLabel(i)"
                          (changed)="changeCell({ index: i, set: $event })"
                        />
                      }
                    </li>
                  }
                </ol>
              }
              @if (full()) {
                <p class="hint">{{ 'plans.config.limit' | translate: { max: maxRows() } }}</p>
              } @else {
                <button class="add" type="button" data-testid="config-add-set" (click)="addRow()">
                  <gp-icon name="plus" />
                  {{ 'plans.config.addSet' | translate }}
                </button>
              }
            </section>

            @if (libraryExercise(); as found) {
              <gp-my-settings
                [exercise]="{
                  id: found.id,
                  name: name(),
                  defaultTrackingType: found.defaultTrackingType,
                  trackingTypes: found.trackingTypes,
                }"
                [planValues]="planSettingValues()"
              />
            }
          </div>

          @if (wide()) {
            <aside class="side" [attr.aria-label]="'plans.config.sideColumn' | translate">
              @if (libraryExercise(); as found) {
                <section class="how-to" aria-labelledby="config-how-to" data-testid="config-how-to">
                  <h3 id="config-how-to" class="eyebrow">{{ 'workout.howTo' | translate }}</h3>
                  <gp-exercise-media [exercise]="found" [name]="name()" />
                </section>
              }
              <ng-container [ngTemplateOutlet]="insightBlock" />
              <ng-container [ngTemplateOutlet]="descriptionBlock" />
            </aside>
          } @else {
            <ng-container [ngTemplateOutlet]="descriptionBlock" />
          }
        </div>

        <ng-template #insightBlock>
          <section class="insight" aria-labelledby="config-insight" data-testid="config-insight">
            <h3 id="config-insight" class="eyebrow">{{ 'plans.config.insight' | translate }}</h3>
            @if (insight(); as data) {
              <div class="insight-row">
                <p class="insight-value">{{ setText(data.last) }}</p>
                @if (data.trend) {
                  <p class="trend">
                    <gp-icon name="trend-up" [class]="'trend-' + data.trend" />
                    {{ 'plans.config.trend.' + data.trend | translate }}
                  </p>
                }
              </div>
              <p class="hint">
                {{ 'plans.config.best' | translate: { set: setText(data.best) } }}
              </p>
            } @else {
              <p class="hint">{{ 'plans.config.insightEmpty' | translate }}</p>
            }
          </section>
        </ng-template>

        <ng-template #descriptionBlock>
          <details class="description" [open]="wide()" data-testid="config-description">
            <summary>{{ 'plans.config.description' | translate }}</summary>
            @if (description(); as text) {
              <p class="description-text">{{ text }}</p>
              @if (descriptionOther()) {
                <p class="hint">{{ 'exercises.detail.descriptionOther' | translate }}</p>
              }
            } @else {
              <p class="hint">{{ 'exercises.detail.descriptionMissing' | translate }}</p>
            }
          </details>
        </ng-template>

        <gp-action-bar class="save">
          <button gpButton type="button" data-testid="config-save" (click)="save()">
            {{ 'plans.config.save' | translate }}
          </button>
        </gp-action-bar>
      }
    }
  `,
  styles: `
    @use 'breakpoints' as bp;

    :host {
      display: grid;
      gap: var(--gp-space-4);
      padding-bottom: calc(var(--gp-space-8) * 2);
    }

    .layout {
      display: grid;
      gap: var(--gp-space-4);
      align-items: start;
    }

    /* Seitenspalte erst, wenn neben der Tabelle Platz ist (Tablet quer); darunter folgt sie den Sätzen */
    @include bp.from(bp.$large) {
      .layout.wide {
        grid-template-columns: minmax(0, 2fr) minmax(260px, 1fr);
        gap: var(--gp-space-6);
      }
    }

    .main,
    .side {
      display: grid;
      gap: var(--gp-space-4);
      min-width: 0;
    }

    .group-note {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--gp-space-2);
      padding: var(--gp-space-3);
      border-left: 3px solid var(--gp-color-action);
      border-radius: var(--gp-radius-s);
      background: var(--gp-color-surface);
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .group-note span {
      flex: 1 1 240px;
    }

    .head {
      display: grid;
      gap: var(--gp-space-2);
    }

    .title {
      font: var(--gp-text-title-l);
      overflow-wrap: anywhere;
    }

    .tags {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .tag {
      padding: 2px var(--gp-space-2);
      border-radius: var(--gp-radius-full);
      background: var(--gp-color-surface-alt);
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .type {
      display: flex;
      align-items: center;
      gap: var(--gp-space-2);
      min-height: 56px;
      padding: 0 var(--gp-space-4);
      border: 0;
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface);
      color: var(--gp-color-text);
      font: var(--gp-text-body);
      text-align: start;
      cursor: pointer;
    }

    .type-text {
      flex: 1;
    }

    .type-label,
    .type-sides {
      color: var(--gp-color-text-secondary);
    }

    .group {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      border: 0;
    }

    .label {
      padding: 0;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .chips {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }

    .intensity {
      gap: var(--gp-space-3);
    }

    .rest-intensity {
      display: grid;
      grid-template-columns: minmax(0, 200px) auto;
      align-items: end;
      gap: var(--gp-space-3);
    }

    .how-to,
    .insight,
    .card,
    .description {
      display: grid;
      gap: var(--gp-space-2);
      padding: var(--gp-space-4);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface);
    }

    .eyebrow,
    .section-title {
      color: var(--gp-color-action-text);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .insight-row {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: var(--gp-space-2);
    }

    .insight-value {
      font: var(--gp-text-metric-m);
    }

    .trend {
      display: inline-flex;
      align-items: center;
      gap: var(--gp-space-1);
      padding: 2px var(--gp-space-2);
      border-radius: var(--gp-radius-full);
      background: var(--gp-color-action-tint);
      color: var(--gp-color-action-text);
      font: var(--gp-text-body-s);
      font-weight: 600;
      --gp-icon-size: 16px;
    }

    .trend-same {
      transform: rotate(45deg);
    }

    .trend-down {
      transform: rotate(90deg);
    }

    .hint {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .sets {
      display: grid;
      gap: var(--gp-space-3);
    }

    .sets-head {
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      justify-content: space-between;
      gap: var(--gp-space-2);
    }

    .cards {
      display: grid;
      gap: var(--gp-space-3);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .card-head {
      display: flex;
      align-items: center;
      gap: var(--gp-space-1);
    }

    .card-title {
      flex: 1;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .side-label {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
      font-weight: 600;
    }

    .add,
    .add-value {
      display: flex;
      align-items: center;
      justify-content: center;
      gap: var(--gp-space-2);
      min-height: 56px;
      border: 1px dashed var(--gp-color-action);
      border-radius: var(--gp-radius-m);
      background: none;
      color: var(--gp-color-action-text);
      font: var(--gp-text-body);
      font-weight: 600;
      cursor: pointer;
    }

    .add-value {
      min-height: var(--gp-touch-min);
      border-color: var(--gp-color-outline);
      color: var(--gp-color-text-secondary);
    }

    .add:hover,
    .add-value:hover {
      background: var(--gp-color-action-tint);
    }

    .description summary {
      min-height: var(--gp-touch-min);
      align-content: center;
      font-weight: 600;
      cursor: pointer;
    }

    .description-text {
      white-space: pre-line;
    }

    @include bp.from(bp.$large) {
      :host {
        padding-bottom: 0;
      }
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PlanExerciseConfig {
  /** Plan-ID und Planübung aus der Route. */
  readonly id = input('');
  readonly planExerciseId = input('');

  private readonly plans = inject(PlanService);
  private readonly exerciseSettings = inject(ExerciseSettingsService);
  private readonly library = inject(ExerciseLibraryService);
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);
  private readonly sheets = inject(SheetService);
  private readonly toasts = inject(ToastService);
  private readonly announcer = inject(LiveAnnouncer);
  private readonly router = inject(Router);
  private readonly history = inject(EXERCISE_HISTORY);
  private readonly calculator = inject(INSIGHT_CALCULATOR);

  protected readonly presets = INTERVAL_PRESETS;
  protected readonly sides = ['left', 'right'] as const;
  protected readonly defaultIntensity = defaultValue('interval', 'intensityValue');

  protected readonly wide = toSignal(
    inject(BreakpointObserver)
      .observe(WIDE_QUERY)
      .pipe(map((state) => state.matches)),
    { initialValue: false },
  );

  protected readonly state = signal<'loading' | 'missing' | 'ready'>('loading');
  protected readonly exercise = signal<PlanExercise | null>(null);
  protected readonly insight = signal<ExerciseInsight | null>(null);
  /** Alle Übungen des Plans (gespeicherter Stand) für die geschätzte Dauer; die eigene wird ersetzt. */
  private readonly planExercises = signal<readonly PlanExercise[]>([]);

  protected readonly backLink = computed(() => ['/plans', this.id()]);
  protected readonly libraryExercise = computed<LibraryExercise | undefined>(() => {
    const id = this.exercise()?.exerciseId;
    return (this.library.exercises() ?? []).find((exercise) => exercise.id === id);
  });
  protected readonly name = computed(() => {
    const found = this.libraryExercise();
    if (!found) return this.text('plans.edit.unknownExercise');
    return this.format.language() === 'de' ? found.nameDe : found.nameEn;
  });
  protected readonly tags = computed(() => {
    const found = this.libraryExercise();
    if (!found) return [];
    return [
      ...found.muscleGroups.map((group) => this.text(`exercises.value.muscleGroup.${group}`)),
      this.text(`exercises.value.equipment.${found.equipment}`),
    ];
  });
  protected readonly description = computed(() => {
    const found = this.libraryExercise();
    if (!found) return null;
    return this.format.language() === 'de'
      ? (found.descriptionDe ?? found.descriptionEn)
      : (found.descriptionEn ?? found.descriptionDe);
  });
  /** Ausführung groß mit Beschreibung (ADR 0118). */
  protected showHowTo(exercise: LibraryExercise): void {
    const data = howToData(exercise, this.format.language());
    this.sheets.open<void, HowToSheetData>(HowToSheet, { data, label: data.name });
  }

  protected readonly descriptionOther = computed(() => {
    const found = this.libraryExercise();
    return this.format.language() === 'de' && !!found && !found.descriptionDe;
  });

  protected readonly type = computed<TrackingType>(() =>
    trackingTypeOf(
      this.exercise() ?? { trackingType: undefined },
      this.libraryExercise()?.defaultTrackingType,
    ),
  );
  protected readonly spec = computed(() => TRACKING_SPECS[this.type()]);
  protected readonly sets = computed(() => this.exercise()?.sets ?? []);
  protected readonly rows = computed(() => toRows(this.sets()));
  protected readonly unilateral = computed(() => isUnilateral(this.sets()));
  protected readonly maxRows = computed(() => maxRows(this.unilateral()));
  protected readonly full = computed(() => this.rows().length >= this.maxRows());
  /** Gewählte Intensitätseinheit, solange noch kein Satz eine Intensität hat. */
  private readonly storedUnit = signal<IntensityUnit>('level');
  protected readonly intensityUnit = computed<IntensityUnit>(
    () => this.sets().find((set) => set.intensityUnit)?.intensityUnit ?? this.storedUnit(),
  );
  protected readonly restIntensity = computed(() => {
    const value = this.exercise()?.params?.[REST_INTENSITY_PARAM];
    return typeof value === 'number' ? value : undefined;
  });

  /** Werte dieser Planübung für „Werte aus diesem Plan übernehmen“ (#71). */
  protected readonly planSettingValues = computed<PlanSettingValues | null>(() => {
    if (!this.exercise()) return null;
    const type = this.type();
    const first = this.sets()[0];
    const params: Record<string, unknown> = {};
    if (this.spec().sides) params['unilateral'] = this.unilateral();
    if (type === 'interval' && first) {
      params['intervalWork'] = first.durationSeconds;
      params['intervalRest'] = first.restSeconds;
      params['intervalRounds'] = first.rounds;
    }
    if (this.restIntensity() !== undefined) params['restIntensity'] = this.restIntensity();
    const rest = this.rows().at(0)?.right?.restSeconds ?? first?.restSeconds;
    return {
      trackingType: type,
      params: Object.fromEntries(
        Object.entries(params).filter(([, value]) => value !== undefined),
      ) as SettingParams,
      setCount: Math.max(this.rows().length, 1),
      restSeconds: type === 'interval' ? undefined : rest,
    };
  });

  protected readonly context = computed<SetCardContext>(() => ({
    type: this.type(),
    unit: this.format.weightUnit(),
    weightStep: weightStep(this.libraryExercise()?.equipment, this.format.weightUnit()),
    intensityUnit: this.intensityUnit(),
    showRest: true,
  }));
  protected readonly leftContext = computed<SetCardContext>(() => ({
    ...this.context(),
    showRest: false,
  }));

  protected readonly target = computed<Target | null>(() => {
    const oneOf = this.spec().oneOf;
    if (!oneOf) return null;
    const duration = this.sets().some((set) => set.durationSeconds !== undefined);
    const distance = this.sets().some((set) => set.distanceMeters !== undefined);
    if (duration && distance) return this.spec().exclusive ? 'distance' : 'both';
    return duration ? 'duration' : 'distance';
  });
  protected readonly targetOptions = computed<SegmentOption[]>(() => {
    const spec = this.spec();
    if (!spec.oneOf) return [];
    const options: Target[] = spec.exclusive
      ? ['distance', 'duration']
      : ['duration', 'distance', 'both'];
    return options.map((value) => ({
      value,
      label: this.text(`plans.config.targetValue.${value}`),
    }));
  });
  protected readonly intensityOptions = computed<SegmentOption[]>(() =>
    INTENSITY_UNITS.map((unit) => ({
      value: unit,
      label: this.text(`plans.config.intensityUnitName.${unit}`),
    })),
  );

  /** Spalten der Tabelle: Werte der Art ohne die nicht gewählten Ziele. */
  protected readonly columns = computed<SetField[]>(() => {
    const spec = this.spec();
    const target = this.target();
    return spec.fields.filter((field) => {
      if (!spec.oneOf?.includes(field)) return true;
      if (target === 'both') return true;
      return (field === 'durationSeconds') === (target === 'duration');
    });
  });
  protected readonly optionalFields = computed<SetField[]>(() => {
    const spec = this.spec();
    return spec.fields.filter(
      (field) => !spec.required.includes(field) && !spec.oneOf?.includes(field),
    );
  });

  /** „Supersatz · 3 Runden“ usw. für den Hinweis bei Übungen in einer Gruppe (#61). */
  protected readonly groupName = computed(() => {
    const exercise = this.exercise();
    const type = exercise?.groupType;
    if (!type) return '';
    const params = exercise.groupParams;
    if (type === 'amrap')
      return this.text('plans.group.title.amrap', {
        minutes: this.format.number(groupParam(params, 'timeCapSeconds') / 60),
      });
    if (type === 'emom')
      return this.text('plans.group.title.emom', { minutes: groupParam(params, 'minutes') });
    return this.text(`plans.group.title.${type}`, { rounds: groupParam(params, 'rounds') });
  });

  protected readonly minutes = computed(() => {
    const own = this.exercise();
    // Reihenfolge des Plans behalten, damit Gruppen zusammenhängen (#61)
    return planMinutes({
      exercises: this.planExercises().map((item) => (own && item.id === own.id ? own : item)),
    });
  });

  private saveTimer: ReturnType<typeof setTimeout> | null = null;
  private saving: Promise<void> = Promise.resolve();
  private writes = 0;
  private lastStored: string | null = null;

  constructor() {
    effect(() => {
      const id = this.id();
      const planExerciseId = this.planExerciseId();
      untracked(() => void this.load(id, planExerciseId));
    });
    // Änderungen aus der Synchronisation übernehmen, solange hier nichts ungespeichert ist
    effect(() => {
      const stored = this.plans.plans()?.find((plan) => plan.id === this.id());
      const state = this.state();
      if (!stored) return;
      if (state === 'ready') untracked(() => this.adopt(stored));
      // Gleich nach dem Hinzufügen geöffnet: Die Übung kommt mit dem nächsten gespeicherten Stand
      else if (state === 'missing') untracked(() => this.recover(stored));
    });
    inject(DestroyRef).onDestroy(() => void this.flush());
    void this.library.refresh();
  }

  protected rowLabel(index: number, side?: 'left' | 'right'): string {
    const set = this.text('plans.config.setNumber', { number: index + 1 });
    return side ? `${set}, ${this.text('plans.config.sideValue.' + side)}` : set;
  }

  /** Kurztext eines Satzes aus der Historie, z. B. „62,5 kg × 9“, „1:30“, „5,2 km“. */
  protected setText(set: HistorySet): string {
    const parts: string[] = [];
    if (set.weightKg !== undefined && set.weightKg > 0) {
      parts.push(
        set.reps !== undefined
          ? `${this.format.weight(set.weightKg)} × ${set.reps}`
          : this.format.weight(set.weightKg),
      );
    } else if (set.reps !== undefined) {
      parts.push(this.text('plans.config.repsValue', { reps: set.reps }));
    }
    if (set.durationSeconds !== undefined) parts.push(this.format.duration(set.durationSeconds));
    if (set.distanceMeters !== undefined) parts.push(this.format.distance(set.distanceMeters));
    return parts.join(' · ');
  }

  protected async chooseType(): Promise<void> {
    const found = this.libraryExercise();
    const allowed = (found?.trackingTypes ?? []).filter(isTrackingType);
    const types = [
      ...new Set<TrackingType>([
        ...(isTrackingType(found?.defaultTrackingType)
          ? [found!.defaultTrackingType as TrackingType]
          : []),
        ...allowed,
        this.type(),
      ]),
    ];
    const handle = this.sheets.open<TrackingTypeChoice, TrackingTypeSheetData>(TrackingTypeSheet, {
      label: this.text('plans.config.typeSheet.title'),
      data: {
        name: this.name(),
        types,
        current: this.type(),
        unilateral: this.unilateral(),
        remember: true,
      },
    });
    const choice = await handle.result;
    if (!choice) return;
    const exerciseId = this.exercise()?.exerciseId;
    // „Als meine Übungseinstellung merken“ (#71): gilt dann auch in anderen Plänen ohne eigene Art
    // Gespeicherte Parameter derselben Art (z. B. Intervall 30/30) bleiben, nur die Seiten ändern sich
    if (choice.remember && exerciseId) {
      const stored = this.exerciseSettings.settings().get(exerciseId);
      const params: Record<string, unknown> =
        stored?.trackingType === choice.type ? { ...stored.params } : {};
      if (TRACKING_SPECS[choice.type].sides) params['unilateral'] = choice.unilateral;
      else delete params['unilateral'];
      void this.exerciseSettings.save(
        exerciseId,
        {
          trackingType: choice.type,
          params: Object.keys(params).length > 0 ? (params as SettingParams) : null,
        },
        'configurator',
      );
    }
    this.edit((exercise) => {
      let next =
        choice.type === this.type() && exercise.trackingType
          ? exercise
          : changeTrackingType(exercise, choice.type);
      if (choice.unilateral !== isUnilateral(next.sets))
        next = { ...next, sets: withSides(next.sets, choice.unilateral) };
      return next;
    });
    void this.announcer.announce(
      this.text('plans.config.typeChanged', {
        type: this.text(`exercises.value.trackingType.${choice.type}`),
      }),
    );
  }

  protected presetActive(preset: IntervalPreset): boolean {
    const sets = this.sets();
    return sets.length > 0 && sets.every((set) => matchesPreset(set, preset));
  }

  protected applyPreset(preset: IntervalPreset): void {
    this.updateSets((sets) => sets.map((set) => applyIntervalPreset(set, preset)));
  }

  protected setTarget(target: Target): void {
    const type = this.type();
    this.updateSets((sets) =>
      sets.map((set) => {
        const next: Record<string, unknown> = { ...set };
        if (target !== 'distance')
          next['durationSeconds'] ??= defaultValue(type, 'durationSeconds');
        else delete next['durationSeconds'];
        if (target !== 'duration') next['distanceMeters'] ??= defaultValue(type, 'distanceMeters');
        else delete next['distanceMeters'];
        return next as SetTemplate;
      }),
    );
  }

  protected setIntensityUnit(unit: IntensityUnit): void {
    this.storedUnit.set(unit);
    this.updateSets((sets) =>
      sets.map((set) => (set.intensityValue !== undefined ? { ...set, intensityUnit: unit } : set)),
    );
  }

  protected setRestIntensity(value: number | undefined): void {
    this.edit((exercise) => {
      const params = { ...(exercise.params ?? {}) };
      if (value === undefined) delete params[REST_INTENSITY_PARAM];
      else params[REST_INTENSITY_PARAM] = Math.round(value * 10) / 10;
      const next: PlanExercise = { ...exercise, params };
      if (Object.keys(params).length === 0) delete (next as { params?: unknown }).params;
      return next;
    });
  }

  protected changeCell(change: SetTableChange): void {
    this.updateRows((rows) =>
      rows.map((row, i) => {
        if (i !== change.index) return row;
        if (change.side === 'right') return { ...row, right: change.set };
        return { ...row, left: change.set };
      }),
    );
  }

  /** FA-CONF-01: Satz hinzufügen als Kopie des letzten (oder mit Startwerten). */
  protected addRow(): void {
    if (this.full()) return;
    const type = this.type();
    this.updateRows((rows) => {
      const last = rows.at(-1);
      if (last) return [...rows, last];
      const set = shapeSet({}, type);
      return this.unilateral()
        ? [{ left: { ...set, side: 'left', restSeconds: 0 }, right: { ...set, side: 'right' } }]
        : [{ left: set }];
    });
    void this.announcer.announce(this.text('plans.config.added', { number: this.rows().length }));
  }

  protected copyRow(index: number): void {
    if (this.full()) return;
    this.updateRows((rows) => {
      const copy = rows.slice();
      copy.splice(index + 1, 0, rows[index]!);
      return copy;
    });
    void this.announcer.announce(
      this.text('plans.config.copied', { number: index + 1, copy: index + 2 }),
    );
  }

  protected removeRow(index: number): void {
    const removed = this.rows()[index];
    if (!removed || this.rows().length <= 1) return;
    this.updateRows((rows) => rows.filter((_, i) => i !== index));
    this.toasts.show(this.text('plans.config.removed', { number: index + 1 }), {
      actionLabel: this.text('plans.edit.undo'),
      action: () =>
        this.updateRows((rows) => {
          const copy = rows.slice();
          copy.splice(Math.min(index, copy.length), 0, removed);
          return copy.slice(0, this.maxRows());
        }),
    });
  }

  /** „Konfiguration speichern“: Offenes schreiben und zurück zum Plan. */
  protected async save(): Promise<void> {
    await this.flush();
    this.toasts.show(this.text('plans.config.saved'));
    await this.router.navigate(this.backLink());
  }

  protected flush(): Promise<void> {
    if (this.saveTimer) clearTimeout(this.saveTimer);
    this.saveTimer = null;
    const exercise = this.exercise();
    if (!exercise || this.state() !== 'ready') return this.saving;
    const id = this.id();
    this.writes++;
    this.saving = this.saving
      .then(async () => {
        const plan = await this.plans.get(id);
        if (!plan) return;
        // Andere Übungen aus dem aktuellen Stand, nur diese Planübung ersetzen
        if (!plan.exercises.some((item) => item.id === exercise.id)) return;
        await this.plans.update(id, {
          name: plan.name,
          description: plan.description,
          tags: plan.tags,
          archived: plan.archived,
          // Gruppe gehört dem Plan bzw. Gruppen-Konfigurator (#61): aus dem aktuellen Stand übernehmen
          exercises: plan.exercises.map((item) =>
            item.id === exercise.id ? withGroupOf(exercise, item) : item,
          ),
        });
      })
      .catch(() => undefined)
      .finally(() => this.writes--);
    return this.saving;
  }

  private updateRows(change: (rows: readonly SetRow[]) => readonly SetRow[]): void {
    this.updateSets(() => fromRows(change(this.rows())));
  }

  private updateSets(change: (sets: readonly SetTemplate[]) => SetTemplate[]): void {
    this.edit((exercise) => ({
      ...exercise,
      trackingType: exercise.trackingType ?? this.type(),
      sets: change(exercise.sets),
    }));
  }

  private edit(change: (exercise: PlanExercise) => PlanExercise): void {
    const current = this.exercise();
    if (!current) return;
    this.exercise.set(change(current));
    this.schedule();
  }

  private schedule(): void {
    if (this.saveTimer) clearTimeout(this.saveTimer);
    this.saveTimer = setTimeout(() => void this.flush(), SAVE_DELAY_MS);
  }

  private async load(id: string, planExerciseId: string): Promise<void> {
    this.state.set('loading');
    const plan = await this.plans.get(id);
    const exercise = plan?.exercises.find((item) => item.id === planExerciseId);
    if (!plan || !exercise) {
      this.state.set('missing');
      return;
    }
    await this.show(plan, exercise);
  }

  private async show(plan: Plan, exercise: PlanExercise): Promise<void> {
    this.apply(plan, exercise);
    this.state.set('ready');
    const sessions = await this.history.sessions(exercise.exerciseId).catch(() => []);
    this.insight.set(this.calculator.insight(sessions));
  }

  /**
   * Nicht gefunden, aber jetzt im gespeicherten Plan: Die Planübung war beim Öffnen noch nicht geschrieben (z. B. direkt
   * nach dem Hinzufügen im Plan-Editor) oder kam per Abgleich.
   */
  private recover(stored: Plan): void {
    const exercise = stored.exercises.find((item) => item.id === this.planExerciseId());
    if (exercise) void this.show(stored, exercise);
  }

  private adopt(stored: Plan): void {
    const snapshot = JSON.stringify(normalizeDraft(stored));
    if (snapshot === this.lastStored) return;
    this.lastStored = snapshot;
    const exercise = stored.exercises.find((item) => item.id === this.planExerciseId());
    if (!exercise) {
      // Auf einem anderen Gerät aus dem Plan entfernt
      if (this.saveTimer === null && this.writes === 0) this.state.set('missing');
      return;
    }
    this.planExercises.set(stored.exercises);
    const pending = this.saveTimer !== null || this.writes > 0;
    if (!pending) this.exercise.set(exercise);
  }

  private apply(plan: Plan, exercise: PlanExercise): void {
    this.lastStored = JSON.stringify(normalizeDraft(plan));
    this.planExercises.set(plan.exercises);
    this.exercise.set(exercise);
  }

  private text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
