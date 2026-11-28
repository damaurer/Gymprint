import { ChangeDetectionStrategy, Component, computed, effect, inject, input } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';

import { ProgramService } from '../../core/program/program.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';
import { ProposalRequestFlow } from './proposal-flow';

/**
 * „Programm erstellen lassen“ (#107) im Leerzustand des Programms und auf dem Dashboard (Programmkarte, #76): fragt
 * nach dem Gym (Bottom Sheet), startet die Erstellung im Hintergrund und zeigt danach „Wird erstellt …“, den fertigen
 * Vorschlag oder den Fehlschlag mit „Erneut versuchen“. Zustand aus dem Spiegel (`ProgramService.proposal`), Texte im
 * globalen Bereich `programProposal`, weil Programm und Dashboard die Karte zeigen.
 */
@Component({
  selector: 'gp-program-proposal',
  imports: [Button, Card, Icon, OnlineOnly, RouterLink, TranslatePipe],
  template: `
    <gp-card class="proposal" [class.compact]="compact()" data-testid="program-proposal">
      @switch (state()) {
        @case ('generating') {
          <div
            class="status"
            role="status"
            aria-live="polite"
            data-testid="program-proposal-generating"
          >
            <span class="pulse gp-glow-ai" aria-hidden="true"></span>
            <div class="text">
              <h3 class="label">{{ 'programProposal.generating.title' | translate }}</h3>
              <p class="meta">{{ 'programProposal.generating.text' | translate }}</p>
            </div>
          </div>
        }
        @case ('open') {
          <div class="text" role="status" data-testid="program-proposal-open">
            <h3 class="label">{{ 'programProposal.open.title' | translate }}</h3>
            @if (proposal()?.name; as name) {
              <p class="name">{{ name }}</p>
            }
            @if (!compact()) {
              @if (proposal()?.explanation; as explanation) {
                <p class="meta explanation">{{ explanation }}</p>
              }
              <ul class="days" role="list" data-testid="program-proposal-days">
                @for (day of proposal()?.days ?? []; track $index) {
                  <li>
                    <span class="day">{{ day.label }}</span>
                    <span class="meta gp-num">{{
                      'programProposal.open.exercises' | translate: { count: day.exerciseCount }
                    }}</span>
                  </li>
                }
              </ul>
              @if (!proposal()?.gymChecked) {
                <p class="meta">{{ 'programProposal.open.notChecked' | translate }}</p>
              }
              <p class="meta">{{ 'programProposal.open.review' | translate }}</p>
            } @else {
              <a gpButton="secondary" routerLink="/program" data-testid="program-proposal-show">{{
                'programProposal.open.show' | translate
              }}</a>
            }
          </div>
        }
        @case ('failed') {
          <div class="text" data-testid="program-proposal-failed">
            <h3 class="label">{{ 'programProposal.failed.title' | translate }}</h3>
            <p class="meta">{{ 'programProposal.failed.text' | translate }}</p>
            <button
              gpButton
              type="button"
              gpOnlineOnly
              data-testid="program-proposal-retry"
              (click)="create('manual')"
            >
              {{ 'programProposal.failed.retry' | translate }}
            </button>
          </div>
        }
        @default {
          <div class="text">
            @if (compact()) {
              <h3 class="label">{{ 'programProposal.start.title' | translate }}</h3>
              <p class="meta">{{ 'programProposal.start.text' | translate }}</p>
            }
            <button
              gpButton
              type="button"
              gpOnlineOnly
              data-testid="program-create"
              (click)="create('initial')"
            >
              <gp-icon name="sparkle" />
              {{ 'programProposal.start.action' | translate }}
            </button>
          </div>
        }
      }
    </gp-card>
  `,
  styles: `
    .proposal {
      display: block;
    }
    .text {
      display: grid;
      gap: var(--gp-space-2);
      justify-items: start;
    }
    .status {
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
    }
    .label {
      margin: 0;
      font: var(--gp-text-title-m);
      color: var(--gp-color-text-strong);
    }
    .name {
      margin: 0;
      font: var(--gp-text-body-l);
      color: var(--gp-color-text-strong);
    }
    .meta {
      margin: 0;
      font: var(--gp-text-body-s);
      color: var(--gp-color-text-secondary);
    }
    .days {
      display: grid;
      gap: var(--gp-space-1);
      width: 100%;
      margin: 0;
      padding: 0;
      list-style: none;
    }
    .days li {
      display: flex;
      justify-content: space-between;
      gap: var(--gp-space-3);
    }
    .day {
      font: var(--gp-text-body-m);
    }
    .pulse {
      flex: none;
      width: 12px;
      height: 12px;
      border-radius: 50%;
      background: var(--gp-color-ai);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ProgramProposalPanel {
  private readonly programs = inject(ProgramService);
  private readonly flow = inject(ProposalRequestFlow);

  /** Dashboard: nur Status und Verweis auf das Programm. */
  readonly compact = input(false);

  protected readonly proposal = this.programs.proposal;
  protected readonly state = computed(() => this.proposal()?.status ?? 'none');

  constructor() {
    // Auch wenn „Wird erstellt …“ erst nach dem Laden oder Abgleich erscheint (z. B. aus dem Chat angefordert),
    // fragt das Gerät nach, bis der Vorschlag fertig ist; watchProposal läuft höchstens einmal gleichzeitig.
    effect(() => {
      if (this.state() === 'generating') this.programs.watchProposal();
    });
  }

  create(source: 'initial' | 'manual'): Promise<boolean> {
    return this.flow.start(source);
  }
}
