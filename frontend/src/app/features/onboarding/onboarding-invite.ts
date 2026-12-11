import { ChangeDetectionStrategy, Component, computed, inject, input } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';

import { profileComplete } from '../../core/onboarding/onboarding';
import { ProfileService } from '../../core/profile/profile.service';
import { ProgramService } from '../../core/program/program.service';
import { SettingsService } from '../../core/settings/settings.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';
import { ProposalRequestFlow } from '../program/proposal-flow';

/**
 * Ob die Einladung zum KI-Fragebogen gezeigt wird: KI-Trainer eingeschaltet, kein aktives Programm und kein Vorschlag
 * in Arbeit, offen oder fehlgeschlagen (die zeigt `gp-program-proposal`). Ob ein Plan fehlt, entscheidet die Seite.
 */
export function inviteToOnboarding(
  aiEnabled: boolean,
  activeProgram: unknown,
  proposal: unknown,
): boolean {
  return aiEnabled && activeProgram === null && proposal === null;
}

/**
 * Einladung zum KI-Fragebogen (Erstgespräch, #112), solange noch kein Plan da ist: auf dem Dashboard, in der Planliste
 * und im Leerzustand des Programms. Karte in KI-Violett mit Lichtring, drei Schritten und einer Aktion: mit
 * unvollständigem Fitnessprofil „Fragebogen starten“ (Chat) bzw. „Lieber als Formular“, sonst direkt „Programm
 * erstellen lassen“ (#107). Der eigene Weg (Plan selbst anlegen) kommt als Inhalt mit dem Attribut `gpInviteAlt`.
 * Texte im globalen Bereich `onboardingInvite`, weil mehrere Bereiche die Karte zeigen.
 */
@Component({
  selector: 'gp-onboarding-invite',
  imports: [Button, Card, Icon, OnlineOnly, RouterLink, TranslatePipe],
  template: `
    <gp-card class="invite" [highlight]="highlight()" data-testid="onboarding-invite">
      <span class="nebula" aria-hidden="true"></span>
      <p class="eyebrow">
        <span class="badge gp-glow-ai" aria-hidden="true"><gp-icon name="sparkle" /></span>
        {{ 'onboardingInvite.eyebrow' | translate }}
      </p>
      @if (level() === 2) {
        <h2 class="title">{{ 'onboardingInvite.title' | translate }}</h2>
      } @else {
        <h3 class="title">{{ 'onboardingInvite.title' | translate }}</h3>
      }
      <p class="text">{{ 'onboardingInvite.text' | translate }}</p>
      <ol class="steps">
        <li>
          <span class="step gp-num" aria-hidden="true">1</span>
          {{ 'onboardingInvite.steps.questions' | translate }}
        </li>
        <li>
          <span class="step gp-num" aria-hidden="true">2</span>
          {{ 'onboardingInvite.steps.proposal' | translate }}
        </li>
        <li>
          <span class="step gp-num" aria-hidden="true">3</span>
          {{ 'onboardingInvite.steps.decide' | translate }}
        </li>
      </ol>
      <div class="actions">
        @if (complete()) {
          <button
            gpButton
            type="button"
            gpOnlineOnly
            class="main"
            data-testid="onboarding-invite-create"
            (click)="create()"
          >
            <gp-icon name="sparkle" />
            {{ 'onboardingInvite.create' | translate }}
          </button>
        } @else {
          <a gpButton class="main" routerLink="/onboarding" data-testid="onboarding-invite-start">
            <gp-icon name="sparkle" />
            {{ 'onboardingInvite.start' | translate }}
          </a>
          <a class="form" routerLink="/onboarding/form" data-testid="onboarding-invite-form">{{
            'onboardingInvite.form' | translate
          }}</a>
        }
        <ng-content select="[gpInviteAlt]" />
      </div>
    </gp-card>
  `,
  styles: `
    :host {
      display: block;
    }

    .invite {
      display: grid;
      gap: var(--gp-space-3);
      overflow: hidden;
      background:
        linear-gradient(160deg, var(--gp-color-ai-tint), transparent 60%), var(--gp-color-surface);
    }

    /* Driftender Farbnebel in KI-Violett (Neon Flow); ruht bei „Bewegung reduzieren“ */
    .nebula {
      position: absolute;
      inset: -40% -30% auto auto;
      width: 70%;
      aspect-ratio: 1;
      border-radius: 50%;
      background: radial-gradient(closest-side, var(--gp-color-ai-tint), transparent);
      animation: drift 14s ease-in-out infinite alternate;
      pointer-events: none;
    }

    @keyframes drift {
      to {
        transform: translate(-18%, 22%);
      }
    }

    .eyebrow {
      display: inline-flex;
      align-items: center;
      gap: var(--gp-space-2);
      margin: 0;
      color: var(--gp-color-ai-text);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .badge {
      display: grid;
      place-items: center;
      width: 32px;
      height: 32px;
      border-radius: var(--gp-radius-full);
      background: var(--gp-color-ai-tint);
      color: var(--gp-color-ai-text);
      --gp-icon-size: 18px;
    }

    .title {
      margin: 0;
      font: var(--gp-text-title-l);
      color: var(--gp-color-text-strong);
    }

    .text {
      margin: 0;
      color: var(--gp-color-text-secondary);
    }

    .steps {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;

      li {
        display: flex;
        align-items: center;
        gap: var(--gp-space-3);
        color: var(--gp-color-text-strong);
      }
    }

    .step {
      flex: none;
      display: grid;
      place-items: center;
      width: 24px;
      height: 24px;
      border: 1px solid var(--gp-color-ai);
      border-radius: var(--gp-radius-full);
      color: var(--gp-color-ai-text);
      font: var(--gp-text-label);
    }

    .actions {
      display: grid;
      gap: var(--gp-space-3);
      margin-top: var(--gp-space-2);
    }

    .main {
      width: 100%;
      justify-content: center;
    }

    .form {
      justify-self: center;
      color: var(--gp-color-ai-text);
      font-weight: 600;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class OnboardingInvite {
  private readonly profiles = inject(ProfileService);
  private readonly flow = inject(ProposalRequestFlow);

  /** Lichtring, wenn die Einladung die eine Aktion der Seite ist. */
  readonly highlight = input(false);
  /** Überschriftenebene: 2 als erster Inhalt einer Seite, 3 als Karte im Dashboard. */
  readonly level = input<2 | 3>(3);

  /** Pflichtangaben schon da (z. B. Erstgespräch fertig, Vorschlag abgelehnt): dann direkt erstellen lassen. */
  protected readonly complete = computed(() => profileComplete(this.profiles.profile() ?? null));

  protected create(): Promise<boolean> {
    return this.flow.start('initial');
  }
}

/** Signale für die Seiten: Einladung zeigen? (ohne Plan prüft die Seite selbst). */
export function onboardingInviteVisible(): () => boolean {
  const settings = inject(SettingsService);
  const programs = inject(ProgramService);
  return computed(() =>
    inviteToOnboarding(settings.aiEnabled(), programs.active(), programs.proposal()),
  );
}
