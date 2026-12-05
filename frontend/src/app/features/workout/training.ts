import { NgTemplateOutlet } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  DOCUMENT,
  DestroyRef,
  computed,
  effect,
  inject,
  input,
  output,
  signal,
  untracked,
} from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import {
  changedEntries,
  equipmentText,
  type EquipmentEntry,
} from '../../core/exercises/exercise-settings';
import { FormatService } from '../../core/format/format.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { LOCAL_NOW, LocalStore } from '../../core/offline/local-store.service';
import { isTrackingType, type TrackingType } from '../../core/plans/set-fields';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { SettingsService } from '../../core/settings/settings.service';
import { DeviceSettingsService } from '../../core/settings/device-settings.service';
import { ShortcutService } from '../../core/shortcuts/shortcut.service';
import {
  type RestNotice,
  RestNotificationService,
} from '../../core/workout/rest-notification.service';
import { type Bests, type PersonalRecord, personalRecords } from '../../core/workout/metrics';
import { RestSignalService } from '../../core/workout/rest-signal.service';
import {
  type SetTimer,
  type TimerMode,
  intervalPosition,
  isPaused,
  isTimed,
  timerDueAt,
  timerElapsed,
} from '../../core/workout/set-timer';
import { WakeLockService } from '../../core/workout/wake-lock.service';
import {
  type RoundPosition,
  completeMinute,
  completeRound,
  completedRounds,
  endRoundClock,
  finishRoundFormat,
  minuteActive,
  minuteLogged,
  minuteTask,
  partialMembers,
  roundPosition,
  setPartialReps,
  startRoundClock,
} from '../../core/workout/round-format';
import {
  type ActiveWorkout,
  type LoggedSet,
  type PlanValueField,
  type SetLabel,
  type SetMark,
  type SetValues,
  type WorkoutExercise,
  type WorkoutState,
  activeSet,
  addExercises,
  keepDuplicates,
  possibleDuplicates,
  adjust,
  canReplace,
  canSkip,
  adjustIntervalRest,
  adjustRestIntensity,
  changeEquipmentSettings,
  cancelTimer,
  changeExerciseType,
  completeSet,
  correctSet,
  deleteSet,
  doneCount,
  extendRest,
  groupRange,
  groupRound,
  isExerciseDone,
  isRoundFormat,
  isSided,
  markOf,
  markSet,
  metricsOf,
  neighbour,
  nextOpen,
  pauseTimer,
  phaseOf,
  pickValues,
  plannedCount,
  progressOf,
  readState,
  restRemaining,
  resumeTimer,
  selectExercise,
  setLabels,
  setTimerMode,
  skipExercise,
  skipRest,
  substituteExercise,
  unskipExercise,
  startTimer,
  stopTimer,
  timerExerciseIndex,
  touch,
  undoSet,
  valueFields,
  workSets,
} from '../../core/workout/workout';
import { replacementCandidates } from '../../core/workout/replacements';
import { WorkoutHistory } from '../../core/workout/workout-history';
import { WorkoutService } from '../../core/workout/workout.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import {
  type TrackingTypeChoice,
  TrackingTypeSheet,
  type TrackingTypeSheetData,
} from '../plans/tracking-type-sheet';
import { EquipmentSheet, type EquipmentSheetData } from '../exercises/equipment-sheet';
import { ExercisePicker, type ExercisePickerData } from '../plans/exercise-picker';
import { type ReplaceChoice, ReplaceSheet, type ReplaceSheetData } from './replace-sheet';
import { type SkipChoice, SkipSheet, type SkipSheetData } from './skip-sheet';
import { ActiveSet, type ValueChange } from './active-set';
import {
  GroupBar,
  type GroupMember,
  type PartialInput,
  RoundPanel,
  type RoundTask,
} from './group-panel';
import { RecordText } from './record-text';
import { RestTimer } from './rest-timer';
import { SetEditSheet, type SetEditResult, type SetEditSheetData } from './set-edit-sheet';
import { SetText } from './set-text';
import type { PhaseIntensityChange } from './set-timers';
import { ValueInputs } from './value-inputs';
import { VoiceIndicator, VoiceRow } from './voice-control';

/** Höchstzahl der Übungen einer Einheit wie `WorkoutSession.MAX_EXERCISES` auf dem Server. */
export const MAX_WORKOUT_EXERCISES = 60;

/** So lange steht das Bestätigungsband mit „Rückgängig“ (FA-LOG-03, docs/02 §4.3a). */
export const CONFIRM_BAND_MS = 5000;

/** Platzhalter für die Abschlusszeit im vorberechneten Stand der Benachrichtigung; der Service Worker ersetzt ihn. */
const NOTIFICATION_PLACEHOLDER_AT = new Date(0).toISOString();

/** Takt während der Pause und eines Timers, damit die Anzeige nie eine Sekunde hinterherläuft; sonst jede Sekunde. */
const REST_TICK_MS = 250;

/**
 * Ein Phasenwechsel oder Ende, das länger zurückliegt (Bildschirmsperre, Hintergrund, Neuladen), wird still nachgeholt
 * statt nachgespielt (#69).
 */
export const TIMER_CATCH_UP_MS = 2000;
/** Ankündigung vor dem Phasenwechsel bzw. Ende (FA-TYPE-04). */
export const TIMER_WARNING_MS = 3000;

/**
 * Stand, der beim Verlassen der Seite noch nicht in IndexedDB stand (Schreibvorgänge laufen nacheinander und brauchen
 * unter Last etwas). `sessionStorage` schreibt sofort; nach dem Neuladen übernimmt das Training ihn.
 */
export const UNSAVED_STATE_KEY = 'gymprint.workout.unsaved';

/** Nach dem nächsten gezeichneten Bild (ohne `requestAnimationFrame` sofort im nächsten Durchlauf). */
function afterPaint(window: Window | null, run: () => void): void {
  if (window?.requestAnimationFrame) window.requestAnimationFrame(() => setTimeout(run));
  else setTimeout(run);
}

/** Tablet-Ansicht in drei Spalten (Artboard `TabletTraining`); darunter und auf dem Desktop eine Spalte. */
const COLUMNS_QUERY = '(min-width: 900px) and (max-width: 1199.98px)';

interface Band {
  /** Satz für „Rückgängig“; ohne (Ergebnis eines AMRAP bzw. EMOM) gibt es kein Rückgängig. */
  readonly setId?: string;
  readonly text: string;
  /** Der Satz ist eine neue Bestleistung (FA-RES-04): „Neue Bestleistung · Schwerstes Gewicht: 102,5 kg × 5“. */
  readonly record?: string;
}

/**
 * Das laufende Training (Artboards `Training`, `TabletTraining`, `TrainingDesktop`; docs/04 §5.7). Der Stand lebt in
 * einem Signal und geht bei jeder Änderung sofort über `WorkoutService.save` in IndexedDB und die Warteschlange.
 * „Satz abschließen“ übernimmt die vorbelegten Werte mit genau einem Tippen (FA-LOG-01); das Bestätigungsband steht
 * im selben Durchlauf (unter 100 ms), Speichern läuft danach.
 */
@Component({
  selector: 'gp-training',
  imports: [
    ActiveSet,
    Button,
    GroupBar,
    Icon,
    NgTemplateOutlet,
    RestTimer,
    RoundPanel,
    TranslatePipe,
    VoiceIndicator,
    VoiceRow,
  ],
  templateUrl: './training.html',
  styleUrl: './training.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '[class.columns]': 'columns()', '[class.resting]': 'resting() && !columns()' },
})
export class Training {
  private readonly workouts = inject(WorkoutService);
  private readonly library = inject(ExerciseLibraryService);
  private readonly sheets = inject(SheetService);
  private readonly translate = inject(TranslateService);
  protected readonly format = inject(FormatService);
  private readonly device = inject(DeviceSettingsService);
  private readonly setText = inject(SetText);
  private readonly language = inject(PreferencesService).language;
  private readonly clock = inject(LOCAL_NOW);
  private readonly document = inject(DOCUMENT);
  private readonly window = this.document.defaultView;
  private readonly signal = inject(RestSignalService);
  protected readonly notifications = inject(RestNotificationService);
  protected readonly inputs = inject(ValueInputs);
  private readonly history = inject(WorkoutHistory);
  private readonly recordText = inject(RecordText);
  private readonly settings = inject(SettingsService);
  /** Anstrengung und Notiz je Satz (FA-LOG-04), standardmäßig aus. */
  protected readonly logEffort = this.settings.logEffort;
  protected readonly logNote = this.settings.logNote;

  readonly workout = input.required<ActiveWorkout>();
  /**
   * Das Training läuft auf einem anderen Gerät (#72, FA-WORK-11): nur anzeigen, nichts erfassen und nichts speichern;
   * statt der Hauptaktion steht „Hier fortsetzen“.
   */
  readonly readOnly = input(false);
  /** „Beenden“ bzw. „Training beenden“: Die Seite fragt nach und speichert (#66 bringt das Sheet). */
  readonly finish = output<WorkoutState>();
  /** „Hier fortsetzen“: Die Seite übernimmt das Training auf dieses Gerät. */
  readonly takeOver = output<void>();

  protected readonly offline = inject(ConnectivityService).offline;
  protected readonly pending = inject(LocalStore).pendingChanges;

  protected readonly state = signal<WorkoutState>({ exercises: [], currentIndex: 0 });
  protected readonly band = signal<Band | null>(null);
  protected readonly now = signal(this.clock().getTime());
  protected readonly columns = signal(false);
  /** Beschreibung der aktuellen Übung für die rechte Spalte auf dem Tablet. */
  protected readonly description = signal<string | null>(null);

  protected readonly phase = computed(() => phaseOf(this.state()));
  /** Sprachbefehle (#73): Mikrofonfläche nur mit eingeschalteten Sprachbefehlen und auf dem Gerät des Trainings. */
  protected readonly voiceShown = computed(() => this.device.voiceEnabled() && !this.readOnly());
  protected readonly voiceActive = computed(() => !this.readOnly() && this.phase() !== 'finished');
  protected readonly voiceNames = computed(
    () => this.state().exercises.map((exercise) => exercise.exerciseName),
    { equal: (a, b) => a.length === b.length && a.every((name, i) => name === b[i]) },
  );
  protected readonly active = computed(() => (this.readOnly() ? null : activeSet(this.state())));
  protected readonly current = computed(
    () => this.state().exercises[this.state().currentIndex] ?? null,
  );
  protected readonly progress = computed(() => progressOf(this.state()));
  protected readonly percent = computed(() => {
    const { done, total } = this.progress();
    return total === 0 ? 0 : Math.round((done / total) * 100);
  });
  protected readonly elapsed = computed(() =>
    this.format.clock((this.now() - Date.parse(this.workout().startedAt)) / 1000),
  );
  /** Restzeit der Pause in Millisekunden; 0 ohne Pause. */
  protected readonly restLeft = computed(() => restRemaining(this.state(), this.now()));
  protected readonly resting = computed(() => this.restLeft() > 0);
  /** Der nächste Satz, schon vorbereitet („Satz 4 · 62,5 kg × 8“). */
  protected readonly nextSet = computed(() => {
    const active = this.active();
    const exercise = active ? this.state().exercises[active.exerciseIndex] : undefined;
    if (!active || !exercise) return null;
    return this.loggedText(
      { number: active.number, side: active.side, warmup: active.setType === 'warmup' },
      active.values,
      exercise,
    );
  });
  /**
   * Die Pausenanzeige erscheint erst nach dem Bild mit dem Bestätigungsband, damit der Satzabschluss unter 100 ms
   * sichtbar bleibt (Abnahmekriterium 18).
   */
  protected readonly restReady = signal(true);
  /** Laufender Timer (Halten, Intervall, Ausdauer, #69); läuft er nicht pausiert, tickt die Anzeige schneller. */
  protected readonly timer = computed(() => this.state().timer);
  protected readonly timerRunning = computed(() => {
    const timer = this.timer();
    return !!timer && !isPaused(timer);
  });
  /** Der aktive Satz hat einen Timer (Start statt „Satz abschließen“). */
  protected readonly timed = computed(() => {
    const exercise = this.current();
    return !!this.active() && !!exercise && isTimed(exercise.trackingType);
  });
  /** Timer der aktuellen Übung; läuft er bei einer anderen Übung, bleibt hier nur das Erfassen ohne Timer. */
  protected readonly currentTimer = computed(() => {
    const timer = this.timer();
    return timer && timer.exerciseId === this.current()?.id ? timer : undefined;
  });
  /** Live-Bereich nur für Start und Ende der Pause und für Phasenwechsel (docs/04 §8), nicht für den Countdown. */
  protected readonly restStatus = signal('');
  /** Frage nach Benachrichtigungen beim ersten Training, während einer Pause (#66). */
  protected readonly askNotifications = computed(
    () => this.resting() && this.notifications.shouldAsk(),
  );
  /** Bisherige Bestwerte aus der lokalen Historie, geladen beim Übernehmen eines Trainings (#67). */
  private readonly bests = signal<Map<string, Bests> | null>(null);
  /**
   * Sätze dieses Trainings, die eine neue Bestleistung sind, nach denselben Regeln wie im Ergebnis und auf dem Server
   * (`metrics.ts`): je Übung und Art der beste Satz, wenn er den bisherigen Bestwert übertrifft.
   */
  protected readonly recordSets = computed(() => {
    const bests = this.bests();
    const result = new Map<string, PersonalRecord>();
    if (!bests) return result;
    for (const record of personalRecords(metricsOf(this.state().exercises), bests))
      if (!result.has(record.setId)) result.set(record.setId, record);
    return result;
  });
  // --- Gruppen (#70) ---

  /** Gruppe der aktuellen Übung (Supersatz, Zirkel, AMRAP, EMOM); `null` ohne. */
  protected readonly group = computed(() => groupRange(this.state(), this.state().currentIndex));
  /** AMRAP bzw. EMOM der aktuellen Übung, solange es nicht abgeschlossen ist. */
  protected readonly roundGroup = computed(() => {
    const group = this.group();
    const exercise = this.current();
    return group && isRoundFormat(group.type) && !exercise?.groupDone ? group : null;
  });
  /** Stand der Uhr, wenn sie für die aktuelle Gruppe läuft. */
  protected readonly position = computed<RoundPosition | null>(() => {
    const group = this.roundGroup();
    const position = roundPosition(this.state(), this.now());
    return group && position?.group.groupId === group.groupId ? position : null;
  });
  /** Die Uhr läuft (nicht abgelaufen); dann tickt die Anzeige schneller. */
  protected readonly clockRunning = computed(() => {
    const position = roundPosition(this.state(), this.now());
    return !!position && !position.ended;
  });
  /** Hauptaktion bei AMRAP und EMOM. */
  protected readonly roundAction = computed<'start' | 'round' | 'minute' | 'save' | 'wait' | null>(
    () => {
      const group = this.roundGroup();
      if (!group || this.readOnly()) return null;
      const position = this.position();
      if (!position) return this.state().roundClock || this.timer() ? 'wait' : 'start';
      if (position.ended) return group.type === 'amrap' ? 'save' : 'wait';
      if (group.type === 'amrap') return 'round';
      return minuteLogged(this.state(), position) ? 'wait' : 'minute';
    },
  );
  protected readonly groupTitle = computed(() => {
    const group = this.group();
    if (!group) return '';
    const name = this.t(`plans.group.type.${group.type}`);
    switch (group.type) {
      case 'amrap':
        return this.t('workout.group.amrapTitle', {
          type: name,
          time: this.format.clock(group.params.timeCapSeconds ?? 0),
        });
      case 'emom': {
        const position = this.position();
        return position
          ? this.t('workout.group.minuteTitle', {
              type: name,
              minute: position.minute,
              minutes: group.params.minutes ?? 0,
            })
          : this.t('workout.group.emomTitle', { type: name, minutes: group.params.minutes ?? 0 });
      }
      default:
        return this.t('workout.group.roundTitle', {
          type: name,
          round: groupRound(this.state(), group),
          rounds: Math.max(
            ...this.state().exercises.slice(group.start, group.end).map(plannedCount),
          ),
        });
    }
  });
  protected readonly groupMembers = computed<GroupMember[]>(() => {
    const group = this.group();
    if (!group) return [];
    const state = this.state();
    const position = this.position();
    const minute = position && group.type === 'emom' ? minuteTask(state, position).index : -1;
    const members: GroupMember[] = [];
    for (let index = group.start; index < group.end; index++) {
      const exercise = state.exercises[index]!;
      members.push({
        index,
        name: exercise.exerciseName,
        progress:
          group.type === 'amrap'
            ? String(doneCount(exercise))
            : `${doneCount(exercise)}/${plannedCount(exercise)}`,
        current: minute >= 0 ? index === minute : index === state.currentIndex,
        done: isExerciseDone(exercise),
      });
    }
    return members;
  });
  /** Inhalt der AMRAP- bzw. EMOM-Anzeige. */
  protected readonly roundView = computed(() => {
    const group = this.roundGroup();
    if (!group) return null;
    const state = this.state();
    const position = this.position();
    const members = state.exercises.slice(group.start, group.end);
    const tasks: RoundTask[] = members.map((exercise) => ({
      name: exercise.exerciseName,
      values: this.describe(exercise.targets[0], exercise),
    }));
    if (group.type === 'amrap') {
      const rounds = completedRounds(state, group);
      if (!position)
        return {
          status: this.t('workout.round.amrapReady', {
            time: this.format.clock(group.params.timeCapSeconds ?? 0),
          }),
          clock: null,
          headline: null,
          tasks,
          partial: [] as PartialInput[],
          reps: null,
        };
      if (position.ended)
        return {
          status: this.t('workout.round.timeUp'),
          clock: null,
          headline: this.t('workout.round.roundsDone', { count: rounds }),
          tasks: [] as RoundTask[],
          partial: partialMembers(state, group).map((index) => {
            const exercise = state.exercises[index]!;
            return {
              exerciseId: exercise.id,
              name: exercise.exerciseName,
              reps: position.clock.partialReps?.[exercise.id] ?? 0,
            };
          }),
          reps: null,
        };
      return {
        status: this.t('workout.round.amrapRunning', { round: rounds + 1 }),
        clock: Math.ceil(position.remainingMs / 1000),
        headline: this.t('workout.round.roundsDone', { count: rounds }),
        tasks,
        partial: [] as PartialInput[],
        reps: null,
      };
    }
    // EMOM
    if (!position)
      return {
        status: this.t('workout.round.emomReady', { minutes: group.params.minutes ?? 0 }),
        clock: null,
        headline: null,
        tasks,
        partial: [] as PartialInput[],
        reps: null,
      };
    const active = minuteActive(state, this.now());
    const task = minuteTask(state, position);
    const exercise = state.exercises[task.index]!;
    const values = active?.values ?? exercise.targets[task.targetIndex];
    return {
      status: active
        ? this.t('workout.round.minuteTask', { values: this.describe(values, exercise) })
        : this.t('workout.round.minuteRest'),
      clock: Math.ceil(position.minuteRemainingMs / 1000),
      headline: exercise.exerciseName,
      tasks: [] as RoundTask[],
      partial: [] as PartialInput[],
      reps:
        active && valueFields(exercise.trackingType).includes('reps')
          ? (active.values.reps ?? 0)
          : null,
    };
  });

  protected readonly syncState = computed(() =>
    this.offline() ? 'offline' : this.pending() > 0 ? 'pending' : 'synced',
  );

  private workoutId: string | null = null;
  private writes = 0;
  /** Zuletzt gespeicherter bzw. übernommener Stand als JSON, um eigene Echos zu erkennen. */
  private lastStored = '';
  private bandTimer: ReturnType<typeof setTimeout> | undefined;
  private restTimer: ReturnType<typeof setTimeout> | undefined;
  /** Pause, deren Ende schon gemeldet wurde (Endzeitpunkt), damit Neuladen nicht erneut vibriert. */
  private scheduledRest: string | null = null;
  /** Zuletzt gesehene Phase des Timers (Satz und Phase), um Wechsel zu erkennen. */
  private timerPhase: { setId: string; index: number } | null = null;
  /** Schon angekündigter Wechsel (Satz und Phase), damit die Ankündigung nur einmal kommt. */
  private timerWarned: string | null = null;
  /** Ausdauer: Ziel erreicht schon gemeldet (Satz). */
  private goalReached: string | null = null;
  /** Zuletzt gesehene Minute der Uhr (EMOM) bzw. ihr Ende, um Wechsel zu erkennen (#70). */
  private clockSeen: { startedAt: string; minute: number; ended: boolean } | null = null;

  constructor() {
    // Stand übernehmen: beim ersten Mal und wenn ein anderes Gerät ihn geändert hat, nie über eigene offene Schreibvorgänge
    effect(() => {
      const workout = this.workout();
      untracked(() => this.adopt(workout));
    });
    effect(() => {
      const exercise = this.current();
      const language = this.language();
      if (!this.columns() || !exercise) return;
      untracked(() => void this.loadDescription(exercise.exerciseId, language));
    });

    // Übernimmt ein anderes Gerät (#72), endet hier die Pausen-Benachrichtigung; das Band gehört zu einer Eingabe hier
    effect(() => {
      if (!this.readOnly()) return;
      untracked(() => {
        this.hideBand();
        void this.notifications.closeRest();
      });
    });

    // Ende der Pause zum Endzeitpunkt melden; eine schon abgelaufene (Neuladen, anderes Gerät) still übernehmen
    effect(() => {
      const rest = this.state().rest;
      untracked(() => this.scheduleRestEnd(rest?.endsAt ?? null));
    });

    // Berechnet wird immer aus der Uhr; der Takt sorgt nur für das Neuzeichnen
    const onTick = () => {
      this.now.set(this.clock().getTime());
      this.checkTimer();
    };
    const tick = setInterval(onTick, 1000);
    let fastTick: ReturnType<typeof setInterval> | undefined;
    effect(() => {
      const fast = this.resting() || this.timerRunning() || this.clockRunning();
      untracked(() => {
        clearInterval(fastTick);
        fastTick = fast ? setInterval(onTick, REST_TICK_MS) : undefined;
      });
    });
    // Neuer oder übernommener Stand: verpasste Phasen und ein abgelaufener Timer still nachholen
    effect(() => {
      this.timer();
      void this.state().roundClock;
      untracked(() => this.checkTimer());
    });
    const onVisibility = () => {
      onTick();
      void this.updateNotification();
    };
    this.document.addEventListener('visibilitychange', onVisibility);
    // Neuladen oder Schließen direkt nach einer Eingabe: Was noch nicht geschrieben ist, geht nicht verloren
    const onPageHide = () => this.stashUnsaved();
    this.window?.addEventListener('pagehide', onPageHide);
    const media = this.window?.matchMedia?.(COLUMNS_QUERY);
    const onMedia = () => this.columns.set(!!media?.matches);
    onMedia();
    media?.addEventListener('change', onMedia);

    const wakeLock = inject(WakeLockService);
    wakeLock.acquire();

    const unregister = inject(ShortcutService).register({
      title: 'workout.shortcuts.title',
      shortcuts: [
        {
          keys: 'Enter',
          description: 'workout.shortcuts.complete',
          notOnControls: true,
          run: () => this.primary(),
        },
        {
          keys: ' ',
          description: 'workout.shortcuts.complete',
          notOnControls: true,
          run: () => this.primary(),
        },
        {
          keys: 'ArrowLeft',
          description: 'workout.shortcuts.weightDown',
          run: () => this.step('weightKg', -1),
        },
        {
          keys: 'ArrowRight',
          description: 'workout.shortcuts.weightUp',
          run: () => this.step('weightKg', 1),
        },
        {
          keys: 'ArrowUp',
          description: 'workout.shortcuts.repsUp',
          run: () => this.step('reps', 1),
        },
        {
          keys: 'ArrowDown',
          description: 'workout.shortcuts.repsDown',
          run: () => this.step('reps', -1),
        },
        { keys: 'n', description: 'workout.shortcuts.next', run: () => this.move(1) },
        { keys: 'p', description: 'workout.shortcuts.skipRest', run: () => this.skipRest() },
        { keys: 'u', description: 'workout.shortcuts.undo', run: () => this.undo() },
        { keys: 'Ctrl+z', description: 'workout.shortcuts.undo', run: () => this.undo() },
      ],
    });

    inject(DestroyRef).onDestroy(() => {
      clearInterval(tick);
      clearInterval(fastTick);
      clearTimeout(this.bandTimer);
      clearTimeout(this.restTimer);
      this.document.removeEventListener('visibilitychange', onVisibility);
      this.window?.removeEventListener('pagehide', onPageHide);
      void this.notifications.closeRest();
      media?.removeEventListener('change', onMedia);
      wakeLock.release();
      unregister();
    });
  }

  // --- Anzeige ---

  protected describe(values: SetValues | undefined, exercise: WorkoutExercise): string {
    return this.setText.describe(values, exercise.trackingType);
  }

  protected done(exercise: WorkoutExercise): boolean {
    return isExerciseDone(exercise);
  }

  /** Geplante Sätze, wie die Person sie zählt (einseitig Paare). */
  protected total(exercise: WorkoutExercise): number {
    return plannedCount(exercise);
  }

  /** Fertige Sätze (einseitig erst mit beiden Seiten, ohne Aufwärmsätze). */
  protected doneSets(exercise: WorkoutExercise): number {
    return doneCount(exercise);
  }

  /** Geplante Sätze nach dem aktiven (gedämpft, „offen“); einseitig je Paar mit den Werten der linken Seite. */
  protected upcoming(exercise: WorkoutExercise): { number: number; text: string }[] {
    const work = workSets(exercise).length;
    // Ein Aufwärmsatz verbraucht keinen Zielsatz: Der nächste Arbeitssatz steht dann noch aus
    const warmup = this.active()?.setType === 'warmup';
    if (!isSided(exercise)) {
      const from = warmup ? work : work + 1;
      return exercise.targets.slice(from).map((target, offset) => ({
        number: from + offset + 1,
        text: this.describe(target, exercise),
      }));
    }
    // Paare ab dem nächsten nach dem aktiven
    const firstOpen = warmup ? work + (work % 2) : work + (work % 2 === 0 ? 2 : 1);
    const result: { number: number; text: string }[] = [];
    for (let index = firstOpen; index < exercise.targets.length; index += 2)
      result.push({
        number: index / 2 + 1,
        text: this.t('workout.set.perSide', {
          values: this.describe(exercise.targets[index], exercise),
        }),
      });
    return result;
  }

  /** Beschriftungen der erfassten Sätze: „Satz 2“, „Satz 2 · Links“, „Aufwärmen“. */
  protected labels(exercise: WorkoutExercise): SetLabel[] {
    return setLabels(exercise);
  }

  protected labelText(label: SetLabel | undefined): string {
    if (!label) return '';
    // AMRAP und EMOM (#70): „Runde 3“, „Angefangene Runde“, „Minute 4“
    if (label.minute !== undefined)
      return this.t('workout.round.minuteLabel', { minute: label.minute });
    if (label.round !== undefined)
      return label.partial
        ? this.t('workout.round.partialLabel')
        : this.t('workout.round.roundLabel', { round: label.round });
    const name = label.warmup
      ? this.t('workout.setType.warmup')
      : this.t('workout.set.number', { number: label.number });
    return label.side ? `${name} · ${this.t('workout.side.' + label.side)}` : name;
  }

  /** „Satz 3 erfasst · 62,5 kg × 9“, „Satz 1 · Links erfasst …“, „Aufwärmsatz erfasst …“. */
  private loggedText(label: SetLabel, values: SetValues, exercise: WorkoutExercise): string {
    return this.t(label.warmup ? 'workout.band.loggedWarmup' : 'workout.band.logged', {
      number: label.side
        ? `${label.number} · ${this.t('workout.side.' + label.side)}`
        : label.number,
      values: this.describe(values, exercise),
    });
  }

  /** Titel des aktiven Satzes: „Satz 2 von 3“, einseitig mit Seite, beim Aufwärmen „Aufwärmsatz“. */
  protected activeTitle(exercise: WorkoutExercise): string {
    const active = this.active();
    if (!active) return '';
    const title =
      active.setType === 'warmup'
        ? this.t('workout.set.warmupTitle')
        : this.t('workout.set.ofTotal', { number: active.number, total: this.total(exercise) });
    return active.side ? `${title} · ${this.t('workout.side.' + active.side)}` : title;
  }

  /** Einseitig links: „Seite abschließen“ wechselt zur rechten Seite (FA-TYPE-07). */
  protected completeLabel(): string {
    return this.active()?.side === 'left' ? 'workout.completeSide' : 'workout.complete';
  }

  /** Name der Erfassungsart für den Knopf zum Wechseln (FA-TYPE-03). */
  protected typeName(exercise: WorkoutExercise): string {
    const name = this.t(`exercises.value.trackingType.${exercise.trackingType}`);
    return isSided(exercise) ? `${name} · ${this.t('workout.type.perSide')}` : name;
  }

  // --- Aktionen ---

  /** Enter und Leertaste: Satz abschließen bzw. am Ende das Training beenden; mit Timer Start bzw. Stopp. */
  protected primary(): void {
    if (this.readOnly()) return;
    const round = this.roundAction();
    if (this.phase() === 'finished') this.end();
    else if (round === 'start') this.startRound();
    else if (round === 'round') this.completeRound();
    else if (round === 'minute') this.completeMinute();
    else if (round === 'save') this.saveRound();
    else if (round === 'wait') return;
    else if (!this.active()) this.toOpen();
    else if (this.currentTimer()) this.stopSetTimer();
    else if (this.timed() && !this.timer()) this.startSetTimer();
    else this.complete();
  }

  /** Aufgeklappt ist eine erledigte Übung: zur nächsten offenen wechseln. */
  protected toOpen(): void {
    this.select(nextOpen(this.state(), this.state().currentIndex));
  }

  /** „Satz abschließen“ (FA-LOG-01): ein Tippen, sofort sichtbar bestätigt, danach gespeichert. */
  protected complete(): void {
    this.restReady.set(false);
    afterPaint(this.window, () => {
      this.restReady.set(true);
      // Audio erst nach dem Bild wecken (kostet beim ersten Mal spürbar Zeit); die Bedienung gilt dann noch
      this.signal.prime();
    });
    const result = completeSet(this.state(), crypto.randomUUID(), this.clock().toISOString());
    if (!result) return;
    this.state.set(result.state);
    this.now.set(this.clock().getTime());
    if (result.restSeconds > 0)
      this.restStatus.set(
        this.translate.instant('workout.rest.started', {
          duration: this.format.duration(result.restSeconds),
        }) as string,
      );
    const exercise = result.state.exercises[result.exerciseIndex]!;
    const record = this.recordSets().get(result.set.id);
    this.showBand({
      setId: result.set.id,
      text: this.loggedText(
        { number: result.number, side: result.set.side, warmup: result.set.setType === 'warmup' },
        result.set,
        exercise,
      ),
      record: record
        ? (this.translate.instant('workout.record.band', {
            text: this.recordText.describe(record),
          }) as string)
        : undefined,
    });
    // Kurz bei jedem Satz, doppelt beim Wechsel zur nächsten Übung (FA-WORK-06, FA-WORK-07, abschaltbar)
    this.device.vibrate(result.advanced ? [40, 60, 40] : 40);
    this.persist();
  }

  protected change(change: ValueChange): void {
    this.apply(adjust(this.state(), change.field, change.value));
  }

  // --- Timer von Halten, Intervall und Ausdauer (#69) ---

  /** „Start“: Der Timer läuft ab jetzt; eine laufende Pause endet. */
  protected startSetTimer(): void {
    const now = this.clock();
    const next = startTimer(this.state(), crypto.randomUUID(), now.toISOString());
    if (next === this.state()) return;
    // Im Rahmen des Tippens: iOS spielt Web Audio sonst nicht ab
    this.signal.prime();
    this.hideBand();
    this.timerPhase = null;
    this.state.set(next);
    this.now.set(now.getTime());
    this.signal.timerStarted();
    this.restStatus.set(this.t('workout.timer.started'));
    this.persist();
  }

  /** „Stopp“ bzw. „Beenden“: erfasst den Satz mit der gemessenen Zeit. */
  protected stopSetTimer(): void {
    this.finishTimer(this.clock().getTime(), false);
  }

  /** „Pause“ bzw. „Weiter“ im Intervall und bei Ausdauer. */
  protected togglePause(): void {
    const timer = this.timer();
    if (!timer) return;
    const at = this.clock().toISOString();
    const paused = isPaused(timer);
    this.state.set(paused ? resumeTimer(this.state(), at) : pauseTimer(this.state(), at));
    this.now.set(this.clock().getTime());
    this.restStatus.set(this.t(paused ? 'workout.timer.resumed' : 'workout.timer.pausedStatus'));
    this.persist();
  }

  /** Halten: Countdown oder Stoppuhr für diese Übung (FA-TYPE-06). */
  protected setMode(mode: TimerMode): void {
    this.apply(setTimerMode(this.state(), this.state().currentIndex, mode));
  }

  /** Intervall: Pausenphase im Training ändern (#71); wird beim Abschluss als Übungseinstellung gespeichert. */
  protected intervalRest(seconds: number): void {
    this.apply(adjustIntervalRest(this.state(), seconds));
  }

  // --- Geräteeinstellungen (#71, FA-SET-EX-02) ---

  /** Einträge, die im Training geändert wurden („geändert“). */
  protected equipmentChanged(exercise: WorkoutExercise): Set<string> {
    return changedEntries(exercise.equipmentSettingsAtStart, exercise.equipmentSettings);
  }

  protected equipmentLabel(exercise: WorkoutExercise): string {
    const entries = exercise.equipmentSettings ?? [];
    return entries.length > 0
      ? this.t('workout.equipment.label', { settings: equipmentText(entries) })
      : this.t('workout.equipment.add');
  }

  /** Sheet „Geräteeinstellungen“: gilt sofort, gespeichert wird beim Abschluss (FA-SET-EX-03). */
  protected async editEquipment(exercise: WorkoutExercise): Promise<void> {
    const entries = await this.sheets.open<EquipmentEntry[], EquipmentSheetData>(EquipmentSheet, {
      label: this.t('exercises.equipment.title'),
      data: {
        name: exercise.exerciseName,
        entries: exercise.equipmentSettings ?? [],
        base: exercise.equipmentSettingsAtStart ?? [],
      },
    }).result;
    if (!entries) return;
    this.apply(changeEquipmentSettings(this.state(), exercise.exerciseId, entries));
    this.restStatus.set(this.t('workout.equipment.saved'));
  }

  /** Intervall: Intensität der laufenden Phase; Arbeit gilt als Wert des Satzes, Pause als Parameter. */
  protected phaseIntensity(change: PhaseIntensityChange): void {
    this.apply(
      change.phase === 'work'
        ? adjust(this.state(), 'intensityValue', change.value)
        : adjustRestIntensity(this.state(), change.value),
    );
  }

  /** Timer der Übung für den aktiven Satz. */
  protected timerOf(exercise: WorkoutExercise): SetTimer | undefined {
    const timer = this.timer();
    return timer?.exerciseId === exercise.id ? timer : undefined;
  }

  /**
   * Prüft den laufenden Timer bei jedem Takt: Ankündigung 3 Sekunden vor dem Wechsel bzw. Ende, Phasenwechsel mit Ton,
   * Vibration und Text, Ende von selbst. Alles aus Zeitstempeln; was länger als `TIMER_CATCH_UP_MS` zurückliegt, wird
   * still nachgeholt (FA-LOG-06, docs/02 §4.3a).
   */
  private checkTimer(): void {
    // Timer und Uhr schließt das Gerät ab, auf dem das Training läuft (#72)
    if (this.readOnly()) return;
    this.checkRoundClock(this.clock().getTime());
    const state = this.state();
    const timer = state.timer;
    if (!timer || isPaused(timer)) return;
    const exercise = state.exercises[timerExerciseIndex(state)];
    if (!exercise) return;
    const now = this.clock().getTime();
    const due = timerDueAt(timer);
    if (due !== null && now >= due) {
      this.finishTimer(due, now - due > TIMER_CATCH_UP_MS);
      return;
    }
    if (due !== null && due - now <= TIMER_WARNING_MS)
      this.warnOnce(`${timer.setId}:end`, due - now);
    const elapsed = timerElapsed(timer, now);
    if (timer.interval) {
      const position = intervalPosition(timer.interval, elapsed);
      const seen = this.timerPhase;
      this.timerPhase = { setId: timer.setId, index: position.phaseIndex };
      if (seen?.setId === timer.setId && seen.index !== position.phaseIndex) {
        const since = position.phaseMs - position.phaseRemainingMs;
        const phase = position.phase === 'rest' ? 'rest' : 'work';
        if (since <= TIMER_CATCH_UP_MS) this.signal.phaseChanged(phase);
        this.restStatus.set(
          this.t('workout.timer.phaseStatus', {
            phase: this.t(`workout.timer.phase.${phase}`),
            round: position.round,
            rounds: timer.interval.rounds,
          }),
        );
      }
      // Ankündigung vor dem Wechsel; vor dem Ende übernimmt das die Prüfung oben
      if (position.totalRemainingMs > position.phaseRemainingMs)
        this.warnOnce(`${timer.setId}:${position.phaseIndex}`, position.phaseRemainingMs);
    } else if (
      exercise.trackingType === 'endurance' &&
      timer.targetSeconds &&
      elapsed >= timer.targetSeconds * 1000 &&
      this.goalReached !== timer.setId
    ) {
      this.goalReached = timer.setId;
      if (elapsed - timer.targetSeconds * 1000 <= TIMER_CATCH_UP_MS) this.signal.timerEnded();
      this.restStatus.set(this.t('workout.timer.goalReached'));
    }
  }

  /** Einmal je Wechsel, und nur, wenn die Ankündigung noch rechtzeitig kommt (nicht nachgeholt). */
  private warnOnce(key: string, remainingMs: number): void {
    if (this.timerWarned === key || remainingMs <= TIMER_WARNING_MS - 1000) return;
    this.timerWarned = key;
    this.signal.phaseWarning();
  }

  /** Schließt den Satz des Timers zum Zeitpunkt `at` ab; `silent` beim Nachholen (kein Ton, keine Vibration). */
  private finishTimer(at: number, silent: boolean): void {
    const state = this.state();
    const timer = state.timer;
    if (!timer) return;
    const result = stopTimer(state, new Date(at).toISOString());
    this.timerPhase = null;
    if (!result) {
      // Nichts erreicht (keine Sekunde bzw. keine Runde): Der Timer wird nur verworfen
      this.apply(cancelTimer(state, this.clock().toISOString()));
      this.restStatus.set(this.t('workout.timer.discarded'));
      return;
    }
    this.restReady.set(false);
    afterPaint(this.window, () => this.restReady.set(true));
    this.state.set(result.state);
    this.now.set(this.clock().getTime());
    const exercise = result.state.exercises[result.exerciseIndex]!;
    const record = this.recordSets().get(result.set.id);
    const text = this.loggedText(
      { number: result.number, side: result.set.side, warmup: result.set.setType === 'warmup' },
      result.set,
      exercise,
    );
    this.showBand({
      setId: result.set.id,
      text,
      record: record
        ? this.t('workout.record.band', { text: this.recordText.describe(record) })
        : undefined,
    });
    this.restStatus.set(text);
    if (!silent) {
      if (timerDueAt(timer) !== null && at === timerDueAt(timer)) this.signal.timerEnded();
      else this.device.vibrate(result.advanced ? [40, 60, 40] : 40);
    }
    this.persist();
  }

  /** Satzart, Anstrengung oder Notiz des aktiven Satzes (FA-LOG-04, FA-LOG-05). */
  protected mark(mark: SetMark): void {
    this.apply(markSet(this.state(), mark));
  }

  /**
   * Erfassungsart dieser Übung für dieses Training wechseln (FA-TYPE-03) mit dem Sheet aus #60, nur unter den für die
   * Übung erlaubten Arten; die dauerhafte Übernahme folgt mit #71.
   */
  protected async changeType(index: number): Promise<void> {
    const exercise = this.state().exercises[index];
    if (!exercise) return;
    const found = await this.library.find(exercise.exerciseId);
    const types = [
      ...new Set<TrackingType>(
        [found?.defaultTrackingType, ...(found?.trackingTypes ?? []), exercise.trackingType].filter(
          (type): type is TrackingType => isTrackingType(type),
        ),
      ),
    ];
    const choice = await this.sheets.open<TrackingTypeChoice, TrackingTypeSheetData>(
      TrackingTypeSheet,
      {
        label: this.t('plans.config.typeSheet.title'),
        data: {
          name: exercise.exerciseName,
          types,
          current: exercise.trackingType,
          unilateral: isSided(exercise),
          note: 'workout.type.note',
        },
      },
    ).result;
    if (!choice) return;
    const current = this.state().exercises[index];
    if (current?.id !== exercise.id) return;
    this.hideBand();
    const before = this.state();
    const next = changeExerciseType(
      before,
      index,
      choice.type,
      choice.unilateral,
      crypto.randomUUID(),
    );
    this.apply(next);
    // Ein angefangener einseitiger Satz bleibt in der bisherigen Art, die neue gilt ab dem nächsten
    const afterSide =
      next.exercises.length > before.exercises.length && next.currentIndex === index;
    this.restStatus.set(
      this.t(afterSide ? 'workout.type.changedAfterSide' : 'workout.type.changed', {
        type: this.t(`exercises.value.trackingType.${choice.type}`),
      }),
    );
  }

  /** „Überspringen“ bzw. Taste P (FA-WORK-04). */
  protected skipRest(): void {
    if (!this.resting()) return;
    this.restStatus.set(this.translate.instant('workout.rest.skipped') as string);
    this.state.set(skipRest(this.state(), this.clock().toISOString()));
    this.persist();
  }

  /** „+30 s“ (FA-WORK-04). */
  protected extendRest(): void {
    this.state.set(extendRest(this.state(), this.clock().toISOString()));
    this.now.set(this.clock().getTime());
    this.persist();
  }

  protected async allowNotifications(): Promise<void> {
    await this.notifications.request();
  }

  /** Rückgängig im Bestätigungsband (FA-LOG-03). */
  protected undo(): void {
    const band = this.band();
    if (!band?.setId) return;
    this.hideBand();
    this.apply(undoSet(this.state(), band.setId));
  }

  protected select(index: number): void {
    this.apply(selectExercise(this.state(), index));
  }

  /** Erfassten Satz korrigieren oder löschen (FA-LOG-03), auch Satzart, Anstrengung und Notiz. */
  protected async edit(exercise: WorkoutExercise, set: LoggedSet, label: string): Promise<void> {
    const result = await this.sheets.open<SetEditResult, SetEditSheetData>(SetEditSheet, {
      label: this.t('workout.edit.title', { label }),
      data: {
        exercise,
        label,
        values: pickValues(set),
        intensityUnit: set.intensityUnit,
        mark: { ...markOf(set), setType: set.setType },
        showEffort: this.logEffort() || set.effort !== undefined,
        showNote: this.logNote() || set.note !== undefined,
      },
    }).result;
    if (!result) return;
    if (this.band()?.setId === set.id) this.hideBand();
    this.apply(
      result.action === 'delete'
        ? deleteSet(this.state(), set.id)
        : correctSet(this.state(), set.id, result.values, result.mark),
    );
  }

  /**
   * „Beenden“ in der Kopfzeile: Ein laufender Timer geht als erfasster Satz in den Stand zum Speichern (die gemessene
   * Zeit geht nicht verloren). Hier läuft er weiter, bis das Training wirklich endet: Wer im Beenden-Dialog
   * „Weiter trainieren“ wählt, läuft bzw. hält weiter.
   */
  protected end(): void {
    // Laufender Timer und AMRAP- bzw. EMOM-Uhr enden im Stand zum Speichern (erfasste Zeit, Runden und Minuten
    // bleiben); hier laufen sie weiter, bis das Training wirklich endet („Weiter trainieren“ setzt sie fort)
    const at = this.clock().toISOString();
    let state = this.state();
    if (state.timer) state = stopTimer(state, at)?.state ?? cancelTimer(state, at);
    if (state.roundClock) {
      const result = finishRoundFormat(endRoundClock(state, at), at);
      if (result) state = result.state;
    }
    this.finish.emit(state);
  }

  // --- Überspringen, Ersetzen, Hinzufügen (#72, FA-WORK-13) ---

  protected skippable(exercise: WorkoutExercise): boolean {
    return !this.readOnly() && canSkip(exercise);
  }

  protected replaceable(exercise: WorkoutExercise): boolean {
    return !this.readOnly() && canReplace(this.state(), exercise);
  }

  /** Kennzeichen im Akkordeon und in der Liste: „Übersprungen · Gerät belegt“, „nur heute ersetzt“, „hinzugefügt“. */
  protected statusText(exercise: WorkoutExercise): string | null {
    if (exercise.skipped)
      return `${this.t('workout.exercise.skipped')} · ${this.t('workout.skip.reason.' + exercise.skipped.reason)}`;
    if (exercise.replacedFrom) return this.t('workout.exercise.replacedToday');
    return exercise.added ? this.t('workout.exercise.added') : null;
  }

  /** Sheet `TrainingUeberspringen`: Grund (Pflicht), Notiz (freiwillig); danach die nächste offene Übung. */
  protected async skip(index: number): Promise<void> {
    const exercise = this.state().exercises[index];
    if (!exercise || !this.skippable(exercise)) return;
    const choice = await this.sheets.open<SkipChoice, SkipSheetData>(SkipSheet, {
      label: this.t('workout.skip.title'),
      data: { name: exercise.exerciseName },
    }).result;
    if (!choice || this.state().exercises[index]?.id !== exercise.id) return;
    this.hideBand();
    this.apply(
      skipExercise(this.state(), index, choice.reason, choice.note, this.clock().toISOString()),
    );
    this.restStatus.set(this.t('workout.skip.done', { name: exercise.exerciseName }));
  }

  /** „Doch trainieren“: Überspringen zurücknehmen. */
  protected unskip(index: number): void {
    if (this.readOnly()) return;
    this.apply(unskipExercise(this.state(), index, this.clock().toISOString()));
  }

  /**
   * Ersetzen nur für heute (FR-16): Vorschläge mit gleichem Bewegungsmuster oder gleicher Muskelgruppe, sonst die
   * Übungsauswahl. Die neue Übung übernimmt die offenen Zielsätze; der Plan bleibt unverändert.
   */
  protected async replace(index: number): Promise<void> {
    const exercise = this.state().exercises[index];
    if (!exercise || !this.replaceable(exercise)) return;
    const original =
      (await this.library.find(exercise.replacedFrom?.exerciseId ?? exercise.exerciseId)) ?? null;
    const inWorkout = new Set(this.state().exercises.map((item) => item.exerciseId));
    const all = this.library.exercises() ?? [];
    const candidates = original
      ? replacementCandidates(original, all, inWorkout, (item) => this.libraryName(item))
      : [];
    const choice = await this.sheets.open<ReplaceChoice, ReplaceSheetData>(ReplaceSheet, {
      label: this.t('workout.replace.title'),
      data: { name: exercise.exerciseName, original, candidates },
    }).result;
    if (!choice) return;
    let exerciseId: string | undefined;
    if ('search' in choice) {
      const picked = await this.sheets.open<string[], ExercisePickerData>(ExercisePicker, {
        label: this.t('plans.picker.title'),
        data: { inPlan: [...inWorkout], remaining: 1 },
      }).result;
      exerciseId = picked?.[0];
    } else exerciseId = choice.exerciseId;
    if (!exerciseId) return;
    const replacement = await this.workouts.replacement(exercise, exerciseId);
    const at = this.state().exercises.findIndex((item) => item.id === exercise.id);
    if (!replacement || at < 0) return;
    this.hideBand();
    this.apply(substituteExercise(this.state(), at, replacement, crypto.randomUUID()));
    this.restStatus.set(
      this.t('workout.replace.done', {
        from: exercise.exerciseName,
        to: replacement.exerciseName,
      }),
    );
  }

  /** „Übung hinzufügen“: Übungsauswahl aus #59; neue Übungen stehen in der Einheit, nicht im Plan. */
  protected async add(): Promise<void> {
    if (this.readOnly()) return;
    const picked = await this.sheets.open<string[], ExercisePickerData>(ExercisePicker, {
      label: this.t('plans.picker.title'),
      data: {
        inPlan: this.state().exercises.map((item) => item.exerciseId),
        remaining: Math.max(MAX_WORKOUT_EXERCISES - this.state().exercises.length, 0),
      },
    }).result;
    if (!picked?.length) return;
    const added = await this.workouts.addedExercises(picked);
    if (added.length === 0) return;
    this.hideBand();
    this.apply(addExercises(this.state(), added, this.clock().toISOString()));
    this.restStatus.set(
      added.length === 1
        ? this.t('workout.add.doneOne', { name: added[0]!.exerciseName })
        : this.t('workout.add.done', { count: added.length }),
    );
  }

  private libraryName(exercise: { nameDe: string; nameEn: string }): string {
    return (this.language() === 'de' ? exercise.nameDe : exercise.nameEn) || exercise.nameDe;
  }

  // --- Anderes Gerät (#72, FA-WORK-11) ---

  /** Vielleicht doppelt erfasst (ADR 0045): Sätze, die zwei Geräte unabhängig voneinander erfasst haben. */
  protected duplicates(exercise: WorkoutExercise): ReadonlySet<string> {
    return possibleDuplicates(exercise);
  }

  /** „Beide behalten“: Die Sätze waren verschiedene; einen doppelten löscht die Person über den Satz selbst. */
  protected keepBoth(index: number): void {
    if (this.readOnly()) return;
    this.apply(keepDuplicates(this.state(), index));
  }

  /** „Zuletzt übertragen: 10:42“, sonst `null`. */
  protected readonly lastTransfer = computed(() => {
    const at = this.workout().lastUpdatedAt;
    return at
      ? this.t('workout.elsewhere.lastUpdate', { time: this.format.date(at, 'time') })
      : null;
  });

  protected continueHere(): void {
    this.takeOver.emit();
  }

  // --- AMRAP und EMOM (#70) ---

  /** „Start“: Die Uhr der Gruppe läuft ab jetzt. */
  protected startRound(): void {
    const now = this.clock();
    const next = startRoundClock(this.state(), this.state().currentIndex, now.toISOString());
    if (next === this.state()) return;
    this.signal.prime();
    this.hideBand();
    this.clockSeen = null;
    this.state.set(next);
    this.now.set(now.getTime());
    this.signal.timerStarted();
    this.restStatus.set(this.t('workout.round.started'));
    this.persist();
  }

  /** AMRAP „Runde fertig“: erfasst die Runde für alle Übungen der Gruppe. */
  protected completeRound(): void {
    const result = completeRound(this.state(), this.clock().toISOString());
    if (!result) return;
    this.state.set(result.state);
    this.now.set(this.clock().getTime());
    const text = this.t('workout.round.roundLogged', { round: result.round });
    this.showBand({ setId: result.sets[0]?.id, text });
    this.restStatus.set(text);
    this.device.vibrate(40);
    this.persist();
  }

  /** EMOM: Die Aufgabe der laufenden Minute ist geschafft (mit den angepassten Wiederholungen). */
  protected completeMinute(): void {
    const result = completeMinute(this.state(), this.clock().toISOString());
    if (!result) return;
    this.state.set(result.state);
    this.now.set(this.clock().getTime());
    const set = result.sets[0]!;
    const exercise = result.state.exercises.find((item) =>
      item.loggedSets.some((logged) => logged.id === set.id),
    )!;
    const text = this.t('workout.round.minuteLogged', {
      minute: result.round,
      values: this.describe(set, exercise),
    });
    this.showBand({ setId: set.id, text });
    this.restStatus.set(text);
    this.device.vibrate(40);
    this.persist();
  }

  /** EMOM: Wiederholungen der laufenden Minute anpassen. */
  protected minuteReps(reps: number): void {
    const active = minuteActive(this.state(), this.clock().getTime());
    if (!active) return;
    this.apply(adjust({ ...this.state(), currentIndex: active.exerciseIndex }, 'reps', reps));
  }

  /** „Vorzeitig beenden“: Das Zeitfenster endet jetzt; EMOM ist damit abgeschlossen, AMRAP fragt die Runde ab. */
  protected endRound(): void {
    const at = this.clock().toISOString();
    const next = endRoundClock(this.state(), at);
    if (next === this.state()) return;
    this.state.set(next);
    this.now.set(this.clock().getTime());
    this.persist();
    this.checkTimer();
  }

  /** AMRAP nach dem Ende: Wiederholungen der angefangenen Runde je Übung. */
  protected partialChange(change: { exerciseId: string; reps: number }): void {
    this.apply(setPartialReps(this.state(), change.exerciseId, change.reps));
  }

  /** AMRAP „Ergebnis speichern“: Runden und angefangene Runde sind erfasst, die Pause nach der Gruppe beginnt. */
  protected saveRound(): void {
    this.closeRoundFormat(false);
  }

  private closeRoundFormat(silent: boolean): void {
    const state = this.state();
    const position = roundPosition(state, this.clock().getTime());
    if (!position) return;
    const group = position.group;
    const result = finishRoundFormat(state, this.clock().toISOString());
    if (!result) return;
    this.restReady.set(false);
    afterPaint(this.window, () => this.restReady.set(true));
    this.state.set(result.state);
    this.now.set(this.clock().getTime());
    this.clockSeen = null;
    const rounds = completedRounds(result.state, group);
    const partial = Object.values(position.clock.partialReps ?? {}).reduce((a, b) => a + b, 0);
    const text =
      group.type === 'amrap'
        ? this.t(partial > 0 ? 'workout.round.amrapResultPartial' : 'workout.round.amrapResult', {
            rounds,
            reps: partial,
          })
        : this.t('workout.round.emomResult', {
            count: new Set(
              result.state.exercises
                .slice(group.start, group.end)
                .flatMap((exercise) => exercise.loggedSets.map((set) => set.round)),
            ).size,
            minutes: group.params.minutes ?? 0,
          });
    this.showBand({ text });
    this.restStatus.set(text);
    if (!silent) this.device.vibrate([40, 60, 40]);
    this.persist();
  }

  /**
   * Uhr von AMRAP und EMOM bei jedem Takt: EMOM meldet jede volle Minute (Ankündigung 3 Sekunden vorher) und schließt
   * am Ende von selbst ab, AMRAP meldet das Ende und fragt die angefangene Runde ab. Was länger als
   * `TIMER_CATCH_UP_MS` zurückliegt, wird still nachgeholt.
   */
  private checkRoundClock(now: number): void {
    const state = this.state();
    const position = roundPosition(state, now);
    if (!position) {
      this.clockSeen = null;
      return;
    }
    const { clock, group } = position;
    const seen = this.clockSeen?.startedAt === clock.startedAt ? this.clockSeen : null;
    this.clockSeen = { startedAt: clock.startedAt, minute: position.minute, ended: position.ended };
    if (position.ended) {
      const late = now - position.endsAt > TIMER_CATCH_UP_MS;
      if (group.type === 'emom') {
        if (!late && !clock.endedAt) this.signal.timerEnded();
        this.closeRoundFormat(late);
      } else if (!seen?.ended) {
        if (!late && !clock.endedAt) this.signal.timerEnded();
        this.restStatus.set(this.t('workout.round.timeUpStatus'));
      }
      return;
    }
    if (position.remainingMs <= TIMER_WARNING_MS)
      this.warnOnce(`${clock.startedAt}:end`, position.remainingMs);
    if (group.type !== 'emom') return;
    const task = minuteTask(state, position);
    if (seen && seen.minute !== position.minute) {
      const since = 60_000 - position.minuteRemainingMs;
      if (since <= TIMER_CATCH_UP_MS) this.signal.phaseChanged('work');
      this.restStatus.set(
        this.t('workout.round.minuteStatus', {
          minute: position.minute,
          minutes: group.params.minutes ?? 0,
          exercise: state.exercises[task.index]!.exerciseName,
        }),
      );
    }
    // Die Übung der Minute ist die aktuelle (auch nach einem Neuladen)
    if (
      state.currentIndex !== task.index &&
      state.currentIndex >= group.start &&
      state.currentIndex < group.end
    ) {
      this.state.set({ ...state, currentIndex: task.index });
      this.persist();
    }
    if (position.remainingMs > position.minuteRemainingMs)
      this.warnOnce(`${clock.startedAt}:${position.minute}`, position.minuteRemainingMs);
  }

  /** Pfeiltasten: Gewicht um den Gewichtsschritt, Wiederholungen um eins. */
  private step(field: PlanValueField, direction: 1 | -1): void {
    const active = this.active();
    const exercise = this.current();
    if (!active || !exercise || !valueFields(exercise.trackingType).includes(field)) return;
    const shown = this.inputs.shown(active.values, field);
    const next = Math.min(
      this.inputs.max(field),
      Math.max(this.inputs.min(field), shown + direction * this.inputs.step(field, exercise)),
    );
    this.change({ field, value: this.inputs.stored(field, Math.round(next * 100) / 100) });
  }

  private move(direction: 1 | -1): void {
    this.select(neighbour(this.state(), direction));
  }

  private showBand(band: Band): void {
    clearTimeout(this.bandTimer);
    this.band.set(band);
    this.bandTimer = setTimeout(() => this.band.set(null), CONFIRM_BAND_MS);
  }

  private hideBand(): void {
    clearTimeout(this.bandTimer);
    this.band.set(null);
  }

  // --- Pause und Benachrichtigung ---

  private scheduleRestEnd(endsAt: string | null): void {
    if (endsAt === this.scheduledRest) return;
    clearTimeout(this.restTimer);
    this.scheduledRest = endsAt;
    const left = endsAt ? Date.parse(endsAt) - this.clock().getTime() : 0;
    if (endsAt && left > 0) {
      this.restTimer = setTimeout(() => this.restEnded(), left);
    } else {
      // Die Bestätigung des Service Workers („Satz 2 erfasst“, „Alle Sätze erfasst“) bleibt stehen
      void this.notifications.closeRest(true);
    }
    void this.updateNotification(true);
  }

  /** Pause vorbei (FA-WORK-07): Vibration, Ton, Ansage; im Hintergrund eine zweite Benachrichtigung. */
  private restEnded(): void {
    this.now.set(this.clock().getTime());
    if (this.readOnly()) return;
    this.signal.restEnded();
    this.restStatus.set(this.translate.instant('workout.rest.over') as string);
    if (this.document.visibilityState === 'hidden') void this.showNotification(true);
  }

  /**
   * Die Pausen-Benachrichtigung steht nur, solange die App nicht zu sehen ist (Bildschirm gesperrt, im Hintergrund);
   * in der App zeigt die Pausenanzeige alles selbst. `keepConfirmation`: eine Bestätigung des Service Workers nach
   * „Satz abschließen“ nicht mitschließen (nur wenn sich der Stand im Hintergrund geändert hat).
   */
  private async updateNotification(keepConfirmation = false): Promise<void> {
    if (
      !this.readOnly() &&
      this.document.visibilityState === 'hidden' &&
      restRemaining(this.state(), this.clock().getTime()) > 0
    )
      await this.showNotification(false);
    else await this.notifications.closeRest(keepConfirmation);
  }

  private showNotification(alert: boolean): Promise<void> {
    return this.notifications.showRest(this.restNotice(alert));
  }

  /**
   * Text und Daten der Pausen-Benachrichtigung: Pausenende als Uhrzeit (eine sekundengenaue Restzeit ist in
   * Benachrichtigungen nicht verlässlich), nächster Satz mit Werten und der vorberechnete Stand für die Aktion.
   */
  private restNotice(alert: boolean): RestNotice {
    const state = this.state();
    const active = activeSet(state);
    const exercise = active ? state.exercises[active.exerciseIndex] : undefined;
    const title = alert
      ? this.t('workout.notification.restOver')
      : this.t('workout.notification.restUntil', {
          time: this.format.date(state.rest?.endsAt ?? this.clock(), 'time'),
        });
    if (!active || !exercise || !state.rest) return { title, body: '', alert };
    const body = this.t('workout.notification.next', {
      exercise: exercise.exerciseName,
      number: this.numberText(active.number, active.side),
      values: this.describe(active.values, exercise),
    });
    const setId = crypto.randomUUID();
    const result = completeSet(state, setId, NOTIFICATION_PLACEHOLDER_AT, 'notification');
    if (!result) return { title, body, alert };
    const logged = this.t('workout.notification.logged', {
      number: this.numberText(result.number, result.set.side),
      values: this.describe(result.set, exercise),
    });
    return {
      title,
      body,
      alert,
      actionTitle: this.t('workout.complete'),
      data: {
        kind: 'rest',
        workoutId: this.workout().id,
        guard: {
          exerciseIndex: active.exerciseIndex,
          setIndex: active.setIndex,
          restStartedAt: state.rest.startedAt,
        },
        setId,
        state: result.state,
        restSeconds: result.restSeconds,
        language: this.language(),
        followUp: { title: logged, body: this.followUpBody(result.state, result.restSeconds) },
      },
    };
  }

  /**
   * Text nach „Satz abschließen“ aus der Benachrichtigung: nächster Satz, mit Pausenende (`{end}` setzt der Service
   * Worker), wenn eine Pause beginnt. Ohne Pause (linke Seite einseitiger Sätze, Pause 0 im Plan) nur der nächste
   * Satz; „Alle Sätze erfasst“ erst, wenn wirklich kein Satz mehr offen ist.
   */
  private followUpBody(state: WorkoutState, restSeconds: number): string {
    if (phaseOf(state) === 'finished') return this.t('workout.notification.allDone');
    const following = activeSet(state);
    const exercise = following ? state.exercises[following.exerciseIndex] : undefined;
    if (!following || !exercise) return '';
    const next = this.t('workout.notification.next', {
      exercise: exercise.exerciseName,
      number: this.numberText(following.number, following.side),
      values: this.describe(following.values, exercise),
    });
    return restSeconds > 0 ? this.t('workout.notification.followUp', { next }) : next;
  }

  /** „2“ bzw. einseitig „2 · Links“. */
  private numberText(number: number, side: string | undefined): string | number {
    return side ? `${number} · ${this.t('workout.side.' + side)}` : number;
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }

  // --- Speichern und Übernehmen ---

  /** Neuer Stand aus einer Eingabe: merkt die Eingabe (FA-RES-01) und speichert. */
  private apply(state: WorkoutState): void {
    this.state.set(touch(state, this.clock().toISOString()));
    this.persist();
  }

  private persist(): void {
    // Auf einem anderen Gerät läuft das Training: hier wird nichts gespeichert (#72)
    if (this.readOnly()) return;
    const state = this.state();
    this.lastStored = JSON.stringify(state);
    this.writes++;
    void this.workouts
      .save(this.workout(), state)
      .catch(() => undefined)
      .finally(() => this.writes--);
  }

  private adopt(workout: ActiveWorkout): void {
    const json = JSON.stringify(workout.state);
    const external = workout.id === this.workoutId;
    if (!external) {
      this.workoutId = workout.id;
      this.hideBand();
      this.bests.set(null);
      // Ohne Historie (oder wenn sie nicht lesbar ist) gibt es nur keine Hervorhebung
      void this.history
        .bestsBefore(workout.startedAt)
        .then((bests) => {
          if (this.workoutId === workout.id) this.bests.set(bests);
        })
        .catch(() => undefined);
      const unsaved = this.takeUnsaved(workout);
      if (unsaved) {
        this.state.set(unsaved);
        this.persist();
        return;
      }
    } else if (this.writes > 0 || json === this.lastStored) {
      return;
    }
    this.lastStored = json;
    this.state.set(workout.state);
    // Anderes Gerät oder Service Worker: Die Benachrichtigung trägt sonst einen veralteten vorberechneten Stand
    if (external && this.document.visibilityState === 'hidden') void this.updateNotification(true);
  }

  /** Beim Verlassen der Seite: den Stand merken, solange ein Schreibvorgang noch läuft. */
  private stashUnsaved(): void {
    try {
      const storage = this.window?.sessionStorage;
      if (!storage) return;
      if (this.writes > 0 && this.workoutId)
        storage.setItem(
          UNSAVED_STATE_KEY,
          JSON.stringify({ workoutId: this.workoutId, state: this.state() }),
        );
      else storage.removeItem(UNSAVED_STATE_KEY);
    } catch {
      // Ohne Speicher (privates Fenster, voll) bleibt es beim Schreiben in IndexedDB
    }
  }

  /**
   * Übernimmt einen beim Verlassen nicht mehr geschriebenen Stand desselben Trainings, wenn er neuer ist als der
   * gelesene (letzte Eingabe später; ein inzwischen geschriebener oder auf einem anderen Gerät neuerer Stand gewinnt).
   */
  private takeUnsaved(workout: ActiveWorkout): WorkoutState | null {
    try {
      const storage = this.window?.sessionStorage;
      const raw = storage?.getItem(UNSAVED_STATE_KEY);
      if (!storage || raw === null || raw === undefined) return null;
      storage.removeItem(UNSAVED_STATE_KEY);
      const stashed = JSON.parse(raw) as { workoutId?: unknown; state?: unknown };
      if (stashed.workoutId !== workout.id) return null;
      const state = readState(stashed.state);
      return (state.lastInputAt ?? '') > (workout.state.lastInputAt ?? '') ? state : null;
    } catch {
      return null;
    }
  }

  private async loadDescription(exerciseId: string, language: string): Promise<void> {
    const exercise = await this.library.find(exerciseId);
    if (this.current()?.exerciseId !== exerciseId) return;
    this.description.set(
      (language === 'de' ? exercise?.descriptionDe : exercise?.descriptionEn) ??
        exercise?.descriptionDe ??
        null,
    );
  }
}
