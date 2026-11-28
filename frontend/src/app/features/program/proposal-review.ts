import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  computed,
  inject,
  linkedSignal,
  signal,
} from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { FormatService } from '../../core/format/format.service';
import { BackStackService } from '../../core/navigation/back-stack.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { PlanService } from '../../core/plans/plan.service';
import { type ProposalDecisionError, ProgramService } from '../../core/program/program.service';
import {
  type Load,
  type ProposalChangeRecord,
  type ReviewChange,
  type ReviewDay,
  acceptedCount,
  daysLeft,
  proposalReview,
} from '../../core/program/proposal-review';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';
import { Menu, MenuItem, MenuTrigger } from '../../shared/ui/menu/menu';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { ProgramProposalPanel } from './proposal-panel';
import {
  ProposalAskSheet,
  ProposalExplanationSheet,
  ProposalRejectSheet,
  type RejectChoice,
} from './proposal-sheets';

/**
 * Bildschirm `Planvorschlag` (#108, docs/04 §5.16, Benutzerhandbuch 5.6): Art und Gültigkeit, Zusammenfassung mit
 * Zählern und ganzer Erklärung, Reiter je Trainingstag (Punkt bei Änderungen), Änderungskarten mit BISHER und NEU,
 * Grund und Erklärung und der Auswahl „Übernehmen“/„Behalten“, unveränderte Übungen zugeklappt; unten die
 * Entscheidungsleiste mit „Annehmen“ (bei Teilannahme „2 von 3 Änderungen annehmen“) und dem Menü „Ablehnen“ und
 * „Rückfrage stellen“. Tablet: BISHER und NEU nebeneinander; Desktop zusätzlich Tagesspalte mit Zählern und die
 * Erklärung dauerhaft. Tastatur (Klärung #23 Punkt 8): ←/→ wechseln zwischen den Änderungen, Leertaste schaltet die
 * Auswahl. Ohne Verbindung lesbar aus dem Spiegel, Entscheidungen gesperrt mit Grund (Klärung #23 Punkt 5).
 */
@Component({
  selector: 'gp-program-proposal-review',
  imports: [
    Button,
    Card,
    EmptyState,
    Icon,
    Menu,
    MenuItem,
    MenuTrigger,
    OnlineOnly,
    ProgramProposalPanel,
    RouterLink,
    TranslatePipe,
  ],
  templateUrl: './proposal-review.html',
  styleUrl: './proposal-review.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ProgramProposalReview {
  private readonly programs = inject(ProgramService);
  private readonly library = inject(ExerciseLibraryService);
  private readonly planService = inject(PlanService);
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);
  private readonly sheets = inject(SheetService);
  private readonly confirmService = inject(ConfirmService);
  private readonly toasts = inject(ToastService);
  private readonly router = inject(Router);
  private readonly backStack = inject(BackStackService);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);

  protected readonly offline = inject(ConnectivityService).offline;
  protected readonly proposal = this.programs.openProposal;
  /** Vorschlag in Erstellung oder fehlgeschlagen (Ziel des Chips im Chat). */
  protected readonly pending = this.programs.proposal;
  protected readonly busy = signal(false);
  /** Änderungen mit „Behalten“; ersetzt eine Rückfrage den Vorschlag, beginnt die Auswahl neu. */
  protected readonly kept = linkedSignal<string | undefined, ReadonlySet<string>>({
    source: () => this.proposal()?.id,
    computation: () => new Set(),
  });
  protected readonly selectedDay = signal(0);
  protected readonly showUnchanged = signal(false);

  private readonly names = computed(() => {
    const map = new Map<string, string>();
    const german = this.format.language() === 'de';
    for (const exercise of this.library.exercises() ?? [])
      map.set(exercise.id, (german ? exercise.nameDe : exercise.nameEn) || exercise.nameDe);
    return map;
  });

  protected readonly review = computed(() => {
    const proposal = this.proposal();
    if (!proposal) return null;
    const plans = new Map((this.planService.plans() ?? []).map((plan) => [plan.id, plan]));
    return proposalReview(proposal.proposedDays, this.programs.openChanges(), (id) =>
      plans.get(id),
    );
  });

  protected readonly day = computed<ReviewDay | null>(() => {
    const days = this.review()?.days ?? [];
    return days[Math.min(this.selectedDay(), days.length - 1)] ?? null;
  });

  protected readonly left = computed(() =>
    daysLeft(this.proposal()?.validUntil ?? null, this.programs.now().getTime()),
  );

  protected readonly accepted = computed(() =>
    acceptedCount(this.review()?.choices ?? [], this.kept()),
  );
  protected readonly total = computed(() => this.review()?.choices.length ?? 0);

  protected readonly acceptLabel = computed(() =>
    this.accepted() === this.total()
      ? this.t('programProposal.review.accept')
      : this.t('programProposal.review.acceptSome', {
          accepted: this.accepted(),
          total: this.total(),
        }),
  );

  protected readonly counts = computed(() => {
    const review = this.review();
    if (!review) return '';
    if (review.days.every((day) => day.isNew))
      return this.t('programProposal.review.countsNew', {
        days: review.days.length,
        exercises: review.days.reduce((sum, day) => sum + day.unchanged.length, 0),
      });
    const parts: string[] = [];
    const { replaced, adjusted, removed, unchanged } = review.counts;
    if (replaced) parts.push(this.t('programProposal.review.count.replaced', { count: replaced }));
    if (adjusted) parts.push(this.t('programProposal.review.count.adjusted', { count: adjusted }));
    if (removed) parts.push(this.t('programProposal.review.count.removed', { count: removed }));
    parts.push(this.t('programProposal.review.count.unchanged', { count: unchanged }));
    return parts.join(' · ');
  });

  protected name(exerciseId: string | null): string {
    if (!exerciseId) return '';
    return this.names().get(exerciseId) ?? this.t('programProposal.review.unknownExercise');
  }

  protected load(load: Load | null): string {
    if (!load) return '';
    const base =
      load.reps === null
        ? this.t('programProposal.review.loadSets', { sets: load.sets })
        : this.t('programProposal.review.load', { sets: load.sets, reps: load.reps });
    return load.weightKg === null ? base : `${base} · ${this.format.weight(load.weightKg)}`;
  }

  protected isKept(change: ProposalChangeRecord): boolean {
    return this.kept().has(change.id);
  }

  protected changesIn(day: ReviewDay): number {
    return day.isNew ? 0 : day.changes.length;
  }

  protected kindText(item: ReviewChange): string {
    if (item.change.kind === 'intensity' && item.direction)
      return this.t(`programProposal.review.kindOf.${item.direction}`);
    return this.t(`programProposal.review.kindOf.${item.change.kind}`);
  }

  protected kindIcon(item: ReviewChange): string {
    switch (item.change.kind) {
      case 'exchange':
        return 'swap';
      case 'remove':
        return 'minus';
      default:
        return item.direction === 'down' ? 'arrow-down' : 'arrow-up';
    }
  }

  /** Screenreader-Text je Karte: alte Übung, neue Übung, Grund, Erklärung, Auswahl (docs/04 §5.16). */
  protected cardLabel(item: ReviewChange): string {
    const before = item.before
      ? `${this.name(item.before.exerciseId)}, ${this.load(item.before)}`
      : '';
    const after = item.after ? `${this.name(item.after.exerciseId)}, ${this.load(item.after)}` : '';
    return this.t('programProposal.review.cardLabel', {
      kind: this.kindText(item),
      before,
      after: after || this.t('programProposal.review.removedTarget'),
      reason: this.t(`programProposal.reason.${item.change.reason}`),
      explanation: item.change.explanation,
      choice: this.t(
        this.isKept(item.change)
          ? 'programProposal.review.keepChosen'
          : 'programProposal.review.takeChosen',
      ),
    });
  }

  protected choose(change: ProposalChangeRecord, keep: boolean): void {
    const next = new Set(this.kept());
    if (keep) next.add(change.id);
    else next.delete(change.id);
    this.kept.set(next);
  }

  protected selectDay(index: number): void {
    this.selectedDay.set(index);
    this.showUnchanged.set(false);
  }

  /** Reiter: Pfeiltasten, Pos1 und Ende (WAI-ARIA Tabs). */
  protected onTabKey(event: KeyboardEvent, index: number): void {
    const count = this.review()?.days.length ?? 0;
    const moves: Record<string, number> = {
      ArrowRight: index + 1,
      ArrowLeft: index - 1,
      ArrowDown: index + 1,
      ArrowUp: index - 1,
      Home: 0,
      End: count - 1,
    };
    if (!(event.key in moves) || count === 0) return;
    event.preventDefault();
    const next = (moves[event.key] + count) % count;
    this.selectDay(next);
    queueMicrotask(() =>
      this.host.nativeElement.querySelectorAll<HTMLElement>('[role="tab"]')[next]?.focus(),
    );
  }

  /** Karten: ←/→ (und ↑/↓) wechseln, Leertaste schaltet zwischen „Übernehmen“ und „Behalten“. */
  protected onCardKey(event: KeyboardEvent, change: ProposalChangeRecord): void {
    if (event.target !== event.currentTarget) return;
    const cards = [...this.host.nativeElement.querySelectorAll<HTMLElement>('[data-change-card]')];
    const index = cards.indexOf(event.currentTarget as HTMLElement);
    if (event.key === ' ' || event.key === 'Spacebar') {
      event.preventDefault();
      this.choose(change, !this.isKept(change));
      return;
    }
    const step =
      event.key === 'ArrowRight' || event.key === 'ArrowDown'
        ? 1
        : event.key === 'ArrowLeft' || event.key === 'ArrowUp'
          ? -1
          : 0;
    if (step === 0 || cards.length === 0) return;
    event.preventDefault();
    cards[(index + step + cards.length) % cards.length]?.focus();
  }

  protected openExplanation(): void {
    const text = this.proposal()?.explanation ?? '';
    this.sheets.open(ProposalExplanationSheet, {
      label: this.t('programProposal.review.explanationTitle'),
      data: text,
    });
  }

  async accept(acknowledge = false): Promise<void> {
    const proposal = this.proposal();
    if (!proposal || this.busy()) return;
    this.busy.set(true);
    try {
      const partial = this.accepted() < this.total();
      const result = await this.programs.acceptProposal(proposal.id, [...this.kept()], acknowledge);
      if (result.ok) {
        await this.done(
          partial ? 'programProposal.review.acceptedSome' : 'programProposal.review.accepted',
        );
        return;
      }
      if (result.error.kind === 'manualChanges' && !acknowledge) {
        this.busy.set(false);
        const confirmed = await this.confirmService.confirm({
          title: this.t('programProposal.review.manual.title'),
          message: this.t('programProposal.review.manual.message', { count: result.error.count }),
          confirmLabel: this.t('programProposal.review.manual.confirm'),
        });
        if (confirmed) await this.accept(true);
        return;
      }
      this.fail(result.error);
    } finally {
      this.busy.set(false);
    }
  }

  async reject(): Promise<void> {
    const proposal = this.proposal();
    if (!proposal || this.busy()) return;
    const choice = await this.sheets.open<RejectChoice>(ProposalRejectSheet, {
      label: this.t('programProposal.reject.title'),
    }).result;
    if (!choice) return;
    this.busy.set(true);
    try {
      const result = await this.programs.rejectProposal(proposal.id, choice.reasons, choice.text);
      if (result.ok) await this.done('programProposal.review.rejected');
      else this.fail(result.error);
    } finally {
      this.busy.set(false);
    }
  }

  async ask(): Promise<void> {
    const proposal = this.proposal();
    if (!proposal || this.busy()) return;
    const text = await this.sheets.open<string>(ProposalAskSheet, {
      label: this.t('programProposal.ask.title'),
    }).result;
    if (!text) return;
    this.busy.set(true);
    try {
      const result = await this.programs.askAboutProposal(proposal.id, text);
      if (result.ok) await this.done('programProposal.review.asked');
      else this.fail(result.error);
    } finally {
      this.busy.set(false);
    }
  }

  private async done(message: string): Promise<void> {
    this.toasts.show(this.t(message));
    await this.backStack.beforeNavigation();
    await this.router.navigateByUrl('/program');
  }

  private fail(error: ProposalDecisionError): void {
    if (error.kind === 'mix') {
      const change = this.review()?.choices.find((c) => c.id === error.changeId);
      const day = this.review()?.days.findIndex((d) =>
        d.changes.some((c) => c.change.id === error.changeId),
      );
      if (day !== undefined && day >= 0) this.selectDay(day);
      this.toasts.show(
        this.t(
          `programProposal.review.error.mix.${error.problem === 'duplicate' ? 'duplicate' : 'emptyDay'}`,
          {
            name: this.name(change?.newExerciseId ?? change?.oldExerciseId ?? null),
          },
        ),
      );
      return;
    }
    this.toasts.show(this.t(`programProposal.review.error.${error.kind}`));
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
