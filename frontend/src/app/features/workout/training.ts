import { NgTemplateOutlet } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  DOCUMENT,
  DestroyRef,
  Injector,
  computed,
  effect,
  inject,
  input,
  output,
  signal,
  untracked,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import type { LibraryExercise } from '../../core/exercises/exercise-library';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { ExerciseMediaService } from '../../core/exercises/exercise-media.service';
import {
  changedEntries,
  equipmentText,
  type EquipmentEntry,
} from '../../core/exercises/exercise-settings';
import { FormatService } from '../../core/format/format.service';
import { CurrentGymService } from '../../core/gyms/current-gym.service';
import { ProgramService } from '../../core/program/program.service';
import { EquipmentStore } from '../../core/gyms/equipment.service';
import { EquipmentUpkeepService } from '../../core/gyms/equipment-upkeep.service';
import { ExecutabilityService } from '../../core/gyms/executability.service';
import { deviceStep } from '../../core/gyms/weight-steps';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { shareableRecord } from '../../core/rivals/rival-events';
import { RivalService } from '../../core/rivals/rival.service';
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
import {
  type Bests,
  type PersonalRecord,
  bestsKey,
  personalRecords,
  previousBest,
} from '../../core/workout/metrics';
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
import { checkPlausible, resolveValues } from '../../core/voice/voice-action';
import {
  type SpokenValue,
  type VoiceIntent,
  type VoiceQuestion,
  parseCommand,
} from '../../core/voice/voice-command';
import { VoiceFeedbackService } from '../../core/voice/voice-feedback.service';
import { seconds as secondsOf } from '../../core/voice/voice-command';
import {
  type InterpretContext,
  type Interpretation,
  VoiceInterpreterService,
} from '../../core/voice/voice-interpreter.service';
import { type VoiceLanguage, commandLanguage } from '../../core/voice/voice-protocol';
import { CoachService } from '../../core/coach/coach.service';
import { VoiceRecognitionService } from '../../core/voice/voice-recognition.service';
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
  addSet,
  canAddSet,
  countVoice,
  lastLoggedSet,
  loggedSetIds,
  markVoiceSets,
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
  type SkipReason,
} from '../../core/workout/workout';
import { replacementCandidates } from '../../core/workout/replacements';
import {
  acknowledgeGymNotice,
  gymNotice,
  isUnexecutable,
  keepInGym,
  unexecutable,
  withWeightSteps,
} from '../../core/workout/workout-gym';
import { WorkoutHistory } from '../../core/workout/workout-history';
import { WorkoutService } from '../../core/workout/workout.service';
import { SETTING_LIMITS } from '../../core/exercises/exercise-settings';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import {
  type TrackingTypeChoice,
  TrackingTypeSheet,
  type TrackingTypeSheetData,
} from '../plans/tracking-type-sheet';
import { EquipmentSheet, type EquipmentSheetData } from '../exercises/equipment-sheet';
import { ExerciseMediaView } from '../exercises/exercise-media';
import { ExercisePicker, type ExercisePickerData } from '../plans/exercise-picker';
import { type ReplaceChoice, ReplaceSheet, type ReplaceSheetData } from './replace-sheet';
import { EquipmentPhotoSheet, type EquipmentPhotoSheetData } from '../gyms/equipment-photo';
import { type GymCheckChoice, GymCheckSheet, type GymCheckSheetData } from './gym-check-sheet';
import { TrainingGym } from './training-gym';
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
import { RestDrawer } from './rest-drawer';
import { RestTimer } from './rest-timer';
import { SetEditSheet, type SetEditResult, type SetEditSheetData } from './set-edit-sheet';
import { SetText } from './set-text';
import type { PhaseIntensityChange } from './set-timers';
import { ValueInputs } from './value-inputs';
import { VoiceIndicator, VoiceRow } from './voice-control';
import { CoachAnswer } from './coach-answer';
import { HowToRow } from '../exercises/how-to-row';
import { HowToSheet, type HowToSheetData } from '../exercises/how-to-sheet';
import { VoiceCommandsSheet } from './voice-commands-sheet';

/** Höchstzahl der Übungen einer Einheit wie `WorkoutSession.MAX_EXERCISES` auf dem Server. */
export const MAX_WORKOUT_EXERCISES = 60;

/** So lange steht das Bestätigungsband mit „Rückgängig“ (FA-LOG-03, docs/02 §4.3a). */
export const CONFIRM_BAND_MS = 5000;
/** So lange wartet eine Rückfrage per Sprache auf „Ja“ oder „Nein“ (FA-VOICE-04). */
export const QUESTION_BAND_MS = 15000;
/** So lange steht die Antwort des Trainers auf eine Frage aus dem Training oben (#113). */
export const COACH_ANSWER_MS = 20000;
/** Ansage „Noch 10 Sekunden“ vor dem Pausenende (FA-VOICE-07). */
const REST_WARNING_MS = 10000;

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
/** Nur endliche Zahlen eines Satzes bzw. einer Vorlage, für den Zusammenhang des Sprachmodells (#113). */
function numbers(values: object | undefined): Record<string, number> | undefined {
  if (!values) return undefined;
  const entries = Object.entries(values).filter(
    (entry): entry is [string, number] =>
      typeof entry[1] === 'number' && Number.isFinite(entry[1]) && entry[0] !== 'restSeconds',
  );
  return entries.length > 0 ? Object.fromEntries(entries) : undefined;
}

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
  /** Die Bestleistung geht an die Kontrahenten (#118, gleiche Regeln wie der Server): „Wird deinen Kontrahenten mitgeteilt“. */
  readonly rivals?: boolean;
  /**
   * Stand vor einer Änderung per Sprache ohne neuen Satz (Wert, Überspringen, Satz hinzufügen, Korrektur, #74):
   * „Rückgängig“ stellt ihn wieder her.
   */
  readonly revert?: WorkoutState;
  /** Rückfrage (FA-VOICE-04, `TrainingRueckfrage`): „Ja“ führt den Befehl aus, „Nein“ verwirft ihn. */
  readonly confirm?: () => void;
  /** „Nicht verstanden“: Schaltfläche zur Befehlsübersicht. */
  readonly help?: boolean;
  /** Ergebnis eines Sprachbefehls (für die Kennzahl „Rückgängig nach Sprachbefehl“). */
  readonly voice?: boolean;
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
    CoachAnswer,
    ExerciseMediaView,
    GroupBar,
    HowToRow,
    Icon,
    NgTemplateOutlet,
    RestDrawer,
    RestTimer,
    RoundPanel,
    TrainingGym,
    TranslatePipe,
    VoiceIndicator,
    VoiceRow,
  ],
  templateUrl: './training.html',
  styleUrl: './training.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '[class.columns]': 'columns()' },
})
export class Training {
  private readonly workouts = inject(WorkoutService);
  private readonly library = inject(ExerciseLibraryService);
  private readonly media = inject(ExerciseMediaService);
  private readonly executability = inject(ExecutabilityService);
  private readonly equipment = inject(EquipmentStore);
  private readonly upkeep = inject(EquipmentUpkeepService);
  protected readonly currentGym = inject(CurrentGymService);
  private readonly programs = inject(ProgramService);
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
  private readonly weightUnit = inject(PreferencesService).weightUnit;
  private readonly feedback = inject(VoiceFeedbackService);
  private readonly interpreter = inject(VoiceInterpreterService);
  private readonly injector = inject(Injector);
  /** Erst bei der ersten Frage an den Trainer (#113); das Training braucht den Chat sonst nicht. */
  private get coach(): CoachService {
    return this.injector.get(CoachService);
  }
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
  private readonly rivals = inject(RivalService);
  protected readonly pending = inject(LocalStore).pendingChanges;

  protected readonly state = signal<WorkoutState>({ exercises: [], currentIndex: 0 });
  protected readonly band = signal<Band | null>(null);
  protected readonly now = signal(this.clock().getTime());
  protected readonly columns = signal(false);
  /** Beschreibung der aktuellen Übung für die rechte Spalte auf dem Tablet. */
  protected readonly description = signal<string | null>(null);
  /** Aktuelle Übung aus der Bibliothek für Animation und Beschreibung (ADR 0118). */
  protected readonly currentEntry = signal<LibraryExercise | null>(null);

  protected readonly phase = computed(() => phaseOf(this.state()));

  // --- Gym im Training (#86, FA-GYM-26/27, FA-LOG-02) ---

  /** Gym des Trainings; `null` ohne Gym bzw. bei Trainings von vor #86. */
  private readonly gymId = computed(() => this.workout().gymId ?? null);
  /** Name für den Gym-Chip; „Ohne Gym“ bei `null`. */
  protected readonly gymName = computed(() => {
    const id = this.gymId();
    if (!id) return null;
    return (
      this.currentGym.known(id)?.name ??
      (this.currentGym.current().gymId === id ? this.currentGym.name() : null) ??
      this.t('gym.chip.unknown')
    );
  });
  /**
   * Gym des Programms, wenn ein Programmtag in einem anderen Gym trainiert wird (FA-GYM-29, #109): nur als Hinweis,
   * die Ausführbarkeit prüft der Gym-Hinweis für das Gym des Trainings.
   */
  protected readonly programGymName = computed(() => {
    if (!this.workout().programDayId) return null;
    const programGym = this.programs.settings()?.gymId ?? null;
    const gym = this.gymId();
    if (!programGym || !gym || programGym === gym) return null;
    return this.currentGym.known(programGym)?.name ?? this.t('gym.chip.unknown');
  });
  /** Bestand des Gyms aus dem lokalen Stand (ohne entfernte Geräte). */
  private readonly gymEquipment = computed(() => {
    const id = this.gymId();
    return id ? this.equipment.inGym(id) : [];
  });
  /** Ausführbarkeit im Gym des Trainings; `null` ohne Gym oder ohne Geräte (dann wird nicht geprüft). */
  private readonly gymExecutable = computed(() => {
    const id = this.gymId();
    if (!id || this.gymEquipment().length === 0) return null;
    return this.executability.executableIn(id);
  });
  private readonly executableIds = computed<ReadonlySet<string> | null>(() => {
    const result = this.gymExecutable();
    return result === null ? null : new Set(result.map((item) => item.exerciseId));
  });
  /** Hinweis vor dem ersten Satz (`TrainingHinweis`); auf einem anderen Gerät keiner. */
  protected readonly gymNotice = computed(() =>
    this.readOnly() ? null : gymNotice(this.workout(), this.state(), this.executableIds()),
  );
  /** Sprachbefehle (#73): Mikrofonfläche nur mit eingeschalteten Sprachbefehlen und auf dem Gerät des Trainings. */
  protected readonly voiceShown = computed(() => this.device.voiceEnabled() && !this.readOnly());
  /**
   * Zugehört wird, bis das Training gespeichert ist (#74): auch nach dem letzten Satz, damit „Training beenden“,
   * „Noch ein Satz“ und „Rückgängig“ per Sprache gehen.
   */
  protected readonly voiceActive = computed(() => !this.readOnly());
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
  /** Frühere Einheiten je Übung aus der lokalen Historie (Mitteilung an Kontrahenten ab zwei, #118). */
  private readonly priorSessions = signal<Map<string, number> | null>(null);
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
  /** Während eines Sprachbefehls: Sätze davor; neue Sätze werden beim Speichern als „per Sprache“ gekennzeichnet. */
  private voiceKnown: Set<string> | null = null;
  /** Während eines Sprachbefehls: ob schon gespeichert wurde. */
  private voicePersisted = false;
  /** Laufende Nummer der Sprachbefehle; eine Auswertung, die von einem neueren überholt wurde, verfällt. */
  private voiceSeq = 0;
  /** Das Modell war unsicher (#113): Werte werden vor dem Ausführen bestätigt, auch wenn sie plausibel sind. */
  private voiceUnsure = false;
  private restWarningTimer: ReturnType<typeof setTimeout> | undefined;
  private coachAnswerTimer: ReturnType<typeof setTimeout> | undefined;
  /** Lauf der Frage aus dem Training (#113, FA-VOICE-08); die Antwort erscheint oben im Training. */
  private readonly coachRunId = signal<string | null>(null);
  /**
   * Zuletzt gesehener Text der Antwort je Lauf: Sobald der Spiegel die fertige Antwort hat, vergisst `CoachService`
   * den Lauf; die Antwort bleibt trotzdem stehen, bis sie geschlossen wird oder abläuft.
   */
  private coachAnswerSeen: { readonly runId: string; readonly text: string | null } | null = null;
  protected readonly coachAnswer = computed(
    () => {
      const runId = this.coachRunId();
      if (!runId) return null;
      const seen = this.coachAnswerSeen?.runId === runId ? this.coachAnswerSeen.text : null;
      const run = this.coach.run();
      const answer =
        run?.runId !== runId
          ? { pending: false, text: seen }
          : run.phase === 'error' || run.phase === 'cancelled'
            ? { pending: false, text: this.t('workout.voice.coach.failed') }
            : { pending: run.phase !== 'done', text: run.content || seen };
      this.coachAnswerSeen = { runId, text: answer.text };
      return answer;
    },
    { equal: (a, b) => (a && b ? a.pending === b.pending && a.text === b.text : a === b) },
  );

  constructor() {
    // Stand übernehmen: beim ersten Mal und wenn ein anderes Gerät ihn geändert hat, nie über eigene offene Schreibvorgänge
    effect(() => {
      const workout = this.workout();
      untracked(() => this.adopt(workout));
    });
    effect(() => {
      const exercise = this.current();
      const language = this.language();
      if (!exercise) {
        this.currentEntry.set(null);
        return;
      }
      untracked(() => void this.loadCurrent(exercise.exerciseId, language));
    });
    // Animationen der Einheit vorab laden, damit sie im Gym auch ohne Netz sofort laufen (ADR 0118)
    let preloaded = '';
    effect(() => {
      const ids = [...new Set(this.state().exercises.map((exercise) => exercise.exerciseId))];
      const key = ids.join(',');
      if (key === preloaded || this.readOnly()) return;
      preloaded = key;
      untracked(() => void this.preloadMedia(ids));
    });

    // Gym nicht gespiegelt (#86): Geräte und Anpassungen einmal laden und lokal zwischenspeichern
    const loaded = new Set<string>();
    effect(() => {
      const id = this.gymId();
      if (!id || loaded.has(id) || this.offline()) return;
      loaded.add(id);
      untracked(() => {
        if (this.equipment.inGym(id).length > 0) return;
        void Promise.all([this.equipment.refresh(id), this.executability.refresh(id)]).catch(
          () => undefined,
        );
      });
    });
    // Gewichtsschritte vom Gerät im Gym (FA-LOG-02): bei Start, Gymwechsel und neuen Gerätedaten
    effect(() => {
      const executable = this.gymExecutable();
      const items = this.gymEquipment();
      const state = this.state();
      if (this.readOnly() || state.exercises.length === 0) return;
      const next = withWeightSteps(state, (exercise) =>
        deviceStep(exercise.exerciseId, executable, items),
      );
      if (next !== state)
        untracked(() => {
          this.state.set(next);
          this.persist();
        });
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

    // Sprachbefehle (#74): erkannte Texte aus der Erkennung auf dem Gerät auswerten
    const recognition = inject(VoiceRecognitionService);
    recognition.texts
      .pipe(takeUntilDestroyed())
      // Spracheingabe im Chat-Panel (#114) ist nie ein Befehl
      .subscribe((text) => {
        if (text.source !== 'dictate') this.onVoice(text.text);
      });
    // Während einer Rückfrage lässt der Vorfilter „Ja“ und „Nein“ durch
    effect(() => {
      const asking = !!this.band()?.confirm;
      untracked(() => recognition.expectsAnswer.set(asking));
    });
    inject(DestroyRef).onDestroy(() => recognition.expectsAnswer.set(false));
    // Antwort des Trainers auf eine Frage aus dem Training: steht eine Weile oben, dann verschwindet sie (#113)
    effect(() => {
      const answer = this.coachAnswer();
      untracked(() => {
        clearTimeout(this.coachAnswerTimer);
        if (answer && !answer.pending)
          this.coachAnswerTimer = setTimeout(() => this.coachRunId.set(null), COACH_ANSWER_MS);
      });
    });

    const wakeLock = inject(WakeLockService);
    wakeLock.acquire();

    const unregister = inject(ShortcutService).register('training', {
      complete: () => this.primary(),
      weightDown: () => this.step('weightKg', -1),
      weightUp: () => this.step('weightKg', 1),
      repsUp: () => this.step('reps', 1),
      repsDown: () => this.step('reps', -1),
      next: () => this.move(1),
      skipRest: () => this.skipRest(),
      undo: () => this.undo(),
    });

    inject(DestroyRef).onDestroy(() => {
      clearInterval(tick);
      clearInterval(fastTick);
      clearTimeout(this.bandTimer);
      clearTimeout(this.restTimer);
      clearTimeout(this.restWarningTimer);
      clearTimeout(this.coachAnswerTimer);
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

  /**
   * Name eines erfassten Satzes: der sichtbare Text in derselben Reihenfolge, dann „korrigieren“ (WCAG 2.5.3,
   * der Name enthält die Beschriftung). In der kompakten Liste sind Bestleistung und „Erledigt“ nur für
   * Screenreader da, sonst sichtbar.
   */
  protected loggedSetName(
    set: LoggedSet,
    exercise: WorkoutExercise,
    label: string,
    doubtful: boolean,
    compact: boolean,
  ): string {
    const parts = [this.describe(set, exercise)];
    if (set.setType === 'drop' || set.setType === 'failure')
      parts.push(this.t(`workout.setType.${set.setType}`));
    if (set.effort !== undefined)
      parts.push(this.t('workout.effort.short', { value: this.format.number(set.effort, 1) }));
    if (doubtful) parts.push(this.t('workout.duplicates.badge'));
    if (this.recordSets().has(set.id)) parts.push(this.t('workout.record.badge'));
    if (!compact) parts.push(this.t('workout.set.done'));
    return this.t('workout.set.editLabel', { label, values: parts.join(' ') });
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
      ...this.recordBand(record),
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
      ...this.recordBand(record),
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
    if (!band?.setId && !band?.revert) return;
    this.hideBand();
    const counted = band.voice ? countVoice(this.state(), 'undone') : this.state();
    if (!band.revert) {
      this.apply(undoSet(counted, band.setId!));
      return;
    }
    // Per Sprache: Stand vor dem Befehl, auch die Werte (ein verhörtes „800 Kilo“ bleibt nicht im Satz stehen); ein
    // erfasster Satz bleibt zurückgenommen, damit ihn das Zusammenführen nicht zurückholt
    const removed = band.setId ? undoSet(counted, band.setId).removedSetIds : counted.removedSetIds;
    const restored: WorkoutState = { ...band.revert, voiceStats: counted.voiceStats };
    this.apply(removed ? { ...restored, removedSetIds: removed } : restored);
  }

  /** Rückfrage im Band: „Ja“ führt aus, „Nein“ verwirft (FA-VOICE-04). */
  protected answer(yes: boolean): void {
    const confirm = this.band()?.confirm;
    if (!confirm) return;
    this.hideBand();
    if (yes) this.asVoice(confirm);
  }

  /** Befehlsübersicht (FA-VOICE-09). */
  protected openCommands(): void {
    this.sheets.open(VoiceCommandsSheet, {
      data: null,
      label: this.t('workout.voice.commands.title'),
    });
  }

  /** KI-Trainer aus dem Training (ADR 0124): der Chat als Sheet, erst beim Öffnen geladen. */
  protected async openCoach(): Promise<void> {
    const { CoachSheet } = await import('../coach/coach-sheet');
    this.sheets.open(CoachSheet, { label: this.t('coach.sheet.label') });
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
    if (exercise.added) return this.t('workout.exercise.added');
    return isUnexecutable(this.workout(), exercise, this.executableIds())
      ? this.t('gym.check.badge')
      : null;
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
    this.reportSkip(exercise.exerciseId, choice.reason);
  }

  /**
   * „Gerät defekt“ und „Nicht vorhanden“ melden ohne weiteren Schritt das Gerät im Gym des Trainings (FA-GYM-10,
   * #87), auch offline; ohne Gym bleibt nur der Grund an der Einheit.
   */
  private reportSkip(exerciseId: string, reason: SkipReason): void {
    if (this.readOnly()) return;
    void this.upkeep.reportSkip(this.gymId(), exerciseId, reason).catch(() => undefined);
  }

  /** „Satz hinzufügen“ an einer fertigen Übung (#74); dieselbe Aktion wie „Noch ein Satz“ per Sprache. */
  protected addable(exercise: WorkoutExercise): boolean {
    return !this.readOnly() && canAddSet(exercise) && isExerciseDone(exercise);
  }

  protected addSetTo(index: number): void {
    if (this.readOnly()) return;
    const next = addSet(this.state(), index, this.clock().toISOString());
    if (next === this.state()) return;
    this.hideBand();
    this.apply(next);
    const active = activeSet(next);
    if (active) this.restStatus.set(this.t('workout.voice.setAdded', { number: active.number }));
  }

  /** „Doch trainieren“: Überspringen zurücknehmen. */
  protected unskip(index: number): void {
    if (this.readOnly()) return;
    this.apply(unskipExercise(this.state(), index, this.clock().toISOString()));
  }

  /**
   * Ersetzen nur für heute (FR-16): Vorschläge mit gleichem Bewegungsmuster oder gleicher Muskelgruppe, sonst die
   * Übungsauswahl; im eigenen Gym ausführbare stehen vorn (#85). Die neue Übung übernimmt die offenen Zielsätze; der Plan bleibt unverändert.
   */
  protected async replace(index: number): Promise<void> {
    const exercise = this.state().exercises[index];
    if (!exercise || !this.replaceable(exercise)) return;
    const original =
      (await this.library.find(exercise.replacedFrom?.exerciseId ?? exercise.exerciseId)) ?? null;
    const inWorkout = new Set(this.state().exercises.map((item) => item.exerciseId));
    const all = this.library.exercises() ?? [];
    const candidates = original
      ? replacementCandidates(
          original,
          all,
          inWorkout,
          (item) => this.libraryName(item),
          this.executableIds() ?? undefined,
        )
      : [];
    const choice = await this.sheets.open<ReplaceChoice, ReplaceSheetData>(ReplaceSheet, {
      label: this.t('workout.replace.title'),
      data: { name: exercise.exerciseName, original, candidates },
    }).result;
    if (!choice) return;
    let exerciseId: string | undefined;
    if ('photo' in choice) {
      exerciseId =
        (await this.sheets.open<string, EquipmentPhotoSheetData>(EquipmentPhotoSheet, {
          label: this.t('equipmentPhoto.sheetTitle'),
          data: { exclude: [...inWorkout] },
        }).result) ?? undefined;
    } else if ('search' in choice) {
      const picked = await this.sheets.open<string[], ExercisePickerData>(ExercisePicker, {
        label: this.t('plans.picker.title'),
        data: { inPlan: [...inWorkout], remaining: 1 },
      }).result;
      exerciseId = picked?.[0];
    } else exerciseId = choice.exerciseId;
    if (!exerciseId) return;
    const replacement = await this.workouts.replacement(exercise, exerciseId, this.gymId());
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

  /**
   * Gymwechsel im Training (#86): Gym-Auswahl ohne „Gym anlegen“; das neue Gym gilt für das Training und als aktuelles
   * Gym. Danach wird erneut geprüft (der Hinweis richtet sich nach dem Gym).
   */
  protected async changeGym(): Promise<void> {
    if (this.readOnly()) return;
    const choice = await this.currentGym.openChoice(undefined, { withoutCreate: true });
    if (!choice || 'create' in choice) return;
    await this.workouts.changeGym(this.workout(), this.currentGym.current());
  }

  /** „Verstanden“ bzw. „Später“: Der Hinweis zu diesem Gym erscheint nicht wieder; die Markierungen bleiben. */
  protected acknowledgeGym(): void {
    if (this.readOnly()) return;
    const next = acknowledgeGymNotice(this.workout(), this.state());
    if (next === this.state()) return;
    this.state.set(next);
    this.persist();
  }

  /**
   * „Ersatz ansehen“: je nicht ausführbarer Übung „Ersetzen“ (Vorschläge mit den im Gym ausführbaren zuerst) oder
   * „Trotzdem behalten“; danach wieder die Liste, bis nichts mehr offen ist oder die Person schließt.
   */
  protected async reviewGym(): Promise<void> {
    for (;;) {
      const gymId = this.gymId();
      const indices = unexecutable(this.workout(), this.state(), this.executableIds());
      if (!gymId || indices.length === 0 || this.readOnly()) return;
      const all = this.library.exercises() ?? [];
      const executable = this.executableIds() ?? undefined;
      const inWorkout = new Set(this.state().exercises.map((item) => item.exerciseId));
      const items = await Promise.all(
        indices.map(async (index) => {
          const exercise = this.state().exercises[index]!;
          const original = await this.library.find(exercise.exerciseId);
          const best = original
            ? replacementCandidates(
                original,
                all,
                inWorkout,
                (item) => this.libraryName(item),
                executable,
              ).find((item) => executable?.has(item.id))
            : undefined;
          return {
            index,
            name: exercise.exerciseName,
            suggestion: best ? this.libraryName(best) : null,
          };
        }),
      );
      const choice = await this.sheets.open<GymCheckChoice, GymCheckSheetData>(GymCheckSheet, {
        label: this.t('gym.check.sheetTitle'),
        data: { gym: this.gymName() ?? '', items },
      }).result;
      if (!choice) return;
      if (choice.action === 'keep') {
        this.state.set(keepInGym(this.state(), choice.index, gymId));
        this.persist();
      } else {
        await this.replace(choice.index);
      }
    }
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
    const added = await this.workouts.addedExercises(picked, this.gymId());
    if (added.length === 0) return;
    this.hideBand();
    this.apply(addExercises(this.state(), added, this.clock().toISOString()));
    this.restStatus.set(
      added.length === 1
        ? this.t('workout.add.doneOne', { name: added[0]!.exerciseName })
        : this.t('workout.add.done', { count: added.length }),
    );
  }

  // --- Sprachbefehle (#74, docs/02 §4.3a Stufen 4 und 5) ---

  private voiceLanguage(): VoiceLanguage {
    return commandLanguage(this.device.voiceLanguage(), this.language());
  }

  /**
   * Ein erkannter Text: Grundbefehl verstehen, prüfen und über dieselben Aktionen wie beim Tippen ausführen. Jede
   * Ausführung bestätigt das Band (groß, mit „Rückgängig“), eine Ansage und Vibration (FA-VOICE-03).
   */
  private onVoice(text: string): void {
    if (this.readOnly() || !this.voiceActive()) return;
    const pending = !!this.band()?.confirm;
    const seq = ++this.voiceSeq;
    // „Ja“ und „Nein“ auf eine offene Rückfrage sind eindeutig: sofort, ohne Modell
    const local = this.parseBasic(text, pending);
    if (pending && (local?.type === 'yes' || local?.type === 'no')) return this.runIntent(local);
    if (!this.interpreter.available()) return this.runBasic(text);
    // Online wertet das Sprachmodell aus (#113); ohne Antwort in 1,5 s, offline oder mit Trainer aus die Grundbefehle
    void this.interpreter.interpret(this.voiceContext(text, pending)).then((result) => {
      if (seq !== this.voiceSeq || this.readOnly() || !this.voiceActive()) return;
      if (result) this.runInterpreted(text, result);
      else this.runBasic(text);
    });
  }

  private parseBasic(text: string, expectsAnswer: boolean): VoiceIntent | null {
    return parseCommand(text, {
      language: this.voiceLanguage(),
      equipmentNames: this.current()?.equipmentSettings?.map((entry) => entry.name),
      expectsAnswer,
    });
  }

  /** Grundbefehle (docs/02 §4.3a Stufe 4, #74). */
  private runBasic(text: string): void {
    this.state.set(countVoice(this.state(), 'basicOnly'));
    const intent = this.parseBasic(text, !!this.band()?.confirm);
    if (!intent) return this.voiceNotUnderstood();
    this.runIntent(intent);
  }

  /** Ergebnis des Sprachmodells: unsicher → Rückfrage, Frage an den Trainer → Chat, kein Befehl → „Nicht verstanden“. */
  private runInterpreted(text: string, result: Interpretation): void {
    if (result.kind === 'none') return this.voiceNotUnderstood();
    if (result.kind === 'coach') {
      if (result.confident) return this.askCoach(text);
      const question = this.t('workout.voice.coach.confirm');
      this.showBand({ text: question, confirm: () => this.askCoach(text) }, QUESTION_BAND_MS);
      this.feedback.ask(question, this.voiceLanguage());
      return;
    }
    const intent = result.intent;
    if (result.confident || intent.type === 'yes' || intent.type === 'no')
      return this.runIntent(intent);
    if (this.band()?.confirm) this.hideBand();
    this.state.set(countVoice(this.state(), 'commands'));
    // „Plus 30 Sekunden“ in der Pause verlängert sie, ohne Plausibilitätsprüfung: mit der Aktion nachfragen
    const restExtension =
      intent.type === 'delta' &&
      this.resting() &&
      intent.values.every((value) => value.kind === 'time' && value.value > 0);
    // Werte fragt die Plausibilitätsprüfung mit den Werten nach („80 kg?“), alles andere mit der Aktion
    if ('values' in intent && intent.values.length > 0 && !restExtension) {
      this.voiceUnsure = true;
      try {
        this.asVoice(() => this.runVoice(intent));
      } finally {
        this.voiceUnsure = false;
      }
      return;
    }
    const question = this.t('workout.voice.confirmIntent', {
      action: this.t('workout.voice.intent.' + (restExtension ? 'extendRest' : intent.type)),
    });
    this.showBand({ text: question, confirm: () => this.runVoice(intent) }, QUESTION_BAND_MS);
    this.feedback.ask(question, this.voiceLanguage());
  }

  private runIntent(intent: VoiceIntent): void {
    const pending = this.band()?.confirm;
    if (intent.type === 'yes' || intent.type === 'no') {
      if (!pending) {
        this.voiceNotUnderstood();
        return;
      }
      this.answer(intent.type === 'yes');
      if (intent.type === 'no') this.voiceReply(this.t('workout.voice.discarded'));
      return;
    }
    // Ein neuer Befehl ersetzt eine offene Rückfrage
    if (pending) this.hideBand();
    this.state.set(countVoice(this.state(), 'commands'));
    this.asVoice(() => this.runVoice(intent));
  }

  /** Zusammenhang für das Sprachmodell: was der aktive Satz gerade zeigt (docs/02 §4.3a Stufe 3). */
  private voiceContext(text: string, expectsAnswer: boolean): InterpretContext {
    const active = this.active();
    const exercise = this.current();
    const last = exercise ? workSets(exercise).at(-1) : undefined;
    const rest = this.restLeft();
    return {
      text,
      language: this.voiceLanguage(),
      exerciseId: exercise?.exerciseId,
      trackingType: exercise?.trackingType,
      setNumber: active?.number,
      setCount: exercise?.targets.length || undefined,
      side: active?.side,
      target: numbers(active?.target),
      shown: numbers(active?.values),
      last: last ? numbers(pickValues(last)) : undefined,
      unit: this.weightUnit() === 'lb' ? 'lbs' : 'kg',
      equipmentNames: exercise?.equipmentSettings?.map((entry) => entry.name),
      resting: rest > 0 || undefined,
      restSeconds: rest > 0 ? Math.ceil(rest / 1000) : undefined,
      expectsAnswer: expectsAnswer || undefined,
    };
  }

  /**
   * Frage an den Trainer (FA-VOICE-08): geht als Chatnachricht mit dem Hinweis „aus dem Training“ an den Trainer; die
   * Erfassung läuft weiter, die Antwort erscheint oben im Training und im Chat.
   */
  private askCoach(text: string): void {
    if (!this.coach.canSend()) return this.voiceReply(this.t('workout.voice.coach.unavailable'));
    this.voiceBand(this.t('workout.voice.coach.sent'));
    void this.coach
      .send(this.t('workout.voice.coach.message', { text }), { quiet: true })
      .then((sent) => {
        if (!sent) return this.voiceReply(this.t('workout.voice.coach.unavailable'));
        const runId = this.coach.run()?.runId ?? null;
        this.coachRunId.set(runId);
        clearTimeout(this.coachAnswerTimer);
      });
  }

  protected closeCoachAnswer(): void {
    clearTimeout(this.coachAnswerTimer);
    this.coachRunId.set(null);
  }

  /**
   * Führt `run` als Sprachbefehl aus: neue Sätze bekommen den Eingabeweg „Sprache“, ein neues Band wird angesagt und
   * zählt für „Rückgängig nach Sprachbefehl“.
   */
  private asVoice(run: () => void): void {
    const before = this.band();
    const snapshot = this.state();
    this.voiceKnown = loggedSetIds(this.state());
    this.voicePersisted = false;
    try {
      run();
      if (!this.voicePersisted) this.persist();
    } finally {
      this.voiceKnown = null;
    }
    const band = this.band();
    if (band && band !== before && !band.confirm && !band.help && !band.voice) {
      // Ein per Sprache erfasster Satz wird mit „Rückgängig“ ganz zurückgenommen, auch seine Werte
      this.band.set({
        ...band,
        voice: true,
        revert: band.revert ?? (band.setId ? snapshot : undefined),
      });
      this.feedback.confirm(this.spoken(band.text), this.voiceLanguage());
    }
  }

  private runVoice(intent: VoiceIntent): void {
    const state = this.state();
    const active = this.active();
    const exercise = this.current();
    switch (intent.type) {
      case 'complete':
        if (intent.values.length > 0) this.voiceComplete(intent.values);
        else if (this.roundAction() === 'wait' || this.phase() === 'finished')
          this.voiceReject('notPossible');
        else this.primary();
        return;
      case 'lastTime': {
        if (!active || !exercise) return this.voiceReject('noSet');
        const previous = exercise.previous[active.setIndex];
        if (!previous) return this.voiceReject('noLastTime');
        const values: SetValues = {};
        for (const field of valueFields(exercise.trackingType))
          if (previous[field] !== undefined)
            (values as Record<string, number>)[field] = previous[field]!;
        return this.commitComplete(values);
      }
      case 'set':
        return this.voiceSet(intent.values, false);
      case 'delta':
        if (
          this.resting() &&
          intent.values.every((value) => value.kind === 'time' && value.value > 0)
        )
          return this.voiceExtend(intent.values.reduce((sum, value) => sum + secondsOf(value), 0));
        return this.voiceSet(intent.values, true);
      case 'side':
        if (!active?.side) return this.voiceReject('noSide');
        if (active.side !== intent.side)
          return this.voiceReject(active.side === 'left' ? 'leftFirst' : 'rightFirst');
        return this.voiceComplete(intent.values);
      case 'skipRest':
        if (!this.resting()) return this.voiceReject('noRest');
        this.skipRest();
        return this.voiceBand(this.t('workout.rest.skipped'));
      case 'extendRest':
        return this.voiceExtend(intent.seconds);
      case 'next':
      case 'previous': {
        this.move(intent.type === 'next' ? 1 : -1);
        if (this.state().currentIndex === state.currentIndex) return this.voiceReject('noExercise');
        return this.voiceBand(this.current()?.exerciseName ?? '');
      }
      case 'skip': {
        if (!exercise || !this.skippable(exercise)) return this.voiceReject('notPossible');
        this.apply(
          skipExercise(
            state,
            state.currentIndex,
            intent.reason,
            undefined,
            this.clock().toISOString(),
          ),
        );
        this.reportSkip(exercise.exerciseId, intent.reason);
        return this.voiceBand(
          `${this.t('workout.skip.done', { name: exercise.exerciseName })} · ${this.t('workout.skip.reason.' + intent.reason)}`,
          state,
        );
      }
      case 'replace':
        if (!exercise || !this.replaceable(exercise)) return this.voiceReject('notPossible');
        void this.replace(state.currentIndex);
        return;
      case 'addSet':
        return this.voiceAddSet();
      case 'undo':
        return this.voiceUndo();
      case 'correct':
        return this.voiceCorrect(intent.values);
      case 'ask':
        return this.voiceAnswer(intent.question);
      case 'start':
        if (this.roundAction() === 'start') this.startRound();
        else if (this.timed() && !this.timer()) this.startSetTimer();
        else return this.voiceReject('notPossible');
        return this.voiceBand(this.t('workout.timer.started'));
      case 'stop':
        if (!this.currentTimer()) return this.voiceReject('notPossible');
        return this.stopSetTimer();
      case 'round': {
        const round = this.roundAction();
        if (round === 'round') return this.completeRound();
        if (round === 'minute') return this.completeMinute();
        return this.voiceReject('notPossible');
      }
      case 'equipment':
        return this.voiceEquipment(intent.name, intent.value);
      case 'end':
        return this.end();
    }
  }

  /** Vergleichswerte der Plausibilitätsprüfung: letzter Satz der Übung, sonst letztes Training, sonst Vorbelegung. */
  private reference(exercise: WorkoutExercise, values: SetValues, setIndex: number): SetValues {
    const work = workSets(exercise);
    return work.at(-1) ?? exercise.previous[setIndex] ?? values;
  }

  /** Prüft Werte und führt `run` aus, bei Zweifel erst nach „Ja“ (FA-VOICE-04). */
  private checked(
    exercise: WorkoutExercise,
    values: SetValues,
    reference: SetValues,
    run: () => void,
  ): void {
    const result = checkPlausible(values, reference, {
      unit: this.weightUnit(),
      min: (field) => this.inputs.min(field),
      max: (field) => this.inputs.max(field),
      step: (field) => this.inputs.step(field, exercise),
    });
    if (result.kind === 'range') return this.voiceReject('range');
    if (result.kind === 'ask' || this.voiceUnsure) {
      // Unsicheres Ergebnis des Sprachmodells: alle Werte bestätigen lassen (#113)
      const asked = result.kind === 'ask' ? { [result.field]: result.value } : values;
      const text = this.t('workout.voice.question', {
        value: this.describe(asked, exercise),
      });
      this.showBand({ text, confirm: run }, QUESTION_BAND_MS);
      this.feedback.ask(this.spoken(text), this.voiceLanguage());
      return;
    }
    run();
  }

  private resolve(
    spoken: readonly SpokenValue[],
    exercise: WorkoutExercise,
    current: SetValues,
    delta = false,
  ) {
    return resolveValues(
      spoken,
      {
        trackingType: exercise.trackingType,
        fields: valueFields(exercise.trackingType),
        current,
        unit: this.weightUnit(),
      },
      delta,
    );
  }

  /** „Acht mal achtzig“: Satz mit diesen Werten abschließen. */
  private voiceComplete(spoken: readonly SpokenValue[]): void {
    const active = this.active();
    const exercise = this.current();
    if (!active || !exercise) return this.voiceReject('noSet');
    const values = this.resolve(spoken, exercise, active.values);
    if (!values) return this.voiceNotUnderstood();
    this.checked(exercise, values, this.reference(exercise, active.values, active.setIndex), () =>
      this.commitComplete(values),
    );
  }

  /** Werte in den aktiven Satz übernehmen, dann wie „Satz abschließen“. */
  private commitComplete(values: SetValues): void {
    let state = this.state();
    for (const [field, value] of Object.entries(values) as [keyof SetValues, number][])
      state = adjust(state, field, value);
    this.state.set(state);
    if (this.currentTimer()) this.stopSetTimer();
    else this.complete();
  }

  /** „Zehn Wiederholungen“, „Plus zweieinhalb“: nur die Werte des aktiven Satzes ändern. */
  private voiceSet(spoken: readonly SpokenValue[], delta: boolean): void {
    const active = this.active();
    const exercise = this.current();
    if (!active || !exercise) return this.voiceReject('noSet');
    const values = this.resolve(spoken, exercise, active.values, delta);
    if (!values || Object.keys(values).length === 0) return this.voiceNotUnderstood();
    this.checked(exercise, values, this.reference(exercise, active.values, active.setIndex), () => {
      const before = this.state();
      let state = before;
      for (const [field, value] of Object.entries(values) as [keyof SetValues, number][])
        state = adjust(state, field, value);
      this.apply(state);
      const next = activeSet(this.state());
      this.voiceBand(
        this.t('workout.voice.changed', { values: this.describe(next?.values, exercise) }),
        before,
      );
    });
  }

  private voiceExtend(seconds: number): void {
    if (seconds <= 0) return this.voiceNotUnderstood();
    this.state.set(extendRest(this.state(), this.clock().toISOString(), seconds));
    this.now.set(this.clock().getTime());
    this.persist();
    this.voiceBand(
      this.t('workout.voice.restExtended', { duration: this.format.duration(seconds) }),
    );
  }

  /** „Noch ein Satz“: an der aktuellen Übung bzw., solange sie nicht begonnen ist, an der zuletzt trainierten. */
  private voiceAddSet(): void {
    const state = this.state();
    const current = this.current();
    const last = lastLoggedSet(state);
    const index =
      current && current.loggedSets.length === 0 && last ? last.exerciseIndex : state.currentIndex;
    const exercise = state.exercises[index];
    if (!exercise || !canAddSet(exercise)) return this.voiceReject('notPossible');
    this.apply(addSet(state, index, this.clock().toISOString()));
    const active = activeSet(this.state());
    this.voiceBand(
      this.t('workout.voice.setAddedTo', {
        number: active?.number ?? 1,
        name: exercise.exerciseName,
      }),
      state,
    );
  }

  /** „Rückgängig“: was das Band anbietet, sonst der zuletzt erfasste Satz. */
  private voiceUndo(): void {
    const band = this.band();
    if (band?.setId || band?.revert) {
      this.undo();
      return this.voiceBand(this.t('workout.voice.undone'));
    }
    const last = lastLoggedSet(this.state());
    if (!last) return this.voiceReject('nothing');
    const state =
      last.set.inputMethod === 'voice' ? countVoice(this.state(), 'undone') : this.state();
    this.apply(undoSet(state, last.set.id));
    this.voiceBand(this.t('workout.voice.undone'));
  }

  /** „Letzten Satz korrigieren auf sieben“ (FA-LOG-03). */
  private voiceCorrect(spoken: readonly SpokenValue[]): void {
    const last = lastLoggedSet(this.state());
    if (!last) return this.voiceReject('nothing');
    const exercise = this.state().exercises[last.exerciseIndex]!;
    const current = pickValues(last.set);
    const values = this.resolve(spoken, exercise, current);
    if (!values) return this.voiceNotUnderstood();
    this.checked(exercise, values, current, () => {
      const before = this.state();
      this.apply(correctSet(before, last.set.id, { ...current, ...values }, markOf(last.set)));
      this.voiceBand(
        this.t('workout.voice.corrected', {
          values: this.describe({ ...current, ...values }, exercise),
        }),
        before,
      );
    });
  }

  /** Abfragen: Antwort als Anzeige und Ansage. */
  private voiceAnswer(question: VoiceQuestion): void {
    const exercise = this.current();
    const active = this.active();
    if (question === 'remaining') {
      const left = (item: WorkoutExercise) => Math.max(plannedCount(item) - doneCount(item), 0);
      const total = this.state().exercises.reduce((sum, item) => sum + left(item), 0);
      return this.voiceBand(
        this.t('workout.voice.answer.remaining', {
          count: exercise ? left(exercise) : 0,
          total,
        }),
      );
    }
    if (question === 'next') {
      const next = this.nextSet();
      return this.voiceBand(
        next && exercise
          ? `${exercise.exerciseName} · ${next}`
          : this.t('workout.voice.answer.allDone'),
      );
    }
    const previous = active && exercise ? exercise.previous[active.setIndex] : undefined;
    this.voiceBand(
      previous && exercise
        ? this.t('workout.voice.answer.lastTime', { values: this.describe(previous, exercise) })
        : this.t('workout.voice.reject.noLastTime'),
    );
  }

  /** „Sitzhöhe fünf“: Geräteeinstellung der aktuellen Übung setzen (FA-SET-EX-02). */
  private voiceEquipment(name: string, value: string): void {
    const exercise = this.current();
    if (!exercise) return this.voiceReject('notPossible');
    const entries = exercise.equipmentSettings ?? [];
    const key = name.toLocaleLowerCase();
    const known = entries.find((entry) => entry.name.toLocaleLowerCase() === key);
    if (!known && entries.length >= SETTING_LIMITS.entries) return this.voiceReject('notPossible');
    const next = known
      ? entries.map((entry) => (entry === known ? { name: entry.name, value } : entry))
      : [...entries, { name, value }];
    const before = this.state();
    this.apply(changeEquipmentSettings(before, exercise.exerciseId, next));
    this.voiceBand(this.t('workout.voice.equipment', { name: known?.name ?? name, value }), before);
  }

  /** Ergebnis eines Sprachbefehls ohne eigenes Band; `revert` macht es rückgängig. */
  private voiceBand(text: string, revert?: WorkoutState): void {
    this.showBand(revert ? { text, revert } : { text });
    this.restStatus.set(text);
  }

  private voiceReject(reason: string): void {
    this.voiceReply(this.t(`workout.voice.reject.${reason}`));
  }

  private voiceReply(text: string): void {
    this.showBand({ text, voice: true });
    this.feedback.ask(this.spoken(text), this.voiceLanguage());
  }

  /** „Nicht verstanden“ mit Befehlsübersicht (docs/02 §4.3a Stufe 4). */
  private voiceNotUnderstood(): void {
    this.state.set(countVoice(this.state(), 'notUnderstood'));
    this.persist();
    const text = this.t('workout.voice.notUnderstood');
    this.showBand({ text, help: true });
    this.feedback.ask(text, this.voiceLanguage());
  }

  /** Ansagetext: „80 kg × 8“ wird „80 kg mal 8“. */
  private spoken(text: string): string {
    return text
      .replaceAll('×', ` ${this.t('workout.voice.times')} `)
      .replace(/\s*·\s*/g, ', ')
      .replace(/\s+/g, ' ')
      .trim();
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

  private showBand(band: Band, ms = CONFIRM_BAND_MS): void {
    clearTimeout(this.bandTimer);
    this.band.set(band);
    this.bandTimer = setTimeout(() => this.band.set(null), ms);
  }

  private hideBand(): void {
    clearTimeout(this.bandTimer);
    this.band.set(null);
  }

  // --- Pause und Benachrichtigung ---

  private scheduleRestEnd(endsAt: string | null): void {
    if (endsAt === this.scheduledRest) return;
    clearTimeout(this.restTimer);
    clearTimeout(this.restWarningTimer);
    this.scheduledRest = endsAt;
    const left = endsAt ? Date.parse(endsAt) - this.clock().getTime() : 0;
    if (endsAt && left > 0) {
      this.restTimer = setTimeout(() => this.restEnded(), left);
      // „Noch 10 Sekunden“ (FA-VOICE-07), nur wenn die Pause länger ist
      if (left > REST_WARNING_MS)
        this.restWarningTimer = setTimeout(
          () => this.announceRestWarning(),
          left - REST_WARNING_MS,
        );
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
    this.announceRestEnd();
    if (this.document.visibilityState === 'hidden') void this.showNotification(true);
  }

  private announceRestWarning(): void {
    if (this.readOnly() || !this.device.announceRest()) return;
    this.feedback.announce(this.t('workout.voice.announce.tenSeconds'), this.voiceLanguage());
  }

  /** Pausenende als Ansage (FA-VOICE-07): „Los geht's“ und der nächste Satz mit Zielwerten, beides einzeln schaltbar. */
  private announceRestEnd(): void {
    const parts: string[] = [];
    if (this.device.announceRest()) parts.push(this.t('workout.voice.announce.go'));
    const active = activeSet(this.state());
    const exercise = active ? this.state().exercises[active.exerciseIndex] : undefined;
    if (this.device.announceNext() && active && exercise)
      parts.push(
        this.t('workout.voice.announce.next', {
          exercise: exercise.exerciseName,
          number: this.numberText(active.number, active.side),
          values: this.describe(active.values, exercise),
        }),
      );
    if (parts.length > 0)
      this.feedback.announce(this.spoken(parts.join('. ')), this.voiceLanguage());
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
    // Per Sprache erfasste Sätze tragen den Eingabeweg (FA-VOICE-10)
    if (this.voiceKnown) {
      this.state.set(markVoiceSets(this.state(), this.voiceKnown));
      this.voicePersisted = true;
    }
    const state = this.state();
    this.lastStored = JSON.stringify(state);
    this.writes++;
    void this.workouts
      .save(this.workout(), state)
      .catch(() => undefined)
      .finally(() => this.writes--);
  }

  /**
   * Band einer neuen Bestleistung (FA-RES-04); bei eingeschaltetem Kontrahenten-Modus mit dem Hinweis, dass sie
   * mitgeteilt wird, nach denselben Regeln wie der Server (`shareableRecord`, FR-33): Art, mindestens zwei frühere
   * Trainings mit der Übung, plausibler Wert. Ob gerade Kontrahenten verbunden sind, weiß das Gerät nicht.
   */
  private recordBand(record: PersonalRecord | undefined): Pick<Band, 'record' | 'rivals'> {
    if (!record) return {};
    const text = this.t('workout.record.band', { text: this.recordText.describe(record) });
    if (!this.rivals.active()) return { record: text };
    const exercise = this.state().exercises.find((candidate) =>
      candidate.loggedSets.some((set) => set.id === record.setId),
    );
    const before = exercise
      ? this.bests()?.get(bestsKey(record.key, exercise.trackingType))
      : undefined;
    const shared = shareableRecord(
      record.kind,
      record.value,
      previousBest(record, before),
      this.priorSessions()?.get(record.key),
    );
    return shared ? { record: text, rivals: true } : { record: text };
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
      this.priorSessions.set(null);
      void this.history
        .sessionCountsBefore(workout.startedAt)
        .then((counts) => {
          if (this.workoutId === workout.id) this.priorSessions.set(counts);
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

  /** Ausführung groß mit Beschreibung, ohne das Training zu verlassen. */
  protected openHowTo(exercise: WorkoutExercise): void {
    const entry = this.currentEntry();
    if (!entry) return;
    this.sheets.open<void, HowToSheetData>(HowToSheet, {
      data: { exercise: entry, name: exercise.exerciseName, description: this.description() },
      label: exercise.exerciseName,
    });
  }

  private async preloadMedia(ids: readonly string[]): Promise<void> {
    const entries = await Promise.all(
      ids.map((id) => this.library.find(id).catch(() => undefined)),
    );
    await this.media.preload(entries);
  }

  private async loadCurrent(exerciseId: string, language: string): Promise<void> {
    const exercise = await this.library.find(exerciseId).catch(() => undefined);
    if (this.current()?.exerciseId !== exerciseId) return;
    this.currentEntry.set(exercise ?? null);
    this.description.set(
      (language === 'de' ? exercise?.descriptionDe : exercise?.descriptionEn) ??
        exercise?.descriptionDe ??
        null,
    );
  }
}
