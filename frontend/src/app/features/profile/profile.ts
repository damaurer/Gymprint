import { ChangeDetectionStrategy, Component, computed, inject, linkedSignal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { map, startWith } from 'rxjs';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { FormatService } from '../../core/format/format.service';
import { noonOf } from '../../core/nutrition/nutrition';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { PreferencesService } from '../../core/preferences/preferences.service';
import {
  BASE_LIFTS,
  EMPTY_PROFILE,
  HEALTH_SECTIONS,
  PREFERENCE_KINDS,
  PROFILE_SECTIONS,
  type ProfileSection,
  latestMeasurement,
  sectionFilled,
} from '../../core/profile/profile';
import { ProfileService } from '../../core/profile/profile.service';
import { daysFromMask } from '../../core/settings/settings.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { Switch } from '../../shared/ui/form/switch';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { Skeleton } from '../../shared/ui/skeleton/skeleton';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { BodyChart } from '../statistics/body-card';
import { ProfileMeasurementSheet } from './measurement-sheet';
import { ProvenanceLine } from './provenance-line';
import { ProfileRevokeSheet, type RevokeChoice } from './revoke-sheet';
import { ProfileSectionSheet, type SectionSheetData } from './section-sheet';

/** Inhalt einer Abschnittskarte: Zeilen und Marken (Einschränkungen, Vorlieben). */
interface SectionView {
  readonly section: ProfileSection;
  readonly title: string;
  readonly lines: readonly string[];
  readonly tags: readonly string[];
  readonly filled: boolean;
  /** Gesundheitsangaben ohne Zustimmung: gesperrt. */
  readonly locked: boolean;
}

/**
 * Bildschirm `Profil` (#105, Artboards `Profil`, `ProfilBearbeiten`, `ProfilDesktop`): Abschnittskarten Ziel,
 * Erfahrung, Verfügbarkeit, Körperdaten, Leistungswerte, Einschränkungen, Vorlieben und Notizen mit „keine Angabe“
 * statt Lücken, Kennzeichen „aus dem Gespräch“ mit Datum und Zitat, Bearbeiten je Abschnitt im Bottom Sheet. Die
 * Zustimmung zu Gesundheitsangaben steht als Schalter vor den Körperdaten (zustimmen nur online, widerrufen auch
 * offline). Gewicht und Körperfett als Verlauf. Alles lokal, also auch offline; ab Tablet als Raster.
 */
@Component({
  selector: 'gp-profile',
  imports: [
    BodyChart,
    Button,
    Card,
    Icon,
    ProvenanceLine,
    RouterLink,
    Skeleton,
    Switch,
    TranslatePipe,
  ],
  templateUrl: './profile.html',
  styleUrl: './profile.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Profile {
  protected readonly profiles = inject(ProfileService);
  private readonly library = inject(ExerciseLibraryService);
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);
  private readonly sheets = inject(SheetService);
  private readonly toasts = inject(ToastService);
  private readonly preferences = inject(PreferencesService);
  protected readonly offline = inject(ConnectivityService).offline;

  private readonly lang = toSignal(
    this.translate.onLangChange.pipe(
      map((event) => event.lang),
      startWith(this.translate.getCurrentLang()),
    ),
  );

  protected readonly loading = computed(() => this.profiles.profile() === null);
  protected readonly health = this.profiles.healthConsent;
  /** Stand des Schalters; springt zurück, wenn Zustimmen scheitert oder der Widerruf abgebrochen wird. */
  protected readonly consentSwitch = linkedSignal(() => this.health());

  protected readonly consentHint = computed(() => {
    this.lang();
    const consent = this.profiles.consent();
    if (this.health() && consent)
      return this.text('profile.consent.since', {
        date: this.format.date(consent.grantedAt, 'short'),
      });
    return this.text(this.offline() ? 'profile.consent.offline' : 'profile.consent.scope');
  });

  protected readonly views = computed<SectionView[]>(() => {
    this.lang();
    this.preferences.weightUnit();
    const profile = this.profiles.profile() ?? EMPTY_PROFILE;
    const health = this.health();
    const data = {
      measurements: health ? this.profiles.measurements() : [],
      limitation: health ? this.profiles.limitation() : null,
      preferences: this.profiles.preferences(),
      notes: this.profiles.notes(),
    };
    return PROFILE_SECTIONS.map((section) => {
      const locked = HEALTH_SECTIONS.includes(section) && !health;
      const { lines, tags } = this.content(section, profile, data);
      return {
        section,
        title: this.text(`profile.section.${section}`),
        lines,
        tags,
        filled: sectionFilled(section, profile, data),
        locked,
      };
    });
  });

  protected openSection(section: ProfileSection): void {
    this.sheets.open<boolean, SectionSheetData>(ProfileSectionSheet, {
      label: this.text(`profile.section.${section}`),
      data: { section },
    });
  }

  protected addMeasurement(): void {
    this.sheets.open(ProfileMeasurementSheet, {
      label: this.text('profile.body.measurementTitle'),
    });
  }

  protected async changeConsent(on: boolean): Promise<void> {
    this.consentSwitch.set(on);
    if (on) {
      if (this.offline()) {
        this.consentSwitch.set(false);
        this.toasts.show(this.text('profile.consent.offline'));
        return;
      }
      try {
        await this.profiles.grantConsent();
        this.toasts.show(this.text('profile.consent.granted'));
      } catch {
        this.consentSwitch.set(false);
        this.toasts.show(this.text('profile.consent.failed'));
      }
      return;
    }
    const choice = await this.sheets.open<RevokeChoice>(ProfileRevokeSheet, {
      label: this.text('profile.consent.revokeTitle'),
    }).result;
    if (!choice) {
      this.consentSwitch.set(this.health());
      return;
    }
    await this.profiles.revokeConsent(choice === 'purge');
    this.toasts.show(
      this.text(choice === 'purge' ? 'profile.consent.purged' : 'profile.consent.revoked'),
    );
  }

  protected provenance(section: ProfileSection) {
    return this.profiles.provenanceOf(section);
  }

  protected fromConversation(section: ProfileSection): boolean {
    return this.provenance(section)?.origin === 'conversation';
  }

  private content(
    section: ProfileSection,
    profile: typeof EMPTY_PROFILE,
    data: {
      measurements: ReturnType<ProfileService['measurements']>;
      limitation: ReturnType<ProfileService['limitation']>;
      preferences: ReturnType<ProfileService['preferences']>;
      notes: ReturnType<ProfileService['notes']>;
    },
  ): { lines: string[]; tags: string[] } {
    const lines: string[] = [];
    const tags: string[] = [];
    switch (section) {
      case 'goal':
        if (profile.mainGoal) lines.push(this.text(`profile.goal.value.${profile.mainGoal}`));
        if (profile.secondaryGoal)
          lines.push(
            `${this.text('profile.goal.secondary')}: ${this.text(`profile.goal.value.${profile.secondaryGoal}`)}`,
          );
        break;
      case 'experience':
        if (profile.experience)
          lines.push(this.text(`profile.experience.value.${profile.experience}`));
        if (profile.trainingYears !== null)
          lines.push(this.text('profile.experience.yearsValue', { count: profile.trainingYears }));
        break;
      case 'availability': {
        const parts: string[] = [];
        if (profile.daysPerWeek !== null)
          parts.push(this.text('profile.availability.daysValue', { count: profile.daysPerWeek }));
        if (profile.sessionMinutes !== null)
          parts.push(
            this.text('profile.availability.minutesValue', { count: profile.sessionMinutes }),
          );
        if (parts.length > 0) lines.push(parts.join(', '));
        const days = daysFromMask(profile.preferredWeekdays ?? 0);
        if (days.length > 0) lines.push(days.map((day) => this.weekday(day)).join(', '));
        break;
      }
      case 'body': {
        if (profile.sex) lines.push(this.text(`profile.body.sexValue.${profile.sex}`));
        if (profile.birthYear !== null)
          lines.push(`${this.text('profile.body.birthYear')} ${profile.birthYear}`);
        if (profile.heightCm !== null)
          lines.push(this.text('profile.body.heightValue', { value: profile.heightCm }));
        const weight = latestMeasurement(data.measurements, 'weightKg');
        if (weight?.weightKg != null)
          lines.push(
            `${this.format.weight(weight.weightKg)} ${this.text('profile.body.measuredOn', { date: this.format.date(noonOf(weight.date), 'short') })}`,
          );
        const fat = latestMeasurement(data.measurements, 'bodyFatPct');
        if (fat?.bodyFatPct != null)
          lines.push(
            this.text('profile.body.bodyFatValue', {
              value: this.format.number(fat.bodyFatPct, 1),
            }),
          );
        break;
      }
      case 'performance':
        for (const lift of BASE_LIFTS) {
          const kg = profile.knownMaxes[lift];
          if (kg !== undefined) lines.push(`${this.liftName(lift)}: ${this.format.weight(kg)}`);
        }
        break;
      case 'limitations': {
        const limitation = data.limitation;
        if (!limitation) break;
        limitation.bodyAreas.forEach((area) =>
          tags.push(this.text(`profile.limitations.area.${area}`)),
        );
        limitation.avoidedMovements.forEach((movement) =>
          tags.push(this.text(`profile.limitations.movement.${movement}`)),
        );
        if (limitation.note) lines.push(limitation.note);
        if (limitation.activeSince && (tags.length > 0 || limitation.note))
          lines.push(
            this.text('profile.limitations.since', {
              date: this.format.date(noonOf(limitation.activeSince), 'short'),
            }),
          );
        break;
      }
      case 'preferences':
        for (const kind of PREFERENCE_KINDS) {
          const names = data.preferences
            .filter((preference) => preference.kind === kind)
            .map((preference) => this.exerciseName(preference.exerciseId));
          if (names.length > 0)
            lines.push(`${this.text(`profile.preferences.kind.${kind}`)}: ${names.join(', ')}`);
        }
        break;
      case 'notes':
        data.notes.forEach((note) =>
          lines.push(
            note.active ? note.text : `${note.text} (${this.text('profile.notes.inactive')})`,
          ),
        );
        break;
    }
    return { lines, tags };
  }

  private exerciseName(id: string): string {
    const exercise = (this.library.exercises() ?? []).find((entry) => entry.id === id);
    if (!exercise) return this.text('profile.preferences.unknown');
    return this.preferences.language() === 'de' ? exercise.nameDe : exercise.nameEn;
  }

  private liftName(slug: string): string {
    const exercise = (this.library.exercises() ?? []).find((entry) => entry.slug === slug);
    if (!exercise) return slug;
    return this.preferences.language() === 'de' ? exercise.nameDe : exercise.nameEn;
  }

  private weekday(day: number): string {
    return new Intl.DateTimeFormat(this.preferences.language(), {
      weekday: 'short',
      timeZone: 'UTC',
    }).format(new Date(Date.UTC(2026, 0, 4 + day)));
  }

  protected text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
