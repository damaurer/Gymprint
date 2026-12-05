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
  type ActiveWorkout,
  type LoggedSet,
  type PlanValueField,
  type SetLabel,
  type SetMark,
  type SetValues,
  type WorkoutExercise,
  type WorkoutState,
  activeSet,
  adjust,
  adjustRestIntensity,
  cancelTimer,
  changeExerciseType,
  completeSet,
  correctSet,
  deleteSet,
  doneCount,
  extendRest,
  isExerciseDone,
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
  skipRest,
  startTimer,
  stopTimer,
  timerExerciseIndex,
  touch,
  undoSet,
  valueFields,
  workSets,
} from '../../core/workout/workout';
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
import { ActiveSet, type ValueChange } from './active-set';
import { RecordText } from './record-text';
import { RestTimer } from './rest-timer';
import { SetEditSheet, type SetEditResult, type SetEditSheetData } from './set-edit-sheet';
import { SetText } from './set-text';
import type { PhaseIntensityChange } from './set-timers';
import { ValueInputs } from './value-inputs';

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
  readonly setId: string;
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
  imports: [ActiveSet, Button, Icon, NgTemplateOutlet, RestTimer, TranslatePipe],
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
  /** „Beenden“ bzw. „Training beenden“: Die Seite fragt nach und speichert (#66 bringt das Sheet). */
  readonly finish = output<WorkoutState>();

  protected readonly offline = inject(ConnectivityService).offline;
  protected readonly pending = inject(LocalStore).pendingChanges;

  protected readonly state = signal<WorkoutState>({ exercises: [], currentIndex: 0 });
  protected readonly band = signal<Band | null>(null);
  protected readonly now = signal(this.clock().getTime());
  protected readonly columns = signal(false);
  /** Beschreibung der aktuellen Übung für die rechte Spalte auf dem Tablet. */
  protected readonly description = signal<string | null>(null);

  protected readonly phase = computed(() => phaseOf(this.state()));
  protected readonly active = computed(() => activeSet(this.state()));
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
      const fast = this.resting() || this.timerRunning();
      untracked(() => {
        clearInterval(fastTick);
        fastTick = fast ? setInterval(onTick, REST_TICK_MS) : undefined;
      });
    });
    // Neuer oder übernommener Stand: verpasste Phasen und ein abgelaufener Timer still nachholen
    effect(() => {
      this.timer();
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
    if (this.phase() === 'finished') this.end();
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
    if (!band) return;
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
    const state = this.state();
    if (!state.timer) {
      this.finish.emit(state);
      return;
    }
    const at = this.clock().toISOString();
    this.finish.emit(stopTimer(state, at)?.state ?? cancelTimer(state, at));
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
