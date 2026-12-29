import { HttpErrorResponse } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  computed,
  inject,
  input,
  signal,
} from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { AccountService } from '../../core/auth/account.service';
import { FormatService } from '../../core/format/format.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { describeSets } from '../../core/plans/plan-exercise';
import {
  SHARE_ROUTE,
  type SharedPlanPreview,
  type SharedPlanPreviewExercise,
} from '../../core/plans/shared-plan';
import { SharedPlanService } from '../../core/plans/shared-plan.service';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { Logo } from '../../shared/logo/logo';
import { Button } from '../../shared/ui/button/button';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';
import { ToastService } from '../../shared/ui/toast/toast.service';

type ViewState =
  'loading' | 'signedOut' | 'offline' | 'unavailable' | 'failed' | 'preview' | 'accepting';

/**
 * Bildschirm `GeteilterPlan` (#62, docs/04 §5.13) unter `/share/:token`, ohne Rahmen. Nur online. Ohne Anmeldung
 * „Anmelden, um den Plan zu übernehmen“ mit Rückkehr auf denselben Link; angemeldet die Vorschau mit Name,
 * Beschreibung, Hinweis, Übungen und Sätzen, unten fest „Plan übernehmen“. Wer geteilt hat, steht nirgends. Ungültige,
 * abgelaufene und widerrufene Links zeigen dieselbe neutrale Meldung.
 */
@Component({
  selector: 'gp-shared-plan-page',
  imports: [Button, Logo, OnlineOnly, RouterLink, TranslatePipe],
  template: `
    <main class="page">
      <gp-logo class="logo" />
      <article class="card" aria-labelledby="shared-title" [attr.aria-busy]="state() === 'loading'">
        <p class="eyebrow">{{ 'plans.shared.eyebrow' | translate }}</p>
        @switch (state()) {
          @case ('loading') {
            <h1 id="shared-title" class="title">{{ 'plans.shared.loading' | translate }}</h1>
          }
          @case ('signedOut') {
            <h1 id="shared-title" class="title">{{ 'plans.shared.signedOutTitle' | translate }}</h1>
            <p class="text">{{ 'plans.shared.signedOutText' | translate }}</p>
            <button gpButton type="button" data-testid="shared-login" (click)="login()">
              {{ 'plans.shared.login' | translate }}
            </button>
          }
          @case ('offline') {
            <h1 id="shared-title" class="title">{{ 'plans.shared.offlineTitle' | translate }}</h1>
            <p class="text">{{ 'plans.shared.offlineText' | translate }}</p>
            <button gpButton="secondary" type="button" (click)="load()">
              {{ 'plans.shared.retry' | translate }}
            </button>
          }
          @case ('unavailable') {
            <h1 id="shared-title" class="title" data-testid="shared-unavailable">
              {{ 'plans.shared.unavailableTitle' | translate }}
            </h1>
            <p class="text">{{ 'plans.shared.unavailableText' | translate }}</p>
            <a gpButton="secondary" routerLink="/plans">{{ 'plans.shared.toPlans' | translate }}</a>
          }
          @case ('failed') {
            <h1 id="shared-title" class="title">{{ 'plans.shared.failedTitle' | translate }}</h1>
            <p class="text">{{ 'error.internal' | translate }}</p>
            <button gpButton="secondary" type="button" (click)="load()">
              {{ 'plans.shared.retry' | translate }}
            </button>
          }
          @default {
            @if (preview(); as plan) {
              <h1 id="shared-title" class="title" data-testid="shared-name">{{ plan.name }}</h1>
              <p class="meta">{{ meta() }}</p>
              @if (plan.tags.length > 0) {
                <ul class="tags" role="list" [attr.aria-label]="'plans.shared.tags' | translate">
                  @for (tag of plan.tags; track tag) {
                    <li class="tag">{{ 'plan.tag.' + tag | translate }}</li>
                  }
                </ul>
              }
              @if (plan.description) {
                <p class="text description">{{ plan.description }}</p>
              }
              @if (plan.note) {
                <blockquote class="note" data-testid="shared-note">
                  <span class="note-label">{{ 'plans.shared.note' | translate }}</span>
                  {{ plan.note }}
                </blockquote>
              }
              <h2 class="subtitle">{{ 'plans.shared.exercises' | translate }}</h2>
              <ol class="exercises" role="list">
                @for (exercise of plan.exercises; track $index) {
                  <li class="exercise" data-testid="shared-exercise">
                    <span class="name">
                      {{ name(exercise) }}
                      @if (exercise.own) {
                        <span class="badge">{{ 'plans.shared.ownExercise' | translate }}</span>
                      }
                    </span>
                    <span class="summary">
                      @if (exercise.groupType) {
                        {{ 'plans.group.type.' + exercise.groupType | translate }} ·
                      }
                      {{ summary(exercise) }}
                    </span>
                  </li>
                }
              </ol>
              <p class="hint">{{ 'plans.shared.copyHint' | translate }}</p>
              <div class="bar">
                <button
                  gpButton
                  type="button"
                  gpOnlineOnly
                  data-testid="shared-accept"
                  [disabled]="state() === 'accepting'"
                  (click)="accept()"
                >
                  {{ 'plans.shared.accept' | translate }}
                </button>
              </div>
            }
          }
        }
      </article>
    </main>
  `,
  styles: `
    @use 'breakpoints' as bp;

    .page {
      display: grid;
      align-content: start;
      gap: var(--gp-space-4);
      max-width: 40rem;
      min-height: 100dvh;
      margin: 0 auto;
      padding: var(--gp-page-margin);
      padding-top: calc(var(--gp-page-margin) + env(safe-area-inset-top));
      padding-bottom: calc(var(--gp-touch-min) + var(--gp-space-8) + env(safe-area-inset-bottom));
    }

    .logo {
      --gp-logo-size: 40px;

      color: var(--gp-color-action);
    }

    .card {
      display: grid;
      gap: var(--gp-space-3);
    }

    @include bp.from(bp.$medium) {
      .page {
        align-content: center;
        padding-bottom: var(--gp-page-margin);
      }

      .card {
        padding: var(--gp-space-6);
        border: 1px solid var(--gp-color-outline);
        border-radius: var(--gp-radius-l);
        background: var(--gp-color-surface);
      }
    }

    .eyebrow,
    .meta,
    .hint,
    .summary {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .eyebrow {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .title {
      font: var(--gp-text-title-l);
      overflow-wrap: anywhere;
    }

    .subtitle {
      font: var(--gp-text-title-m);
    }

    .text {
      font: var(--gp-text-body);
    }

    .description {
      white-space: pre-line;
      overflow-wrap: anywhere;
    }

    .tags {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .tag,
    .badge {
      padding: var(--gp-space-1) var(--gp-space-2);
      border-radius: var(--gp-radius-s);
      background: var(--gp-color-surface-alt);
      font: var(--gp-text-label);
    }

    .note {
      display: grid;
      gap: var(--gp-space-1);
      margin: 0;
      padding: var(--gp-space-3);
      border-inline-start: 3px solid var(--gp-color-action);
      border-radius: var(--gp-radius-s);
      background: var(--gp-color-surface-alt);
      overflow-wrap: anywhere;
    }

    .note-label {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-label);
    }

    .exercises {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .exercise {
      display: grid;
      gap: var(--gp-space-1);
      padding: var(--gp-space-2) var(--gp-space-3);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
    }

    .name {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--gp-space-2);
      font: var(--gp-text-body);
      overflow-wrap: anywhere;
    }

    .bar {
      position: fixed;
      inset-inline: 0;
      bottom: 0;
      display: grid;
      padding: var(--gp-space-3) var(--gp-page-margin)
        calc(var(--gp-space-3) + env(safe-area-inset-bottom));
      background: var(--gp-color-surface);
      border-top: 1px solid var(--gp-color-outline);
    }

    @include bp.from(bp.$medium) {
      .bar {
        position: static;
        padding: 0;
        background: none;
        border-top: 0;
      }
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SharedPlanPage implements OnInit {
  readonly token = input.required<string>();

  private readonly shares = inject(SharedPlanService);
  private readonly account = inject(AccountService);
  private readonly connectivity = inject(ConnectivityService);
  private readonly translate = inject(TranslateService);
  private readonly format = inject(FormatService);
  private readonly toasts = inject(ToastService);
  private readonly router = inject(Router);
  private readonly language = inject(PreferencesService).language;

  protected readonly state = signal<ViewState>('loading');
  protected readonly preview = signal<SharedPlanPreview | null>(null);

  protected readonly meta = computed(() => {
    const plan = this.preview();
    if (!plan) return '';
    const count = plan.exercises.length;
    const parts = [
      count === 1
        ? this.text('plans.list.exercisesOne')
        : this.text('plans.list.exercises', { count }),
    ];
    if (plan.estimatedDurationSeconds)
      parts.push(
        this.text('plans.list.duration', {
          minutes: Math.max(1, Math.round(plan.estimatedDurationSeconds / 60)),
        }),
      );
    return parts.join(' · ');
  });

  ngOnInit(): void {
    void this.load();
  }

  protected async load(): Promise<void> {
    this.state.set('loading');
    let signedIn: boolean;
    try {
      signedIn = (await this.account.ensureLoaded()) !== null;
    } catch {
      this.state.set('offline');
      return;
    }
    if (!signedIn) {
      this.state.set('signedOut');
      return;
    }
    if (this.connectivity.offline()) {
      this.state.set('offline');
      return;
    }
    try {
      this.preview.set(await this.shares.preview(this.token()));
      this.state.set('preview');
    } catch (error) {
      this.state.set(this.failure(error));
    }
  }

  protected login(): void {
    this.account.login(`${SHARE_ROUTE}/${this.token()}`);
  }

  protected async accept(): Promise<void> {
    if (this.state() !== 'preview') return;
    this.state.set('accepting');
    try {
      const id = await this.shares.accept(this.token());
      this.toasts.show(this.text('plans.shared.accepted'));
      await this.router.navigate(['/plans', id]);
    } catch (error) {
      const failure = this.failure(error);
      if (failure === 'unavailable') {
        this.state.set('unavailable');
        return;
      }
      this.state.set('preview');
      this.toasts.show(
        this.text(failure === 'offline' ? 'plans.shared.offlineText' : 'plans.shared.acceptFailed'),
      );
    }
  }

  protected name(exercise: SharedPlanPreviewExercise): string {
    const name =
      this.language() === 'de'
        ? exercise.nameDe || exercise.nameEn
        : exercise.nameEn || exercise.nameDe;
    return name ?? this.text('plans.edit.unknownExercise');
  }

  protected summary(exercise: SharedPlanPreviewExercise): string {
    return describeSets(
      exercise.sets,
      (key, params) => this.text(key, params),
      (seconds) => this.format.duration(seconds),
    );
  }

  private failure(error: unknown): ViewState {
    if (error instanceof HttpErrorResponse) {
      if (error.status === 404) return 'unavailable';
      if (error.status === 401) return 'signedOut';
      if (error.status === 0) return 'offline';
    }
    return 'failed';
  }

  private text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
