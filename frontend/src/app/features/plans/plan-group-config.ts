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
import { Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { FormatService } from '../../core/format/format.service';
import { NumberPipe } from '../../core/format/format.pipes';
import type { Plan, PlanExercise, PlanGroupType } from '../../core/plans/plan';
import {
  GROUP_MAIN,
  MAX_REST_AFTER_SECONDS,
  configureGroup,
  dissolveGroup,
  groupParam,
  shapeGroupParams,
  type GroupParams,
} from '../../core/plans/plan-groups';
import { PlanService, normalizeDraft } from '../../core/plans/plan.service';
import { Icon } from '../../shared/icon/icon';
import { ActionBar } from '../../shared/ui/action-bar/action-bar';
import { Button } from '../../shared/ui/button/button';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';
import { NumberInput } from '../../shared/ui/number-input/number-input';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { GroupTypeSheet, type GroupTypeSheetData } from './group-type-sheet';
import { planMinutes } from './plan-list';

/** Wartezeit nach der letzten Änderung, bevor lokal gespeichert wird. */
const SAVE_DELAY_MS = 600;

/**
 * Gruppen-Konfigurator (#61, Screen `Konfigurator`, FA-TYPE-10, FA-TYPE-11): Art der Gruppe (Sheet), Runden bei
 * Supersatz und Zirkel, Zeitfenster bei AMRAP, Minuten bei EMOM, Pause nach der Gruppe statt nach jeder Übung. Die
 * Zielwerte je Übung stehen in deren Konfigurator (Link je Übung). Änderungen gelten für alle Übungen der Gruppe und
 * speichern sofort lokal und über die Warteschlange; „Gruppe auflösen“ behält alle Sätze.
 */
@Component({
  selector: 'gp-plan-group-config',
  imports: [
    ActionBar,
    Button,
    EmptyState,
    Icon,
    NumberInput,
    NumberPipe,
    RouterLink,
    TranslatePipe,
  ],
  template: `
    @switch (state()) {
      @case ('loading') {
        <p class="hint" role="status">{{ 'plans.group.config.loading' | translate }}</p>
      }
      @case ('missing') {
        <gp-empty-state
          icon="plans"
          [title]="'plans.group.config.notFoundTitle' | translate"
          [text]="'plans.group.config.notFoundText' | translate"
        >
          <a gpButton gpEmptyAction [routerLink]="backLink()">
            {{ 'plans.config.toPlan' | translate }}
          </a>
        </gp-empty-state>
      }
      @default {
        <header class="head">
          <h2 class="title" data-testid="group-title">
            {{ 'plans.group.type.' + type() | translate }}
          </h2>
          <p class="hint">{{ 'plans.group.explain.' + type() | translate }}</p>
        </header>

        <button
          class="type"
          type="button"
          aria-haspopup="dialog"
          data-testid="group-type"
          (click)="chooseType()"
        >
          <span>
            <span class="type-label">{{
              ('plans.group.config.type' | translate) + ' '
            }}</span><strong>{{ 'plans.group.type.' + type() | translate }}</strong>
          </span>
          <gp-icon name="chevron-down" />
        </button>

        <div class="values">
          @switch (type()) {
            @case ('amrap') {
              <gp-number-input
                data-testid="group-time-cap"
                [label]="'plans.group.config.timeCap' | translate"
                [unit]="'plans.group.config.minutesUnit' | translate"
                [value]="timeCapMinutes()"
                [min]="1"
                [max]="maxTimeCapMinutes"
                (valueChange)="setParam('timeCapSeconds', $event * 60)"
              />
            }
            @case ('emom') {
              <gp-number-input
                data-testid="group-minutes"
                [label]="'plans.group.config.minutes' | translate"
                [unit]="'plans.group.config.minutesUnit' | translate"
                [value]="param('minutes')"
                [min]="main().min"
                [max]="main().max"
                (valueChange)="setParam('minutes', $event)"
              />
            }
            @default {
              <gp-number-input
                data-testid="group-rounds"
                [label]="'plans.group.config.rounds' | translate"
                [unit]="'plans.group.config.roundsUnit' | translate"
                [value]="param('rounds')"
                [min]="main().min"
                [max]="main().max"
                (valueChange)="setParam('rounds', $event)"
              />
            }
          }
          <gp-number-input
            data-testid="group-rest"
            format="duration"
            [label]="'plans.group.config.restAfter' | translate"
            [unit]="'plans.group.config.restUnit' | translate"
            [value]="param('restAfterSeconds')"
            [step]="15"
            [max]="maxRest"
            (valueChange)="setParam('restAfterSeconds', $event)"
          />
        </div>

        <section class="members" aria-labelledby="group-members">
          <h3 id="group-members" class="label">{{ 'plans.group.config.members' | translate }}</h3>
          <p class="hint">{{ 'plans.group.targets.' + type() | translate }}</p>
          <ol class="list">
            @for (member of members(); track member.id; let i = $index) {
              <li>
                <a class="member" [routerLink]="['/plans', id(), 'exercise', member.id]">
                  <span class="badge" aria-hidden="true">{{ i + 1 }}</span>
                  <span class="text">
                    <span class="name">{{ exerciseName(member) }}</span>
                    <span class="summary">{{
                      (member.sets.length === 1
                        ? 'plans.edit.sets.countOne'
                        : 'plans.edit.sets.count'
                      ) | translate: { sets: member.sets.length }
                    }}</span>
                    <span class="gp-sr-only">{{
                      'plans.group.config.targetsLink' | translate
                    }}</span>
                  </span>
                  <gp-icon name="chevron-right" />
                </a>
              </li>
            }
          </ol>
        </section>

        <p class="hint" role="status" data-testid="group-duration">
          {{ 'plans.config.duration' | translate: { minutes: minutes() | gpNumber } }}
        </p>

        <button
          gpButton="secondary"
          type="button"
          class="dissolve"
          data-testid="group-dissolve"
          (click)="dissolve()"
        >
          {{ 'plans.group.dissolve' | translate }}
        </button>

        <gp-action-bar class="save">
          <button gpButton type="button" data-testid="group-save" (click)="save()">
            {{ 'plans.group.config.save' | translate }}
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
      max-width: 720px;
      padding-bottom: calc(var(--gp-space-8) * 2);
    }

    .head {
      display: grid;
      gap: var(--gp-space-2);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .hint,
    .type-label,
    .summary {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .type {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: var(--gp-space-2);
      min-height: 56px;
      padding: 0 var(--gp-space-4);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface);
      color: var(--gp-color-text);
      font: var(--gp-text-body);
      text-align: start;
      cursor: pointer;
    }

    .values {
      display: grid;
      gap: var(--gp-space-3);
    }

    .members {
      display: grid;
      gap: var(--gp-space-2);
    }

    .label {
      color: var(--gp-color-action-text);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .list {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0 0 0 var(--gp-space-2);
      border-left: 3px solid var(--gp-color-action);
      list-style: none;
    }

    .member {
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
      min-height: 64px;
      padding: 0 var(--gp-space-3);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface);
      color: var(--gp-color-text);
      text-decoration: none;
    }

    .badge {
      display: grid;
      flex: none;
      place-items: center;
      width: 32px;
      height: 32px;
      border-radius: var(--gp-radius-s);
      background: var(--gp-color-action-tint);
      color: var(--gp-color-action-text);
      font-weight: 700;
    }

    .text {
      display: grid;
      flex: 1;
      min-width: 0;
    }

    .name {
      overflow: hidden;
      font-weight: 600;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    .dissolve {
      justify-self: start;
    }

    @include bp.from(bp.$medium) {
      .values {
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
export class PlanGroupConfig {
  /** Plan-ID und Gruppen-ID aus der Route. */
  readonly id = input('');
  readonly groupId = input('');

  private readonly plans = inject(PlanService);
  private readonly library = inject(ExerciseLibraryService);
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);
  private readonly sheets = inject(SheetService);
  private readonly toasts = inject(ToastService);
  private readonly announcer = inject(LiveAnnouncer);
  private readonly router = inject(Router);

  protected readonly maxRest = MAX_REST_AFTER_SECONDS;
  protected readonly maxTimeCapMinutes = GROUP_MAIN.amrap.max / 60;

  protected readonly state = signal<'loading' | 'missing' | 'ready'>('loading');
  /** Alle Übungen des Plans mit dem bearbeiteten Stand der Gruppe. */
  private readonly exercises = signal<readonly PlanExercise[]>([]);

  protected readonly backLink = computed(() => ['/plans', this.id()]);
  protected readonly members = computed(() =>
    this.exercises().filter((exercise) => exercise.groupId === this.groupId()),
  );
  protected readonly type = computed<PlanGroupType>(
    () => this.members()[0]?.groupType ?? 'superset',
  );
  protected readonly params = computed<GroupParams>(
    () => (this.members()[0]?.groupParams ?? {}) as GroupParams,
  );
  protected readonly main = computed(() => GROUP_MAIN[this.type()]);
  protected readonly timeCapMinutes = computed(() =>
    Math.round(groupParam(this.params(), 'timeCapSeconds') / 60),
  );
  protected readonly minutes = computed(() => planMinutes({ exercises: this.exercises() }));

  private readonly byId = computed(
    () => new Map((this.library.exercises() ?? []).map((exercise) => [exercise.id, exercise])),
  );

  private saveTimer: ReturnType<typeof setTimeout> | null = null;
  private saving: Promise<void> = Promise.resolve();
  private writes = 0;
  private lastStored: string | null = null;

  constructor() {
    effect(() => {
      const id = this.id();
      const groupId = this.groupId();
      untracked(() => void this.load(id, groupId));
    });
    // Änderungen aus der Synchronisation übernehmen, solange hier nichts ungespeichert ist
    effect(() => {
      const stored = this.plans.plans()?.find((plan) => plan.id === this.id());
      if (stored && this.state() === 'ready') untracked(() => this.adopt(stored));
    });
    inject(DestroyRef).onDestroy(() => void this.flush());
    void this.library.refresh();
  }

  protected param(key: keyof GroupParams): number {
    return groupParam(this.params(), key);
  }

  protected exerciseName(exercise: PlanExercise): string {
    const found = this.byId().get(exercise.exerciseId);
    if (!found) return this.text('plans.edit.unknownExercise');
    return this.format.language() === 'de' ? found.nameDe : found.nameEn;
  }

  protected setParam(key: keyof GroupParams, value: number): void {
    this.change(this.type(), { ...this.params(), [key]: value });
  }

  protected async chooseType(): Promise<void> {
    const handle = this.sheets.open<PlanGroupType, GroupTypeSheetData>(GroupTypeSheet, {
      label: this.text('plans.group.typeSheet.title'),
      data: { count: this.members().length, current: this.type() },
    });
    const type = await handle.result;
    if (!type || type === this.type()) return;
    // Pause nach der Gruppe bleibt, der Hauptwert beginnt mit dem Startwert der neuen Art
    this.change(type, { restAfterSeconds: this.params().restAfterSeconds });
    void this.announcer.announce(
      this.text('plans.group.config.typeChanged', {
        type: this.text(`plans.group.type.${type}`),
      }),
    );
  }

  /** „Gruppe auflösen“: Übungen bleiben mit allen Sätzen, zurück zum Plan. */
  protected async dissolve(): Promise<void> {
    if (this.saveTimer) clearTimeout(this.saveTimer);
    this.saveTimer = null;
    const groupId = this.groupId();
    const type = this.type();
    this.writes++;
    this.saving = this.saving
      .then(async () => {
        const plan = await this.plans.get(this.id());
        if (!plan) return;
        await this.plans.update(this.id(), {
          ...this.draftOf(plan),
          exercises: dissolveGroup(plan.exercises, groupId),
        });
      })
      .catch(() => undefined)
      .finally(() => this.writes--);
    await this.saving;
    this.state.set('missing');
    this.toasts.show(
      this.text('plans.group.dissolved', { group: this.text(`plans.group.type.${type}`) }),
    );
    await this.router.navigate(this.backLink());
  }

  protected async save(): Promise<void> {
    await this.flush();
    this.toasts.show(this.text('plans.group.config.saved'));
    await this.router.navigate(this.backLink());
  }

  protected flush(): Promise<void> {
    if (this.saveTimer) clearTimeout(this.saveTimer);
    this.saveTimer = null;
    const members = this.members();
    if (members.length === 0 || this.state() !== 'ready') return this.saving;
    const groupId = this.groupId();
    const type = this.type();
    const params = this.params();
    this.writes++;
    this.saving = this.saving
      .then(async () => {
        const plan = await this.plans.get(this.id());
        if (!plan || !plan.exercises.some((exercise) => exercise.groupId === groupId)) return;
        // Andere Übungen und Sätze aus dem aktuellen Stand, nur Art und Parameter der Gruppe setzen
        await this.plans.update(this.id(), {
          ...this.draftOf(plan),
          exercises: configureGroup(plan.exercises, groupId, type, params),
        });
      })
      .catch(() => undefined)
      .finally(() => this.writes--);
    return this.saving;
  }

  private change(type: PlanGroupType, params: GroupParams): void {
    this.exercises.set(
      configureGroup(this.exercises(), this.groupId(), type, shapeGroupParams(type, params)),
    );
    if (this.saveTimer) clearTimeout(this.saveTimer);
    this.saveTimer = setTimeout(() => void this.flush(), SAVE_DELAY_MS);
  }

  private draftOf(plan: Plan) {
    return {
      name: plan.name,
      description: plan.description,
      tags: plan.tags,
      archived: plan.archived,
    };
  }

  private async load(id: string, groupId: string): Promise<void> {
    this.state.set('loading');
    const plan = await this.plans.get(id);
    if (!plan || !plan.exercises.some((exercise) => exercise.groupId === groupId)) {
      this.state.set('missing');
      return;
    }
    this.lastStored = JSON.stringify(normalizeDraft(plan));
    this.exercises.set(plan.exercises);
    this.state.set('ready');
  }

  private adopt(stored: Plan): void {
    const snapshot = JSON.stringify(normalizeDraft(stored));
    if (snapshot === this.lastStored) return;
    this.lastStored = snapshot;
    const pending = this.saveTimer !== null || this.writes > 0;
    if (pending) return;
    if (!stored.exercises.some((exercise) => exercise.groupId === this.groupId())) {
      // Auf einem anderen Gerät aufgelöst
      this.state.set('missing');
      return;
    }
    this.exercises.set(stored.exercises);
  }

  private text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
