import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  effect,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import type { Gym } from '../../core/gyms/gym';
import { CurrentGymService } from '../../core/gyms/current-gym.service';
import { type GymHit, GymStore } from '../../core/gyms/gym.service';
import { CURRENT_LOCATION, type OneTimeLocation } from '../../core/gyms/location';
import { BackStackService } from '../../core/navigation/back-stack.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { SyncService } from '../../core/offline/sync.service';
import { ONBOARDING_LIMITS } from '../../core/onboarding/onboarding';
import {
  EMPTY_PROFILE,
  EXPERIENCE_LEVELS,
  type ExperienceLevel,
  FITNESS_GOALS,
  type FitnessGoal,
} from '../../core/profile/profile';
import { ProfileService } from '../../core/profile/profile.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Chip } from '../../shared/ui/chip/chip';
import { Field, Input } from '../../shared/ui/form/field';
import { NumberInput } from '../../shared/ui/number-input/number-input';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { HomegymNewSheet } from '../gyms/homegym-new-sheet';
import { ProposalRequestFlow } from '../program/proposal-flow';

export const FORM_STEPS = ['goal', 'experience', 'time', 'gym', 'detection', 'done'] as const;
export type FormStep = (typeof FORM_STEPS)[number];

/** Entprellung der Gym-Suche. */
const SEARCH_DEBOUNCE_MS = 250;

/**
 * Screen `ErstgespraechFormular` (#112, FA-ONB-15, FA-ONB-16): ein Schritt pro Bildschirm mit großen Auswahlkarten
 * für Ziel und Erfahrung, Zahlenwählern für Tage und Dauer, Gym-Auswahl (festes Gym oder Anbieter, Suche, „In der
 * Nähe“, „Gym anlegen“, „Homegym anlegen“) und der Frage zur automatischen Gym-Erkennung; unten „Weiter“ und klein
 * „Überspringen“. Schreibt dieselben Felder wie das Gespräch über die Warteschlange (Herkunft „Formular“) und geht
 * offline; den Vorschlag fordert die Person an, sobald sie online ist.
 */
@Component({
  selector: 'gp-onboarding-form',
  imports: [Button, Chip, Field, Icon, Input, NumberInput, RouterLink, TranslatePipe],
  template: `
    <div class="form">
      <div class="head">
        <h2 class="title">{{ 'onboarding.form.title' | translate }}</h2>
        <p class="step" data-testid="onboarding-form-step">
          {{ 'onboarding.form.step' | translate: { index: index() + 1, count: steps.length } }}
        </p>
      </div>

      @switch (step()) {
        @case ('goal') {
          <fieldset class="cards">
            <legend class="question">{{ 'onboarding.form.goal' | translate }}</legend>
            @for (goal of goals; track goal) {
              <button
                type="button"
                class="card"
                [class.selected]="goal === mainGoal()"
                [attr.aria-pressed]="goal === mainGoal()"
                (click)="mainGoal.set(goal)"
              >
                {{ 'profile.goal.value.' + goal | translate }}
              </button>
            }
          </fieldset>
        }
        @case ('experience') {
          <fieldset class="cards">
            <legend class="question">{{ 'onboarding.form.experience' | translate }}</legend>
            @for (level of levels; track level) {
              <button
                type="button"
                class="card"
                [class.selected]="level === experience()"
                [attr.aria-pressed]="level === experience()"
                (click)="experience.set(level)"
              >
                <span class="card-title">{{
                  'profile.experience.value.' + level | translate
                }}</span>
                <span class="card-text">{{ 'onboarding.form.level.' + level | translate }}</span>
              </button>
            }
          </fieldset>
        }
        @case ('time') {
          <p class="question">{{ 'onboarding.form.time' | translate }}</p>
          <gp-number-input
            data-testid="onboarding-form-days"
            [label]="'onboarding.field.days_per_week' | translate"
            [unit]="'onboarding.form.daysUnit' | translate"
            [min]="limits.days.min"
            [max]="limits.days.max"
            [(value)]="days"
          />
          <gp-number-input
            data-testid="onboarding-form-minutes"
            [label]="'onboarding.field.session_minutes' | translate"
            [unit]="'onboarding.form.minutesUnit' | translate"
            [min]="limits.minutes.min"
            [max]="limits.minutes.max"
            [step]="5"
            [(value)]="minutes"
          />
        }
        @case ('gym') {
          <p class="question">{{ 'onboarding.form.gym' | translate }}</p>
          @if (chosen(); as label) {
            <p class="chosen" role="status" data-testid="onboarding-form-gym-chosen">
              <gp-icon name="check" />{{ label }}
            </p>
          }
          <div class="search" role="search">
            <gp-field class="query" [label]="'onboarding.form.gymSearch' | translate">
              <input
                gpInput
                type="search"
                autocomplete="off"
                data-testid="onboarding-form-gym-search"
                [value]="query()"
                (input)="typed($any($event.target).value)"
              />
            </gp-field>
            <button
              gpChip
              type="button"
              [selected]="near() !== null"
              [disabled]="locating()"
              (click)="toggleNearby()"
            >
              <gp-icon name="target" />{{ 'gyms.search.nearby' | translate }}
            </button>
          </div>
          @if (offlineSearch()) {
            <p class="hint" role="status">{{ 'gyms.search.offline' | translate }}</p>
          }
          @if (hits().length > 0) {
            <ul class="hits" role="list" [attr.aria-label]="'gyms.search.results' | translate">
              @for (hit of hits(); track hit.gym.id) {
                <li class="hit">
                  <span class="hit-name">{{ hit.gym.name }}</span>
                  <span class="hit-place">{{ place(hit.gym) }}</span>
                  <span class="hit-actions">
                    <button gpButton="secondary" type="button" (click)="chooseGym(hit.gym)">
                      {{ 'onboarding.form.fixedGym' | translate }}
                    </button>
                    @if (hit.gym.providerId) {
                      <button gpButton="text" type="button" (click)="chooseProvider(hit.gym)">
                        {{
                          'onboarding.form.provider'
                            | translate: { provider: hit.gym.providerName ?? hit.gym.name }
                        }}
                      </button>
                    }
                  </span>
                </li>
              }
            </ul>
          }
          <div class="links">
            <a gpButton="text" routerLink="/gyms/new">
              <gp-icon name="plus" />{{ 'gyms.search.add' | translate }}
            </a>
            <button gpButton="text" type="button" (click)="addHome()">
              <gp-icon name="home" />{{ 'gyms.home.add' | translate }}
            </button>
          </div>
        }
        @case ('detection') {
          <fieldset class="cards">
            <legend class="question">{{ 'onboarding.form.detection' | translate }}</legend>
            <p class="hint">{{ 'onboarding.form.detectionHint' | translate }}</p>
            <button
              type="button"
              class="card"
              [class.selected]="detection() === true"
              [attr.aria-pressed]="detection() === true"
              (click)="detection.set(true)"
            >
              {{ 'onboarding.form.detectionYes' | translate }}
            </button>
            <button
              type="button"
              class="card"
              [class.selected]="detection() === false"
              [attr.aria-pressed]="detection() === false"
              (click)="detection.set(false)"
            >
              {{ 'onboarding.form.detectionNo' | translate }}
            </button>
          </fieldset>
        }
        @case ('done') {
          <div class="done" data-testid="onboarding-form-done">
            <p class="question">{{ 'onboarding.form.done' | translate }}</p>
            @if (online()) {
              <p class="hint">{{ 'onboarding.form.doneOnline' | translate }}</p>
              <button
                gpButton
                type="button"
                data-testid="onboarding-form-request"
                [disabled]="flow.busy()"
                (click)="request()"
              >
                <gp-icon name="sparkle" />{{ 'onboarding.form.request' | translate }}
              </button>
            } @else {
              <p class="hint" data-testid="onboarding-form-offline">
                {{ 'onboarding.form.doneOffline' | translate }}
              </p>
            }
            <a gpButton="secondary" routerLink="/profile">{{
              'onboarding.form.profile' | translate
            }}</a>
          </div>
        }
      }

      @if (step() !== 'done') {
        <div class="bottom">
          <button
            gpButton
            type="button"
            data-testid="onboarding-form-next"
            [disabled]="!canNext()"
            (click)="next()"
          >
            {{ 'onboarding.form.next' | translate }}
          </button>
          <button gpButton="text" type="button" class="skip" (click)="skip()">
            {{ 'onboarding.form.skip' | translate }}
          </button>
          @if (index() > 0) {
            <button gpButton="text" type="button" (click)="back()">
              {{ 'onboarding.form.back' | translate }}
            </button>
          }
        </div>
      }
    </div>
  `,
  styles: `
    .form {
      display: grid;
      gap: var(--gp-space-5);
      max-width: 40rem;
    }
    .head {
      display: grid;
      gap: var(--gp-space-1);
    }
    .title {
      margin: 0;
      font: var(--gp-text-title-l);
      color: var(--gp-color-text-strong);
    }
    .step,
    .hint {
      margin: 0;
      color: var(--gp-color-text-secondary);
    }
    .question {
      margin: 0 0 var(--gp-space-2);
      padding: 0;
      font: var(--gp-text-title-m);
      color: var(--gp-color-text-strong);
    }
    .cards {
      display: grid;
      gap: var(--gp-space-3);
      margin: 0;
      padding: 0;
      border: 0;
    }
    .card {
      display: grid;
      gap: var(--gp-space-1);
      min-height: 56px;
      padding: var(--gp-space-4);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface);
      color: var(--gp-color-text);
      font: var(--gp-text-body);
      text-align: start;
      cursor: pointer;

      &.selected {
        border-color: var(--gp-color-action);
        background: var(--gp-color-action-tint);
      }
    }
    .card-title {
      font-weight: 700;
    }
    .card-text {
      font: var(--gp-text-body-s);
      color: var(--gp-color-text-secondary);
    }
    .search {
      display: flex;
      flex-wrap: wrap;
      align-items: end;
      gap: var(--gp-space-3);
    }
    .query {
      flex: 1;
      min-width: 14rem;
    }
    .chosen {
      display: flex;
      align-items: center;
      gap: var(--gp-space-2);
      margin: 0;
      color: var(--gp-color-ai-text);
    }
    .hits {
      display: grid;
      gap: var(--gp-space-3);
    }
    .hit {
      display: grid;
      gap: var(--gp-space-1);
      padding: var(--gp-space-3);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface);
      box-shadow: inset 0 0 0 1px var(--gp-color-outline);
    }
    .hit-name {
      font-weight: 700;
    }
    .hit-place {
      font: var(--gp-text-body-s);
      color: var(--gp-color-text-secondary);
    }
    .hit-actions,
    .links,
    .bottom {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--gp-space-3);
    }
    .done {
      display: grid;
      gap: var(--gp-space-3);
      justify-items: start;
    }
    .skip {
      font: var(--gp-text-body-s);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class OnboardingForm {
  private readonly profiles = inject(ProfileService);
  private readonly gyms = inject(GymStore);
  private readonly currentGym = inject(CurrentGymService);
  private readonly locate = inject(CURRENT_LOCATION);
  private readonly sheets = inject(SheetService);
  private readonly router = inject(Router);
  private readonly backStack = inject(BackStackService);
  private readonly translate = inject(TranslateService);
  protected readonly flow = inject(ProposalRequestFlow);
  private readonly sync = inject(SyncService);
  protected readonly online = inject(ConnectivityService).online;

  protected readonly steps = FORM_STEPS;
  protected readonly goals = FITNESS_GOALS;
  protected readonly levels = EXPERIENCE_LEVELS;
  protected readonly limits = ONBOARDING_LIMITS;

  private readonly start = untracked(() => this.profiles.profile() ?? EMPTY_PROFILE);
  protected readonly index = signal(0);
  protected readonly step = computed<FormStep>(() => FORM_STEPS[this.index()]);
  protected readonly mainGoal = signal<FitnessGoal | null>(this.start.mainGoal);
  protected readonly experience = signal<ExperienceLevel | null>(this.start.experience);
  protected readonly days = signal(this.start.daysPerWeek ?? 3);
  protected readonly minutes = signal(this.start.sessionMinutes ?? 60);
  protected readonly detection = signal<boolean | null>(
    untracked(() => this.currentGym.consent()) ? true : null,
  );

  protected readonly query = signal('');
  protected readonly near = signal<OneTimeLocation | null>(null);
  protected readonly locating = signal(false);
  private readonly result = signal<{ hits: readonly GymHit[]; offline: boolean } | null>(null);
  protected readonly hits = computed(() => this.result()?.hits ?? []);
  protected readonly offlineSearch = computed(() => this.result()?.offline ?? false);
  private readonly picked = signal<string | null>(null);
  private timer?: ReturnType<typeof setTimeout>;
  private searchRequest = 0;

  /** Gewähltes festes Gym oder Anbieter. */
  protected readonly chosen = computed(() => {
    const picked = this.picked();
    if (picked) return picked;
    const home = this.gyms.homeGymId();
    if (home) return this.gyms.mirrored(home)?.name ?? null;
    const provider = this.gyms.providerId();
    if (provider) {
      const gym = this.gyms.gyms().find((entry) => entry.providerId === provider);
      return gym
        ? this.t('onboarding.form.provider', { provider: gym.providerName ?? gym.name })
        : null;
    }
    return null;
  });

  protected readonly canNext = computed(() => {
    switch (this.step()) {
      case 'goal':
        return this.mainGoal() !== null;
      case 'experience':
        return this.experience() !== null;
      case 'detection':
        return this.detection() !== null;
      default:
        return true;
    }
  });

  constructor() {
    inject(DestroyRef).onDestroy(() => clearTimeout(this.timer));
    // Der Spiegel ist beim direkten Aufruf (Neuladen, Link) oft noch nicht gelesen: Vorhandene Angaben übernehmen,
    // sobald sie da sind, statt Tage und Dauer mit den Vorgaben zu überschreiben. Nur, solange die Person den Wert
    // noch nicht selbst gesetzt hat (Ziel und Erfahrung leer, Zeit-Schritt noch nicht erreicht).
    let seeded = this.start !== EMPTY_PROFILE;
    effect(() => {
      const profile = this.profiles.profile();
      if (seeded || !profile) return;
      seeded = true;
      untracked(() => {
        if (this.mainGoal() === null) this.mainGoal.set(profile.mainGoal);
        if (this.experience() === null) this.experience.set(profile.experience);
        if (this.index() < FORM_STEPS.indexOf('time')) {
          if (profile.daysPerWeek !== null) this.days.set(profile.daysPerWeek);
          if (profile.sessionMinutes !== null) this.minutes.set(profile.sessionMinutes);
        }
      });
    });
    effect(() => {
      const consent = this.currentGym.consent();
      untracked(() => {
        if (consent && this.detection() === null && this.index() < FORM_STEPS.indexOf('detection'))
          this.detection.set(true);
      });
    });
  }

  protected async next(): Promise<void> {
    if (!this.canNext()) return;
    await this.save();
    this.index.update((index) => Math.min(FORM_STEPS.length - 1, index + 1));
  }

  protected skip(): void {
    this.index.update((index) => Math.min(FORM_STEPS.length - 1, index + 1));
  }

  protected back(): void {
    this.index.update((index) => Math.max(0, index - 1));
  }

  /** Erster Vorschlag wie „Programm erstellen lassen“ (#107): Gym bestätigen, anfordern, dann zum Programm. */
  protected async request(): Promise<void> {
    // Die Angaben aus dem Formular liegen vielleicht noch in der Warteschlange (offline ausgefüllt, gebündelter
    // Abgleich): erst abgleichen, damit der Vorschlag mit ihnen rechnet
    await this.sync.sync().catch(() => undefined);
    if (await this.flow.start('initial')) await this.router.navigateByUrl('/program/proposal');
  }

  protected typed(value: string): void {
    this.query.set(value);
    this.schedule();
  }

  protected async toggleNearby(): Promise<void> {
    if (this.near()) {
      this.near.set(null);
      this.schedule();
      return;
    }
    this.locating.set(true);
    try {
      this.near.set(await this.locate());
    } catch {
      this.near.set(null);
    } finally {
      this.locating.set(false);
    }
    this.schedule();
  }

  protected async chooseGym(gym: Gym): Promise<void> {
    await this.gyms.setHomeGym(gym.id);
    this.picked.set(gym.name);
  }

  protected async chooseProvider(gym: Gym): Promise<void> {
    await this.gyms.setProvider(gym.providerId);
    this.picked.set(this.t('onboarding.form.provider', { provider: gym.providerName ?? gym.name }));
  }

  protected async addHome(): Promise<void> {
    const name = await this.sheets.open<string>(HomegymNewSheet, {
      label: this.t('gyms.home.newTitle'),
    }).result;
    if (!name) return;
    const id = await this.gyms.createHome(name);
    await this.gyms.setHomeGym(id);
    this.picked.set(name);
    await this.backStack.beforeNavigation();
  }

  protected place(gym: Gym): string {
    return [gym.address, gym.city].filter(Boolean).join(', ');
  }

  /** Schreibt den aktuellen Schritt (Profil mit Herkunft „Formular“, Gym-Erkennung auf dem Gerät). */
  private async save(): Promise<void> {
    switch (this.step()) {
      case 'goal':
        await this.profiles.saveProfile({ mainGoal: this.mainGoal() }, { origin: 'form' });
        return;
      case 'experience':
        await this.profiles.saveProfile({ experience: this.experience() }, { origin: 'form' });
        return;
      case 'time':
        await this.profiles.saveProfile(
          { daysPerWeek: this.days(), sessionMinutes: this.minutes() },
          { origin: 'form' },
        );
        return;
      case 'detection': {
        const on = this.detection();
        if (on !== null && on !== this.currentGym.consent())
          void this.currentGym.setConsent(on).catch(() => undefined);
        return;
      }
      default:
        return;
    }
  }

  private schedule(): void {
    clearTimeout(this.timer);
    const query = this.query().trim();
    const near = this.near();
    if (!query && !near) {
      this.result.set(null);
      return;
    }
    this.timer = setTimeout(() => void this.search(query, near), SEARCH_DEBOUNCE_MS);
  }

  private async search(query: string, near: OneTimeLocation | null): Promise<void> {
    const request = ++this.searchRequest;
    try {
      const result =
        !query && near ? await this.gyms.nearby(near) : await this.gyms.search(query, near);
      if (request === this.searchRequest) this.result.set(result);
    } catch {
      if (request === this.searchRequest) this.result.set({ hits: [], offline: true });
    }
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
