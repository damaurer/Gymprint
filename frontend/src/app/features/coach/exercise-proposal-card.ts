import { ChangeDetectionStrategy, Component, computed, inject, input, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslateLoader, TranslatePipe, TranslateService } from '@ngx-translate/core';

import {
  proposalName,
  proposalSummary,
  type ExerciseProposalRecord,
} from '../../core/coach/exercise-proposal';
import { ExerciseProposalService } from '../../core/coach/exercise-proposal.service';
import { FormatService } from '../../core/format/format.service';
import { AreaTranslationLoader } from '../../core/i18n/area-translations';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { SettingsService } from '../../core/settings/settings.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';

let nextId = 0;

/**
 * Karte „Vorschlag des Trainers“ unter der Antwort (#102, ADR 0075): Name, Muskelgruppen, kurze Beschreibung und
 * Zahl der Quellen. Ansehen geht auch offline; Übernehmen und Verwerfen nur online und mit eingeschaltetem Trainer
 * (gesperrt mit sichtbarem Grund, Klärung #23 Punkt 5 sinngemäß). Entschiedene und abgelaufene Vorschauen zeigen ihren Stand.
 */
@Component({
  selector: 'gp-exercise-proposal-card',
  imports: [Button, Icon, RouterLink, TranslatePipe],
  template: `
    @let p = proposal();
    <article class="card" [attr.aria-labelledby]="titleId" data-testid="exercise-proposal">
      <p class="label">
        <gp-icon name="sparkle" />
        {{ 'coach.proposal.label' | translate }}
      </p>
      <h3 class="name" [id]="titleId">{{ name() }}</h3>
      @if (muscles().length > 0) {
        <p class="muscles">{{ muscles().join(' · ') }}</p>
      }
      @if (summary(); as text) {
        <p class="summary">{{ text }}</p>
      }
      @if (p.sourceLinks.length > 0) {
        <details class="sources">
          <summary>
            {{
              (p.sourceLinks.length === 1 ? 'coach.proposal.sourcesOne' : 'coach.proposal.sources')
                | translate: { count: p.sourceLinks.length }
            }}
          </summary>
          <ul role="list">
            @for (link of p.sourceLinks; track link) {
              <li>
                <a [href]="link" target="_blank" rel="noopener noreferrer nofollow">{{
                  host(link)
                }}</a>
              </li>
            }
          </ul>
        </details>
      }
      @switch (p.status) {
        @case ('open') {
          @if (locked(); as reason) {
            <p class="hint" [id]="hintId">{{ reason | translate }}</p>
          } @else {
            <p class="expires">
              {{ 'coach.proposal.expiresAt' | translate: { when: expires() } }}
            </p>
          }
          <div class="buttons">
            <button
              gpButton
              type="button"
              [disabled]="busy() || locked() !== null"
              [attr.aria-describedby]="locked() ? hintId : null"
              (click)="accept()"
            >
              {{ 'coach.proposal.accept' | translate }}
            </button>
            <button
              gpButton="secondary"
              type="button"
              [disabled]="busy() || locked() !== null"
              [attr.aria-describedby]="locked() ? hintId : null"
              (click)="discard()"
            >
              {{ 'coach.proposal.discard' | translate }}
            </button>
          </div>
        }
        @case ('accepted') {
          <p class="state accepted" data-testid="exercise-proposal-state">
            <gp-icon name="check" />
            {{ 'coach.proposal.status.accepted' | translate }}
            @if (p.exerciseId) {
              ·
              <a [routerLink]="['/exercises', p.exerciseId]">{{
                'coach.proposal.open' | translate
              }}</a>
            }
          </p>
        }
        @default {
          <p class="state" data-testid="exercise-proposal-state">
            {{ 'coach.proposal.status.' + p.status | translate }}
          </p>
        }
      }
    </article>
  `,
  styles: `
    :host {
      display: block;
    }

    .card {
      display: grid;
      gap: var(--gp-space-2);
      padding: var(--gp-space-4);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface);
    }

    .label {
      display: flex;
      align-items: center;
      gap: var(--gp-space-1);
      margin: 0;
      color: var(--gp-color-action-text);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      --gp-icon-size: 16px;
    }

    .name {
      margin: 0;
      font: var(--gp-text-title-m);
    }

    .muscles,
    .expires,
    .hint,
    .state {
      margin: 0;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .summary {
      margin: 0;
    }

    .sources ul {
      display: grid;
      gap: var(--gp-space-1);
      margin: var(--gp-space-2) 0 0;
      padding: 0;
      list-style: none;
      overflow-wrap: anywhere;
    }

    .sources summary {
      cursor: pointer;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .buttons {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }

    .state {
      display: flex;
      align-items: center;
      gap: var(--gp-space-1);
      --gp-icon-size: 16px;
    }

    .state.accepted {
      color: var(--gp-color-action-text);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ExerciseProposalCard {
  readonly proposal = input.required<ExerciseProposalRecord>();

  private readonly proposals = inject(ExerciseProposalService);
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);
  protected readonly online = inject(ConnectivityService).online;
  protected readonly aiEnabled = inject(SettingsService).aiEnabled;

  private readonly id = ++nextId;
  protected readonly titleId = `gp-exercise-proposal-${this.id}`;
  protected readonly hintId = `gp-exercise-proposal-hint-${this.id}`;

  protected readonly name = computed(() =>
    proposalName(this.proposal().exercise, this.format.language()),
  );
  protected readonly summary = computed(() =>
    proposalSummary(this.proposal().exercise, this.format.language()),
  );
  /** Bereich `exercises` nachgeladen: erst dann stehen die Namen der Muskelgruppen bereit. */
  private readonly areaLoaded = signal(false);
  protected readonly muscles = computed(() => {
    this.areaLoaded();
    this.format.language();
    return (this.proposal().exercise.muscleGroups ?? []).map((group) =>
      this.translate.instant(`exercises.value.muscleGroup.${group}`),
    );
  });
  protected readonly expires = computed(() => this.format.date(this.proposal().expiresAt, 'short'));
  /** Grund für gesperrte Schaltflächen (nicht über gpOnlineOnly, das „disabled“ selbst setzt). */
  protected readonly locked = computed(() =>
    !this.aiEnabled()
      ? 'coach.proposal.lockedDisabled'
      : !this.online()
        ? 'coach.proposal.lockedOffline'
        : null,
  );
  protected readonly busy = computed(() => this.proposals.busy().has(this.proposal().id));

  constructor() {
    // Namen der Muskelgruppen aus dem Bereich `exercises`, auch im Seitenpanel neben anderen Bildschirmen
    const loader = inject(TranslateLoader);
    if (loader instanceof AreaTranslationLoader)
      void loader.register('exercises', this.translate).then(() => this.areaLoaded.set(true));
  }

  protected accept(): void {
    void this.proposals.accept(this.proposal().id);
  }

  protected discard(): void {
    void this.proposals.discard(this.proposal().id);
  }

  protected host(link: string): string {
    try {
      return new URL(link).hostname.replace(/^www\./, '');
    } catch {
      return link;
    }
  }
}
