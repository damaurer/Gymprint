import { CdkDrag, CdkDragDrop, CdkDragHandle, CdkDropList } from '@angular/cdk/drag-drop';
import { NgTemplateOutlet } from '@angular/common';
import { LiveAnnouncer } from '@angular/cdk/a11y';
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  Injector,
  afterNextRender,
  computed,
  effect,
  inject,
  input,
  signal,
  untracked,
} from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import type { LibraryExercise } from '../../core/exercises/exercise-library';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { FormatService } from '../../core/format/format.service';
import { NumberPipe } from '../../core/format/format.pipes';
import {
  PLAN_LIMITS,
  PLAN_TAGS,
  type Plan,
  type PlanDraft,
  type PlanExercise,
  type PlanGroupType,
  type PlanTag,
} from '../../core/plans/plan';
import { describeSets, newPlanExercise } from '../../core/plans/plan-exercise';
import {
  dissolveGroup,
  dropExercise,
  groupExercises,
  groupParam,
  moveGroup,
  planBlocks,
  stepExercise,
  type GroupParams,
  type PlanBlock,
} from '../../core/plans/plan-groups';
import { PlanService, normalizeDraft } from '../../core/plans/plan.service';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { Icon } from '../../shared/icon/icon';
import { ActionBar } from '../../shared/ui/action-bar/action-bar';
import { Button } from '../../shared/ui/button/button';
import { Chip } from '../../shared/ui/chip/chip';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';
import { Field, Input } from '../../shared/ui/form/field';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { ExerciseThumb } from '../exercises/exercise-thumb';
import { HowToSheet, type HowToSheetData, howToData } from '../exercises/how-to-sheet';
import { ExercisePicker, type ExercisePickerData } from './exercise-picker';
import { GroupTypeSheet, type GroupTypeSheetData } from './group-type-sheet';
import { planMinutes } from './plan-list';

/** Wartezeit nach der letzten Eingabe in Name oder Beschreibung, bevor lokal gespeichert wird. */
const SAVE_DELAY_MS = 600;

/**
 * Bildschirm `PlanBearbeiten` (#59, docs/04 §5.5): Schritt 1 Plan-Info (Name, Beschreibung, Tags aus der festen
 * Liste), Schritt 2 Übungen, freigeschaltet erst, wenn der Plan existiert (FA-PLAN-02). Ein neuer Plan entsteht lokal
 * mit „Weiter“ (UUID im Client), danach speichert jede Änderung sofort auf dem Gerät und über die Warteschlange; „Plan
 * speichern“ schreibt Offenes und kehrt zur Übersicht zurück. Reihenfolge per Ziehen (CDK) oder Tastatur am Ziehgriff
 * (Pfeiltasten, überall in der Zeile Alt+↑/↓, Klärung #23 Punkt 8), Entfernen mit Rückgängig, geschätzte Dauer live.
 * Ändert ein anderes Gerät den Plan, übernimmt der Bildschirm den neuen Stand, solange hier nichts ungespeichert ist.
 *
 * Gruppen (#61): „Auswählen“ schaltet die Zeilen auf Auswahl, „Gruppieren“ fragt die Art (Supersatz, Zirkel, AMRAP,
 * EMOM) und fasst die gewählten Übungen zusammen. Eine Gruppe steht als Klammer mit Kopfzeile (Art und Kurzinfo, Link
 * zum Gruppen-Konfigurator, ganze Gruppe verschieben, auflösen). Per Tastatur tritt eine Übung an der Grenze erst aus
 * ihrer Gruppe aus bzw. in die benachbarte ein (`stepExercise`), beim Ziehen entscheidet die Lage (`dropExercise`).
 */
@Component({
  selector: 'gp-plan-editor',
  imports: [
    ActionBar,
    Button,
    CdkDrag,
    CdkDragHandle,
    CdkDropList,
    Chip,
    EmptyState,
    ExerciseThumb,
    Field,
    Icon,
    Input,
    NgTemplateOutlet,
    NumberPipe,
    RouterLink,
    TranslatePipe,
  ],
  template: `
    @switch (state()) {
      @case ('loading') {
        <p class="hint" role="status">{{ 'plans.edit.loading' | translate }}</p>
      }
      @case ('missing') {
        <gp-empty-state
          icon="plans"
          [title]="'plans.edit.notFoundTitle' | translate"
          [text]="'plans.edit.notFoundText' | translate"
        >
          <a gpButton gpEmptyAction routerLink="/plans">
            {{ 'plans.edit.toOverview' | translate }}
          </a>
        </gp-empty-state>
      }
      @default {
        <div class="columns">
          <section class="step" aria-labelledby="plan-step-1">
            <h2 id="plan-step-1" class="step-title">{{ 'plans.edit.step1' | translate }}</h2>
            <form
              class="card info"
              data-testid="plan-info"
              novalidate
              (submit)="$event.preventDefault(); next()"
            >
              <gp-field
                class="name"
                [label]="'plans.edit.name' | translate"
                [required]="true"
                [error]="nameError() ? ('plans.edit.nameRequired' | translate) : ''"
              >
                <input
                  gpInput
                  type="text"
                  autocomplete="off"
                  data-testid="plan-name"
                  [attr.maxlength]="limits.name"
                  [placeholder]="'plans.edit.namePlaceholder' | translate"
                  [value]="name()"
                  (input)="setName($any($event.target).value)"
                  (blur)="flush()"
                />
              </gp-field>
              <gp-field [label]="'plans.edit.description' | translate">
                <textarea
                  gpInput
                  rows="2"
                  data-testid="plan-description"
                  [attr.maxlength]="limits.description"
                  [value]="description()"
                  (input)="setDescription($any($event.target).value)"
                  (blur)="flush()"
                ></textarea>
              </gp-field>
              <fieldset class="tags">
                <legend class="label">{{ 'plans.edit.tags' | translate }}</legend>
                <div class="chips">
                  @for (tag of allTags; track tag) {
                    <button
                      gpChip
                      type="button"
                      [selected]="tags().includes(tag)"
                      (click)="toggleTag(tag)"
                    >
                      {{ 'plan.tag.' + tag | translate }}
                    </button>
                  }
                </div>
              </fieldset>
              @if (!planId()) {
                <button gpButton type="submit" data-testid="plan-next">
                  {{ 'plans.edit.next' | translate }}
                  <gp-icon name="arrow-right" />
                </button>
              }
            </form>
          </section>

          <section
            class="step exercises"
            aria-labelledby="plan-step-2"
            [class.locked]="!planId()"
            data-testid="plan-exercises"
          >
            <h2 id="plan-step-2" class="step-title">{{ 'plans.edit.step2' | translate }}</h2>
            @if (!planId()) {
              <p class="hint" data-testid="plan-locked">{{ 'plans.edit.locked' | translate }}</p>
            } @else {
              <p class="duration" role="status" data-testid="plan-duration">
                {{ 'plans.edit.duration' | translate: { minutes: minutes() | gpNumber } }}
              </p>
              <p class="gp-sr-only" id="plan-move-hint">{{ 'plans.edit.moveHint' | translate }}</p>
              @if (exercises().length > 0) {
                <div class="tools" data-testid="plan-group-tools">
                  @if (selecting()) {
                    <p class="hint" role="status">
                      {{
                        (selected().length === 1
                          ? 'plans.group.selectedOne'
                          : 'plans.group.selected'
                        ) | translate: { count: selected().length }
                      }}
                    </p>
                    <button
                      gpButton
                      type="button"
                      aria-haspopup="dialog"
                      data-testid="plan-group"
                      [disabled]="selected().length === 0"
                      (click)="group()"
                    >
                      {{ 'plans.group.group' | translate }}
                    </button>
                    <button gpButton="text" type="button" (click)="stopSelecting()">
                      {{ 'plans.group.cancel' | translate }}
                    </button>
                  } @else {
                    <button
                      gpButton="text"
                      type="button"
                      data-testid="plan-select"
                      (click)="startSelecting()"
                    >
                      {{ 'plans.group.select' | translate }}
                    </button>
                  }
                </div>
                <ol
                  class="items"
                  cdkDropList
                  cdkDropListLockAxis="y"
                  data-testid="plan-exercise-list"
                  [cdkDropListDisabled]="selecting()"
                  [attr.aria-label]="'plans.edit.listLabel' | translate"
                  (cdkDropListDropped)="dropped($event)"
                >
                  <!-- Zeile einer Planübung; im Listenelement deklariert, damit cdkDrag die Liste findet -->
                  <ng-template #item let-exercise let-i="i" let-grouped="grouped">
                    <li
                      class="item"
                      cdkDrag
                      [class.grouped]="grouped"
                      [attr.data-plan-exercise]="exercise.id"
                    >
                      <button
                        class="handle"
                        type="button"
                        cdkDragHandle
                        aria-describedby="plan-move-hint"
                        [attr.aria-label]="
                          'plans.edit.move'
                            | translate
                              : {
                                  name: exerciseName(exercise),
                                  position: i + 1,
                                  count: exercises().length,
                                }
                        "
                        (keydown.alt.arrowup)="$event.preventDefault(); step(i, -1)"
                        (keydown.alt.arrowdown)="$event.preventDefault(); step(i, 1)"
                        (keydown.arrowup)="$event.preventDefault(); step(i, -1)"
                        (keydown.arrowdown)="$event.preventDefault(); step(i, 1)"
                      >
                        <gp-icon name="drag-handle" />
                      </button>
                      <!-- Ausführung jederzeit sichtbar (ADR 0118): Vorschaubild öffnet Clip und Beschreibung groß -->
                      @if (entry(exercise); as found) {
                        <button
                          class="thumb"
                          type="button"
                          data-testid="plan-how-to"
                          [attr.aria-label]="
                            'workout.howToOpen' | translate: { name: exerciseName(exercise) }
                          "
                          (click)="showHowTo(found)"
                        >
                          <gp-exercise-thumb [exercise]="found" />
                        </button>
                      }
                      @if (selecting()) {
                        <button
                          class="row"
                          type="button"
                          [attr.aria-pressed]="selected().includes(exercise.id)"
                          (click)="toggleSelected(exercise.id)"
                        >
                          <span class="text">
                            <span class="name">{{ exerciseName(exercise) }}</span>
                            <span class="summary">{{ summary(exercise) }}</span>
                          </span>
                          <span class="check" [class.on]="selected().includes(exercise.id)">
                            @if (selected().includes(exercise.id)) {
                              <gp-icon name="check" />
                            }
                          </span>
                        </button>
                      } @else {
                        <a
                          class="row"
                          (keydown.alt.arrowup)="$event.preventDefault(); step(i, -1)"
                          (keydown.alt.arrowdown)="$event.preventDefault(); step(i, 1)"
                          [routerLink]="['/plans', planId(), 'exercise', exercise.id]"
                        >
                          <!-- Name = sichtbarer Text plus „einstellen“ (axe: label-content-name-mismatch) -->
                          <span class="text">
                            <span class="name">{{ exerciseName(exercise) }}</span>
                            <span class="summary">{{ summary(exercise) }}</span>
                            <span class="gp-sr-only">{{ 'plans.edit.configure' | translate }}</span>
                          </span>
                          <gp-icon name="chevron-right" />
                        </a>
                      }
                      <button
                        gpButton="icon"
                        type="button"
                        [attr.aria-label]="
                          'plans.edit.remove' | translate: { name: exerciseName(exercise) }
                        "
                        (click)="remove(i)"
                        (keydown.alt.arrowup)="$event.preventDefault(); step(i, -1)"
                        (keydown.alt.arrowdown)="$event.preventDefault(); step(i, 1)"
                      >
                        <gp-icon name="close" />
                      </button>
                    </li>
                  </ng-template>
                  @for (block of blocks(); track blockKey(block)) {
                    @if (block.kind === 'group') {
                      <li
                        class="group-head"
                        data-testid="plan-group-head"
                        [attr.data-plan-group]="block.groupId"
                      >
                        <a
                          class="group-link"
                          [routerLink]="['/plans', planId(), 'group', block.groupId]"
                        >
                          <span class="group-title">{{
                            groupTitle(block.type, block.params)
                          }}</span>
                          <span class="gp-sr-only">{{ 'plans.edit.configure' | translate }}</span>
                          <gp-icon name="chevron-right" />
                        </a>
                        <button
                          gpButton="icon"
                          type="button"
                          [attr.aria-label]="
                            'plans.group.moveUp'
                              | translate: { name: groupTitle(block.type, block.params) }
                          "
                          data-move="up"
                          [disabled]="block.members[0]!.index === 0"
                          (click)="shiftGroup(block.groupId, -1)"
                        >
                          <gp-icon name="chevron-up" />
                        </button>
                        <button
                          gpButton="icon"
                          type="button"
                          [attr.aria-label]="
                            'plans.group.moveDown'
                              | translate: { name: groupTitle(block.type, block.params) }
                          "
                          data-move="down"
                          [disabled]="block.members.at(-1)!.index === exercises().length - 1"
                          (click)="shiftGroup(block.groupId, 1)"
                        >
                          <gp-icon name="chevron-down" />
                        </button>
                        <button
                          gpButton="text"
                          type="button"
                          data-testid="plan-group-dissolve"
                          (click)="dissolve(block.groupId)"
                        >
                          <!-- Name beginnt mit dem sichtbaren Text (axe: label-content-name-mismatch) -->
                          {{ 'plans.group.dissolve' | translate
                          }}<span class="gp-sr-only"
                            >: {{ groupTitle(block.type, block.params) }}</span
                          >
                        </button>
                      </li>
                      @for (member of block.members; track member.exercise.id) {
                        <ng-container
                          [ngTemplateOutlet]="item"
                          [ngTemplateOutletContext]="{
                            $implicit: member.exercise,
                            i: member.index,
                            grouped: true,
                          }"
                        />
                      }
                    } @else {
                      <ng-container
                        [ngTemplateOutlet]="item"
                        [ngTemplateOutletContext]="{
                          $implicit: block.exercise,
                          i: block.index,
                          grouped: false,
                        }"
                      />
                    }
                  }
                </ol>
              } @else {
                <p class="hint">{{ 'plans.edit.noExercises' | translate }}</p>
              }
              @if (exercises().length >= limits.exercises) {
                <p class="hint">{{ 'plans.edit.limit' | translate: { max: limits.exercises } }}</p>
              } @else {
                <button
                  class="add"
                  type="button"
                  aria-haspopup="dialog"
                  data-testid="plan-add-exercise"
                  (click)="addExercises()"
                >
                  <gp-icon name="plus" />
                  {{ 'plans.edit.addExercise' | translate }}
                </button>
              }
            }
          </section>
        </div>

        @if (planId()) {
          <p class="hint autosave">{{ 'plans.edit.autosave' | translate }}</p>
          <gp-action-bar class="save">
            @if (exercises().length > 0) {
              <button
                gpButton="secondary"
                type="button"
                data-testid="plan-start"
                (click)="startWorkout()"
              >
                <gp-icon name="play" />
                {{ 'plans.edit.start' | translate }}
              </button>
            }
            <button gpButton type="button" data-testid="plan-save" (click)="save()">
              {{ 'plans.edit.save' | translate }}
            </button>
          </gp-action-bar>
        }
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

    .columns {
      display: grid;
      gap: var(--gp-space-6);
      align-items: start;
    }

    .step {
      display: grid;
      gap: var(--gp-space-3);
    }

    .step-title {
      color: var(--gp-color-action-text);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .card {
      display: grid;
      gap: var(--gp-space-4);
      padding: var(--gp-space-4);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface);
    }

    .name input {
      font: var(--gp-text-title-l);
    }

    .tags {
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
      gap: var(--gp-space-4) var(--gp-space-2);
    }

    .locked .step-title {
      color: var(--gp-color-text-secondary);
    }

    .hint,
    .duration {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .items {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .item {
      display: flex;
      align-items: center;
      gap: var(--gp-space-1);
      min-height: 64px;
      padding: 0 var(--gp-space-1);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface);
    }

    .handle {
      display: grid;
      flex: none;
      place-items: center;
      width: var(--gp-touch-min);
      height: var(--gp-touch-min);
      border: 0;
      border-radius: var(--gp-radius-s);
      background: none;
      color: var(--gp-color-text-muted);
      cursor: grab;
      touch-action: none;
    }

    .thumb {
      flex: none;
      padding: 0;
      border: 0;
      border-radius: var(--gp-radius-s);
      background: none;
      cursor: pointer;
      --gp-thumb-size: 3rem;
    }

    .row {
      display: flex;
      flex: 1;
      align-items: center;
      gap: var(--gp-space-2);
      min-width: 0;
      min-height: var(--gp-touch-min);
      color: var(--gp-color-text);
      text-decoration: none;
    }

    .text {
      display: grid;
      flex: 1;
      min-width: 0;
    }

    .name,
    .summary {
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    .name {
      font-weight: 600;
    }

    .summary {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .tools {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: flex-end;
      gap: var(--gp-space-2);
    }

    .tools .hint {
      flex: 1;
    }

    /* Gruppe: Kopfzeile und Klammer links über alle ihre Übungen (#61) */
    .group-head {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--gp-space-1);
      margin-top: var(--gp-space-2);
      padding-left: var(--gp-space-2);
      border-left: 3px solid var(--gp-color-action);
      border-top-left-radius: var(--gp-radius-s);
    }

    /* Auf dem Smartphone steht die Kurzinfo allein in der ersten Zeile, die Aktionen darunter */
    .group-link {
      display: flex;
      flex: 1 1 14rem;
      align-items: center;
      gap: var(--gp-space-1);
      min-width: 0;
      min-height: var(--gp-touch-min);
      color: var(--gp-color-action-text);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-decoration: none;
      text-transform: uppercase;
    }

    .group-title {
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    .item.grouped {
      margin-left: 0;
      border-left: 3px solid var(--gp-color-action);
      border-top-left-radius: 0;
      border-bottom-left-radius: 0;
    }

    button.row {
      border: 0;
      background: none;
      font: inherit;
      text-align: start;
      cursor: pointer;
    }

    .check {
      display: grid;
      flex: none;
      place-items: center;
      width: 28px;
      height: 28px;
      border: 2px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-s);
      color: var(--gp-color-action-text);
    }

    .check.on {
      border-color: var(--gp-color-action);
      background: var(--gp-color-action-tint);
    }

    .add {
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

    .add:hover {
      background: var(--gp-color-action-tint);
    }

    /* Beim Ziehen: Vorschau über allem, Platzhalter gedämpft */
    .cdk-drag-preview {
      box-shadow: none;
      outline: 1px solid var(--gp-color-action);
    }

    .cdk-drag-placeholder {
      opacity: 0.3;
    }

    .cdk-drop-list-dragging .item:not(.cdk-drag-placeholder) {
      transition: transform 200ms ease;
    }

    @media (prefers-reduced-motion: reduce) {
      .cdk-drop-list-dragging .item:not(.cdk-drag-placeholder) {
        transition: none;
      }
    }

    @include bp.from(bp.$medium) {
      .columns {
        grid-template-columns: repeat(2, minmax(0, 1fr));
      }
    }

    @include bp.from(bp.$large) {
      :host {
        padding-bottom: 0;
      }
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PlanEditor {
  /** Plan-ID aus der Route; fehlt bei `/plans/new`. */
  readonly id = input<string>();

  private readonly plans = inject(PlanService);
  private readonly library = inject(ExerciseLibraryService);
  private readonly language = inject(PreferencesService).language;
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);
  private readonly sheets = inject(SheetService);
  private readonly toasts = inject(ToastService);
  private readonly announcer = inject(LiveAnnouncer);
  private readonly router = inject(Router);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  private readonly injector = inject(Injector);

  protected readonly limits = PLAN_LIMITS;
  protected readonly allTags = PLAN_TAGS;

  protected readonly state = signal<'loading' | 'missing' | 'ready'>('loading');
  protected readonly planId = signal<string | null>(null);
  protected readonly name = signal('');
  protected readonly description = signal('');
  protected readonly tags = signal<readonly PlanTag[]>([]);
  protected readonly exercises = signal<readonly PlanExercise[]>([]);
  protected readonly nameError = signal(false);
  protected readonly minutes = computed(() => planMinutes({ exercises: this.exercises() }));
  protected readonly blocks = computed(() => planBlocks(this.exercises()));
  protected readonly selecting = signal(false);
  protected readonly selected = signal<readonly string[]>([]);

  /** Übungen der Bibliothek nach ID, für Namen in der Liste (auch offline aus dem Spiegel). */
  private readonly byId = computed(
    () => new Map((this.library.exercises() ?? []).map((exercise) => [exercise.id, exercise])),
  );

  private plan: Plan | null = null;
  private saveTimer: ReturnType<typeof setTimeout> | null = null;
  private saving: Promise<void> = Promise.resolve();
  /** Laufende Schreibvorgänge; solange einer läuft, ist der gespeicherte Stand nicht der neueste. */
  private writes = 0;
  /** Zuletzt gesehener gespeicherter Stand (normalisiert), um Änderungen anderer Geräte zu erkennen. */
  private lastStored: string | null = null;

  constructor() {
    effect(() => {
      const id = this.id();
      untracked(() => void this.load(id));
    });
    // Änderungen aus der Synchronisation übernehmen, solange hier nichts ungespeichert ist
    effect(() => {
      const id = this.planId();
      const stored = id ? this.plans.plans()?.find((plan) => plan.id === id) : undefined;
      if (stored) untracked(() => this.adopt(stored));
    });
    inject(DestroyRef).onDestroy(() => void this.flush());
    void this.library.refresh();
  }

  /** Übung der Bibliothek zu einer Planübung (für Vorschaubild und Ausführung), sonst `undefined`. */
  protected entry(exercise: PlanExercise): LibraryExercise | undefined {
    return this.byId().get(exercise.exerciseId);
  }

  /** Ausführung groß mit Beschreibung, ohne die Bearbeitung zu verlassen (ADR 0118). */
  protected showHowTo(exercise: LibraryExercise): void {
    const data = howToData(exercise, this.language());
    this.sheets.open<void, HowToSheetData>(HowToSheet, { data, label: data.name });
  }

  protected exerciseName(exercise: PlanExercise): string {
    const found: LibraryExercise | undefined = this.byId().get(exercise.exerciseId);
    if (!found) return this.text('plans.edit.unknownExercise');
    return this.language() === 'de' ? found.nameDe : found.nameEn;
  }

  /** „3 × 10 · 1:30 Pause“, „3 × 30 s“, „8 Runden · 20 s“ oder „4 Sätze“. */
  protected summary(exercise: PlanExercise): string {
    return describeSets(
      exercise.sets,
      (key, params) => this.text(key, params),
      (seconds) => this.format.duration(seconds),
    );
  }

  protected setName(value: string): void {
    this.name.set(value);
    if (value.trim()) this.nameError.set(false);
    this.schedule();
  }

  protected setDescription(value: string): void {
    this.description.set(value);
    this.schedule();
  }

  protected toggleTag(tag: PlanTag): void {
    this.tags.update((tags) =>
      tags.includes(tag) ? tags.filter((t) => t !== tag) : [...tags, tag],
    );
    void this.flush();
  }

  /** Schritt 1 abschließen: Plan lokal anlegen und Schritt 2 freischalten. */
  protected async next(): Promise<void> {
    if (!this.name().trim()) {
      this.nameError.set(true);
      return;
    }
    const id = await this.plans.create(this.draft());
    await this.router.navigate(['/plans', id], { replaceUrl: true });
  }

  protected dropped(event: CdkDragDrop<unknown>): void {
    const { previousIndex: from, currentIndex: to } = event;
    const list = this.exercises();
    if (from === to || !list[from]) return;
    const moved = list[from];
    this.exercises.set(dropExercise(list, from, to));
    void this.flush();
    void this.announcer.announce(
      this.text('plans.edit.moved', {
        name: this.exerciseName(moved),
        position: to + 1,
        count: list.length,
      }),
    );
  }

  /**
   * Ein Schritt per Tastatur: verschiebt die Übung oder lässt sie an der Grenze einer Gruppe aus- bzw. eintreten,
   * speichert, sagt das Ergebnis an und lässt den Fokus am Ziehgriff.
   */
  protected step(index: number, delta: -1 | 1): void {
    const list = this.exercises();
    const item = list[index];
    if (!item) return;
    const groupOf = (id: string | undefined) => {
      const block = this.blocks().find((b) => b.kind === 'group' && b.groupId === id);
      return block?.kind === 'group' ? this.groupTitle(block.type, block.params) : '';
    };
    // Name der Gruppe, die verlassen wird, vor der Änderung bestimmen
    const before = groupOf(item.groupId);
    const result = stepExercise(list, index, delta);
    if (result.change === 'none') return;
    this.exercises.set(result.exercises);
    void this.flush();
    const name = this.exerciseName(item);
    const message =
      result.change === 'moved'
        ? this.text('plans.edit.moved', { name, position: result.index + 1, count: list.length })
        : result.change === 'joined'
          ? this.text('plans.group.joined', { name, group: groupOf(result.groupId) })
          : this.text('plans.group.left', { name, group: before });
    void this.announcer.announce(message);
    this.focusHandle(item.id);
  }

  protected blockKey(block: PlanBlock): string {
    return block.kind === 'group' ? `group:${block.groupId}` : block.exercise.id;
  }

  /** „Supersatz · 3 Runden“, „AMRAP 12 Min.“, „EMOM 10 Min.“, dazu die Pause nach der Gruppe. */
  protected groupTitle(type: PlanGroupType, params: GroupParams): string {
    const main =
      type === 'amrap'
        ? this.text('plans.group.title.amrap', {
            minutes: this.format.number(groupParam(params, 'timeCapSeconds') / 60),
          })
        : type === 'emom'
          ? this.text('plans.group.title.emom', { minutes: groupParam(params, 'minutes') })
          : this.text(`plans.group.title.${type}`, { rounds: groupParam(params, 'rounds') });
    const rest = groupParam(params, 'restAfterSeconds');
    if (!rest) return main;
    return `${main} · ${this.text('plans.group.restAfter', { rest: this.format.duration(rest) })}`;
  }

  protected startSelecting(): void {
    this.selected.set([]);
    this.selecting.set(true);
  }

  protected stopSelecting(): void {
    this.selecting.set(false);
    this.selected.set([]);
  }

  protected toggleSelected(id: string): void {
    this.selected.update((ids) =>
      ids.includes(id) ? ids.filter((other) => other !== id) : [...ids, id],
    );
  }

  /** „Gruppieren“: Art wählen, gewählte Übungen zusammenfassen, Gruppe ansagen. */
  protected async group(): Promise<void> {
    const ids = this.selected();
    if (ids.length === 0) return;
    const handle = this.sheets.open<PlanGroupType, GroupTypeSheetData>(GroupTypeSheet, {
      label: this.text('plans.group.typeSheet.title'),
      data: { count: ids.length },
    });
    const type = await handle.result;
    if (!type) return;
    const result = groupExercises(this.exercises(), ids, type);
    this.exercises.set(result.exercises);
    this.stopSelecting();
    await this.flush();
    const block = this.blocks().find((b) => b.kind === 'group' && b.groupId === result.groupId);
    if (block?.kind === 'group')
      void this.announcer.announce(
        this.text('plans.group.grouped', { group: this.groupTitle(block.type, block.params) }),
      );
  }

  /** Gruppe auflösen; die Übungen bleiben mit allen Sätzen, „Rückgängig“ stellt die Gruppe wieder her. */
  protected dissolve(groupId: string): void {
    const before = this.exercises();
    const block = this.blocks().find((b) => b.kind === 'group' && b.groupId === groupId);
    if (block?.kind !== 'group') return;
    this.exercises.set(dissolveGroup(before, groupId));
    void this.flush();
    this.toasts.show(
      this.text('plans.group.dissolved', { group: this.groupTitle(block.type, block.params) }),
      {
        actionLabel: this.text('plans.edit.undo'),
        action: () => {
          const ids = block.members.map((member) => member.exercise.id);
          const current = this.exercises();
          // Nur zurücksetzen, solange die Übungen noch ohne Gruppe hintereinander stehen
          if (!ids.every((id) => current.some((e) => e.id === id && !e.groupId))) return;
          const restored = new Map(block.members.map((m) => [m.exercise.id, m.exercise]));
          this.exercises.set(current.map((e) => restored.get(e.id) ?? e));
          void this.flush();
        },
      },
    );
  }

  protected shiftGroup(groupId: string, delta: -1 | 1): void {
    this.exercises.set(moveGroup(this.exercises(), groupId, delta));
    void this.flush();
    const block = this.blocks().find((b) => b.kind === 'group' && b.groupId === groupId);
    if (block?.kind !== 'group') return;
    void this.announcer.announce(
      this.text('plans.group.groupMoved', {
        group: this.groupTitle(block.type, block.params),
        position: block.members[0]!.index + 1,
        count: this.exercises().length,
      }),
    );
    afterNextRender(
      () =>
        this.host.nativeElement
          .querySelector<HTMLElement>(
            `[data-plan-group="${groupId}"] [data-move="${delta < 0 ? 'up' : 'down'}"]`,
          )
          ?.focus(),
      { injector: this.injector },
    );
  }

  private focusHandle(id: string): void {
    afterNextRender(
      () =>
        this.host.nativeElement
          .querySelector<HTMLElement>(`[data-plan-exercise="${id}"] .handle`)
          ?.focus(),
      { injector: this.injector },
    );
  }

  /** Entfernt eine Übung; „Rückgängig“ setzt sie an dieselbe Stelle zurück. */
  protected remove(index: number): void {
    const removed = this.exercises()[index];
    if (!removed) return;
    this.exercises.update((list) => list.filter((exercise) => exercise.id !== removed.id));
    void this.flush();
    this.toasts.show(this.text('plans.edit.removed', { name: this.exerciseName(removed) }), {
      actionLabel: this.text('plans.edit.undo'),
      action: () => {
        if (this.exercises().some((exercise) => exercise.id === removed.id)) return;
        this.exercises.update((list) => {
          const copy = list.slice();
          copy.splice(Math.min(index, copy.length), 0, removed);
          return copy;
        });
        void this.flush();
      },
    });
  }

  protected async addExercises(): Promise<void> {
    const handle = this.sheets.open<string[], ExercisePickerData>(ExercisePicker, {
      label: this.text('plans.picker.title'),
      data: {
        inPlan: this.exercises().map((exercise) => exercise.exerciseId),
        remaining: PLAN_LIMITS.exercises - this.exercises().length,
      },
    });
    const chosen = (await handle.result) ?? [];
    if (chosen.length === 0) return;
    const added = chosen
      .map((id) => this.byId().get(id))
      .filter((exercise): exercise is LibraryExercise => !!exercise)
      .map(newPlanExercise);
    this.exercises.update((list) => [...list, ...added].slice(0, PLAN_LIMITS.exercises));
    await this.flush();
  }

  /** „Plan speichern“: Offenes schreiben und zur Übersicht. */
  protected async save(): Promise<void> {
    if (!this.name().trim()) {
      this.nameError.set(true);
      return;
    }
    await this.flush();
    this.toasts.show(this.text('plans.edit.saved'));
    await this.router.navigate(['/plans']);
  }

  /** „Training starten“ (#65): erst den Stand speichern, dann mit diesem Plan ins Training. */
  protected async startWorkout(): Promise<void> {
    await this.flush();
    const id = this.planId();
    if (id) await this.router.navigate(['/workout'], { queryParams: { plan: id } });
  }

  /** Schreibt den aktuellen Stand sofort; ohne Namen bleibt der gespeicherte Name stehen. */
  protected flush(): Promise<void> {
    if (this.saveTimer) clearTimeout(this.saveTimer);
    this.saveTimer = null;
    const id = this.planId();
    if (!id || this.state() !== 'ready') return this.saving;
    if (!this.name().trim()) this.nameError.set(true);
    const draft = this.draft();
    const name = draft.name.trim() ? draft.name : (this.plan?.name ?? '');
    this.writes++;
    this.saving = this.saving
      .then(() => this.plans.update(id, { ...draft, name }))
      .catch(() => undefined)
      .finally(() => this.writes--);
    return this.saving;
  }

  private schedule(): void {
    if (!this.planId()) return;
    if (this.saveTimer) clearTimeout(this.saveTimer);
    this.saveTimer = setTimeout(() => void this.flush(), SAVE_DELAY_MS);
  }

  private draft(): PlanDraft {
    return {
      name: this.name(),
      description: this.description(),
      tags: this.tags(),
      exercises: this.exercises(),
    };
  }

  private async load(id: string | undefined): Promise<void> {
    if (!id) {
      this.planId.set(null);
      this.state.set('ready');
      return;
    }
    this.state.set('loading');
    const plan = await this.plans.get(id);
    if (!plan) {
      this.state.set('missing');
      return;
    }
    this.apply(plan);
    this.planId.set(id);
    this.state.set('ready');
  }

  private adopt(stored: Plan): void {
    const snapshot = JSON.stringify(normalizeDraft(stored));
    if (snapshot === this.lastStored) return;
    this.lastStored = snapshot;
    this.plan = stored;
    const pending = this.saveTimer !== null || this.writes > 0;
    if (!pending && snapshot !== JSON.stringify(normalizeDraft(this.draft()))) this.apply(stored);
  }

  private apply(plan: Plan): void {
    this.plan = plan;
    this.lastStored = JSON.stringify(normalizeDraft(plan));
    this.name.set(plan.name);
    this.description.set(plan.description ?? '');
    this.tags.set(plan.tags);
    this.exercises.set(plan.exercises);
  }

  private text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
