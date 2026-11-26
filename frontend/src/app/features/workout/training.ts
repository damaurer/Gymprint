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
import { PreferencesService } from '../../core/preferences/preferences.service';
import { DeviceSettingsService } from '../../core/settings/device-settings.service';
import { ShortcutService } from '../../core/shortcuts/shortcut.service';
import { WakeLockService } from '../../core/workout/wake-lock.service';
import {
  type ActiveWorkout,
  type LoggedSet,
  type SetValues,
  type ValueField,
  type WorkoutExercise,
  type WorkoutState,
  activeSet,
  adjust,
  completeSet,
  correctSet,
  deleteSet,
  isExerciseDone,
  neighbour,
  nextOpen,
  phaseOf,
  pickValues,
  progressOf,
  selectExercise,
  undoSet,
  valueFields,
} from '../../core/workout/workout';
import { WorkoutService } from '../../core/workout/workout.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { ActiveSet, type ValueChange } from './active-set';
import { SetEditSheet, type SetEditResult, type SetEditSheetData } from './set-edit-sheet';
import { SetText } from './set-text';
import { ValueInputs } from './value-inputs';

/** So lange steht das Bestätigungsband mit „Rückgängig“ (FA-LOG-03, docs/02 §4.3a). */
export const CONFIRM_BAND_MS = 5000;

/** Tablet-Ansicht in drei Spalten (Artboard `TabletTraining`); darunter und auf dem Desktop eine Spalte. */
const COLUMNS_QUERY = '(min-width: 900px) and (max-width: 1199.98px)';

interface Band {
  readonly setId: string;
  readonly text: string;
}

/**
 * Das laufende Training (Artboards `Training`, `TabletTraining`, `TrainingDesktop`; docs/04 §5.7). Der Stand lebt in
 * einem Signal und geht bei jeder Änderung sofort über `WorkoutService.save` in IndexedDB und die Warteschlange.
 * „Satz abschließen“ übernimmt die vorbelegten Werte mit genau einem Tippen (FA-LOG-01); das Bestätigungsband steht
 * im selben Durchlauf (unter 100 ms), Speichern läuft danach.
 */
@Component({
  selector: 'gp-training',
  imports: [ActiveSet, Button, Icon, NgTemplateOutlet, TranslatePipe],
  templateUrl: './training.html',
  styleUrl: './training.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '[class.columns]': 'columns()' },
})
export class Training {
  private readonly workouts = inject(WorkoutService);
  private readonly library = inject(ExerciseLibraryService);
  private readonly sheets = inject(SheetService);
  private readonly translate = inject(TranslateService);
  private readonly format = inject(FormatService);
  private readonly device = inject(DeviceSettingsService);
  private readonly setText = inject(SetText);
  private readonly language = inject(PreferencesService).language;
  private readonly clock = inject(LOCAL_NOW);
  private readonly window = inject(DOCUMENT).defaultView;
  protected readonly inputs = inject(ValueInputs);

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
  protected readonly syncState = computed(() =>
    this.offline() ? 'offline' : this.pending() > 0 ? 'pending' : 'synced',
  );

  private workoutId: string | null = null;
  private writes = 0;
  /** Zuletzt gespeicherter bzw. übernommener Stand als JSON, um eigene Echos zu erkennen. */
  private lastStored = '';
  private bandTimer: ReturnType<typeof setTimeout> | undefined;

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

    const tick = setInterval(() => this.now.set(this.clock().getTime()), 1000);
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
        { keys: 'u', description: 'workout.shortcuts.undo', run: () => this.undo() },
        { keys: 'Ctrl+z', description: 'workout.shortcuts.undo', run: () => this.undo() },
      ],
    });

    inject(DestroyRef).onDestroy(() => {
      clearInterval(tick);
      clearTimeout(this.bandTimer);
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

  protected total(exercise: WorkoutExercise): number {
    return Math.max(exercise.targets.length, exercise.loggedSets.length, 1);
  }

  /** Geplante Sätze nach dem aktiven (gedämpft, „offen“). */
  protected upcoming(exercise: WorkoutExercise): { number: number; text: string }[] {
    const from = exercise.loggedSets.length + 1;
    return exercise.targets.slice(from).map((target, offset) => ({
      number: from + offset + 1,
      text: this.describe(target, exercise),
    }));
  }

  // --- Aktionen ---

  /** Enter und Leertaste: Satz abschließen bzw. am Ende das Training beenden. */
  protected primary(): void {
    if (this.phase() === 'finished') this.finish.emit(this.state());
    else if (!this.active()) this.toOpen();
    else this.complete();
  }

  /** Aufgeklappt ist eine erledigte Übung: zur nächsten offenen wechseln. */
  protected toOpen(): void {
    this.select(nextOpen(this.state(), this.state().currentIndex));
  }

  /** „Satz abschließen“ (FA-LOG-01): ein Tippen, sofort sichtbar bestätigt, danach gespeichert. */
  protected complete(): void {
    const result = completeSet(this.state(), crypto.randomUUID(), this.clock().toISOString());
    if (!result) return;
    this.state.set(result.state);
    const exercise = result.state.exercises[result.exerciseIndex]!;
    this.showBand({
      setId: result.set.id,
      text: this.translate.instant('workout.band.logged', {
        number: result.number,
        values: this.describe(result.set, exercise),
      }) as string,
    });
    // Kurz bei jedem Satz, doppelt beim Wechsel zur nächsten Übung (FA-WORK-06, FA-WORK-07, abschaltbar)
    this.device.vibrate(result.advanced ? [40, 60, 40] : 40);
    this.persist();
  }

  protected change(change: ValueChange): void {
    this.state.set(adjust(this.state(), change.field, change.value));
    this.persist();
  }

  /** Rückgängig im Bestätigungsband (FA-LOG-03). */
  protected undo(): void {
    const band = this.band();
    if (!band) return;
    this.hideBand();
    this.state.set(undoSet(this.state(), band.setId));
    this.persist();
  }

  protected select(index: number): void {
    this.state.set(selectExercise(this.state(), index));
    this.persist();
  }

  /** Erfassten Satz korrigieren oder löschen (FA-LOG-03). */
  protected async edit(exercise: WorkoutExercise, set: LoggedSet, number: number): Promise<void> {
    const result = await this.sheets.open<SetEditResult, SetEditSheetData>(SetEditSheet, {
      label: this.translate.instant('workout.edit.title', { number }) as string,
      data: { exercise, number, values: pickValues(set), intensityUnit: set.intensityUnit },
    }).result;
    if (!result) return;
    if (this.band()?.setId === set.id) this.hideBand();
    this.state.set(
      result.action === 'delete'
        ? deleteSet(this.state(), set.id)
        : correctSet(this.state(), set.id, result.values),
    );
    this.persist();
  }

  protected end(): void {
    this.finish.emit(this.state());
  }

  /** Pfeiltasten: Gewicht um den Gewichtsschritt, Wiederholungen um eins. */
  private step(field: ValueField, direction: 1 | -1): void {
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

  // --- Speichern und Übernehmen ---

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
    if (workout.id !== this.workoutId) {
      this.workoutId = workout.id;
      this.hideBand();
    } else if (this.writes > 0 || json === this.lastStored) {
      return;
    }
    this.lastStored = json;
    this.state.set(workout.state);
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
