import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { isListed } from '../../core/exercises/exercise-library';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { ExerciseSearchIndex } from '../../core/exercises/exercise-search';
import { kgToUnit, normalizeKg, unitToKg } from '../../core/format/weight';
import { PreferencesService } from '../../core/preferences/preferences.service';
import {
  AVOIDED_MOVEMENTS,
  type AvoidedMovement,
  BASE_LIFTS,
  BODY_AREAS,
  type BodyArea,
  EMPTY_PROFILE,
  EXPERIENCE_LEVELS,
  FITNESS_GOALS,
  PREFERENCE_KINDS,
  PROFILE_LIMITS,
  type PreferenceKind,
  type ProfileFields,
  type ProfileSection,
  SEXES,
  type TrainingNote,
} from '../../core/profile/profile';
import { ProfileService } from '../../core/profile/profile.service';
import { daysFromMask, maskFromDays } from '../../core/settings/settings.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Chip } from '../../shared/ui/chip/chip';
import { Field, Input } from '../../shared/ui/form/field';
import { Segmented } from '../../shared/ui/form/segmented';
import { Switch } from '../../shared/ui/form/switch';
import { type IsoWeekday, Weekdays } from '../../shared/ui/form/weekdays';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { ProvenanceLine } from './provenance-line';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

export interface SectionSheetData {
  readonly section: ProfileSection;
}

/** So viele Treffer zeigt die Suche nach Übungen für Vorlieben. */
const SEARCH_LIMIT = 8;

type NumberField = 'trainingYears' | 'daysPerWeek' | 'sessionMinutes' | 'birthYear' | 'heightCm';

/**
 * Bearbeiten eines Abschnitts des Fitnessprofils als Bottom Sheet (#105, Artboard `ProfilBearbeiten`): Auswahl als
 * Chips (erneutes Antippen nimmt zurück, „keine Angabe“ ist immer möglich), Zahlen als Felder (leer = keine Angabe),
 * darunter die Herkunft „aus dem Gespräch“ mit Zitat. Vorlieben und Notizen speichern sofort, die übrigen Abschnitte
 * mit „Speichern“. Gespeichert wird nur, was sich geändert hat.
 */
@Component({
  selector: 'gp-profile-section-sheet',
  imports: [
    Button,
    Chip,
    Field,
    Icon,
    Input,
    ProvenanceLine,
    Segmented,
    Switch,
    TranslatePipe,
    Weekdays,
  ],
  templateUrl: './section-sheet.html',
  styleUrl: './section-sheet.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ProfileSectionSheet {
  private readonly ref = inject<SheetRef<boolean>>(SheetRef);
  protected readonly profiles = inject(ProfileService);
  private readonly library = inject(ExerciseLibraryService);
  private readonly translate = inject(TranslateService);
  private readonly toasts = inject(ToastService);
  private readonly preferencesService = inject(PreferencesService);
  protected readonly unit = this.preferencesService.weightUnit;
  private readonly language = this.preferencesService.language;

  protected readonly section = inject<SectionSheetData>(SHEET_DATA).section;
  protected readonly goals = FITNESS_GOALS;
  protected readonly goalFields = ['mainGoal', 'secondaryGoal'] as const;
  protected readonly levels = EXPERIENCE_LEVELS;
  protected readonly sexes = SEXES;
  protected readonly areas = BODY_AREAS;
  protected readonly movements = AVOIDED_MOVEMENTS;
  protected readonly lifts = BASE_LIFTS;
  protected readonly limits = PROFILE_LIMITS;

  private readonly start: ProfileFields = untracked(() => this.profiles.profile() ?? EMPTY_PROFILE);
  protected readonly draft = signal<ProfileFields>(this.start);
  /** Texte der Zahlenfelder, wie eingegeben (leer = keine Angabe). */
  protected readonly numbers = signal<Record<NumberField, string>>({
    trainingYears: text(this.start.trainingYears),
    daysPerWeek: text(this.start.daysPerWeek),
    sessionMinutes: text(this.start.sessionMinutes),
    birthYear: text(this.start.birthYear),
    heightCm: text(this.start.heightCm),
  });
  protected readonly maxes = signal<Record<string, string>>(
    Object.fromEntries(
      BASE_LIFTS.map((lift) => {
        const kg = this.start.knownMaxes[lift];
        return [lift, kg === undefined ? '' : String(kgToUnit(kg, this.unit()))];
      }),
    ),
  );
  protected readonly weekdays = signal<readonly IsoWeekday[]>(
    daysFromMask(this.start.preferredWeekdays ?? 0),
  );

  private readonly startLimitation = untracked(() => this.profiles.limitation());
  protected readonly bodyAreas = signal<readonly BodyArea[]>(this.startLimitation?.bodyAreas ?? []);
  protected readonly avoided = signal<readonly AvoidedMovement[]>(
    this.startLimitation?.avoidedMovements ?? [],
  );
  protected readonly limitationNote = signal(this.startLimitation?.note ?? '');

  protected readonly invalid = signal(false);
  protected readonly health = computed(() => this.profiles.healthConsent());
  protected readonly provenance = computed(() => this.profiles.provenanceOf(this.section));

  // Vorlieben
  protected readonly query = signal('');
  private readonly index = computed(() => {
    const all = this.library.exercises();
    return all === null ? null : new ExerciseSearchIndex(all.filter(isListed));
  });
  protected readonly results = computed(() => {
    const index = this.index();
    const query = this.query().trim();
    if (!index || !query) return [];
    const taken = new Set(this.profiles.preferences().map((p) => p.exerciseId));
    return index
      .search(query, { lang: this.language(), filter: (exercise) => !taken.has(exercise.id) })
      .slice(0, SEARCH_LIMIT);
  });
  protected readonly kindOptions = computed(() => {
    this.language();
    return PREFERENCE_KINDS.map((kind) => ({
      value: kind,
      label: this.text(`profile.preferences.kindShort.${kind}`),
    }));
  });

  // Notizen
  protected readonly newNote = signal('');

  protected text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }

  protected title(): string {
    return this.text(`profile.section.${this.section}`);
  }

  protected exerciseName(id: string): string {
    const exercise = (this.library.exercises() ?? []).find((entry) => entry.id === id);
    if (!exercise) return this.text('profile.preferences.unknown');
    return this.language() === 'de' ? exercise.nameDe : exercise.nameEn;
  }

  protected liftName(slug: string): string {
    const exercise = (this.library.exercises() ?? []).find((entry) => entry.slug === slug);
    if (!exercise) return slug;
    return this.language() === 'de' ? exercise.nameDe : exercise.nameEn;
  }

  /** Einzelauswahl: erneutes Antippen nimmt zurück. */
  protected choose<K extends 'mainGoal' | 'secondaryGoal' | 'experience' | 'sex'>(
    field: K,
    value: ProfileFields[K],
  ): void {
    this.draft.update((draft) => ({ ...draft, [field]: draft[field] === value ? null : value }));
  }

  protected setNumber(field: NumberField, value: string): void {
    this.numbers.update((numbers) => ({ ...numbers, [field]: value }));
  }

  protected setMax(lift: string, value: string): void {
    this.maxes.update((maxes) => ({ ...maxes, [lift]: value }));
  }

  protected toggleArea(area: BodyArea): void {
    this.bodyAreas.update((areas) => toggle(areas, area, BODY_AREAS));
  }

  protected toggleMovement(movement: AvoidedMovement): void {
    this.avoided.update((movements) => toggle(movements, movement, AVOIDED_MOVEMENTS));
  }

  protected async save(): Promise<void> {
    this.invalid.set(false);
    try {
      if (this.section === 'limitations') {
        await this.profiles.saveLimitation({
          bodyAreas: this.bodyAreas(),
          avoidedMovements: this.avoided(),
          note: this.limitationNote(),
        });
      } else {
        const fields = this.fields();
        if (fields === null) {
          this.invalid.set(true);
          return;
        }
        await this.profiles.saveProfile(fields);
      }
    } catch {
      this.toasts.show(this.text('error.internal'));
      return;
    }
    this.toasts.show(this.text('profile.sheet.saved'));
    this.ref.close(true);
  }

  /** Geänderte Felder des Abschnitts; `null`, wenn ein Wert außerhalb der Grenzen liegt. */
  private fields(): Partial<ProfileFields> | null {
    const draft = this.draft();
    const numbers = this.numbers();
    const number = (field: NumberField) =>
      parse(numbers[field], PROFILE_LIMITS[field].min, PROFILE_LIMITS[field].max);
    switch (this.section) {
      case 'goal':
        return { mainGoal: draft.mainGoal, secondaryGoal: draft.secondaryGoal };
      case 'experience': {
        const trainingYears = number('trainingYears');
        return trainingYears === undefined ? null : { experience: draft.experience, trainingYears };
      }
      case 'availability': {
        const daysPerWeek = number('daysPerWeek');
        const sessionMinutes = number('sessionMinutes');
        if (daysPerWeek === undefined || sessionMinutes === undefined) return null;
        const mask = maskFromDays(this.weekdays());
        return { daysPerWeek, sessionMinutes, preferredWeekdays: mask === 0 ? null : mask };
      }
      case 'body': {
        if (!this.health()) return { sex: draft.sex };
        const birthYear = number('birthYear');
        const heightCm = number('heightCm');
        if (birthYear === undefined || heightCm === undefined) return null;
        return { sex: draft.sex, birthYear, heightCm };
      }
      case 'performance': {
        const knownMaxes: Record<string, number> = {};
        for (const lift of BASE_LIFTS) {
          const value = parse(this.maxes()[lift] ?? '', 0, 9999, true);
          if (value === undefined) return null;
          if (value === null) continue;
          const kg = normalizeKg(unitToKg(value, this.unit()));
          if (kg > PROFILE_LIMITS.knownMax.max) return null;
          if (kg > 0) knownMaxes[lift] = kg;
        }
        return { knownMaxes };
      }
      default:
        return {};
    }
  }

  // Vorlieben und Notizen speichern sofort

  protected setKind(exerciseId: string, kind: string | null): void {
    void this.profiles.setPreference(exerciseId, (kind as PreferenceKind | null) ?? null);
  }

  protected addPreference(exerciseId: string): void {
    this.query.set('');
    void this.profiles.setPreference(exerciseId, 'favorite');
  }

  protected removePreference(exerciseId: string): void {
    void this.profiles.setPreference(exerciseId, null);
  }

  protected async addNote(): Promise<void> {
    const note = this.newNote().trim();
    if (!note) return;
    await this.profiles.addNote(note);
    this.newNote.set('');
  }

  protected setNoteActive(note: TrainingNote, active: boolean): void {
    void this.profiles.updateNote(note, { active });
  }

  protected async removeNote(note: TrainingNote): Promise<void> {
    await this.profiles.removeNote(note);
    this.toasts.show(this.text('profile.notes.removed'));
  }

  protected close(): void {
    this.ref.close(true);
  }
}

function text(value: number | null): string {
  return value === null ? '' : String(value);
}

/** Zahl aus dem Feld: leer = `null`, ungültig oder außerhalb der Grenzen = `undefined`. */
export function parse(
  value: string,
  min: number,
  max: number,
  decimals = false,
): number | null | undefined {
  const trimmed = value.trim().replace(',', '.');
  if (trimmed === '') return null;
  const number = Number(trimmed);
  if (!Number.isFinite(number) || number < min || number > max) return undefined;
  if (!decimals && !Number.isInteger(number)) return undefined;
  return number;
}

function toggle<T extends string>(selected: readonly T[], value: T, order: readonly T[]): T[] {
  const next = selected.includes(value)
    ? selected.filter((entry) => entry !== value)
    : [...selected, value];
  return order.filter((entry) => next.includes(entry));
}
