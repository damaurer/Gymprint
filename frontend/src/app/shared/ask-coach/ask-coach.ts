import { BreakpointObserver } from '@angular/cdk/layout';
import { ChangeDetectionStrategy, Component, computed, inject, input, output } from '@angular/core';
import { Router } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { CoachService } from '../../core/coach/coach.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { SettingsService } from '../../core/settings/settings.service';
import { ShellStateService } from '../../layout/shell-state.service';
import { Icon } from '../icon/icon';
import { BackStackService } from '../../core/navigation/back-stack.service';
import { Button } from '../ui/button/button';

/** Ab hier zeigt der Rahmen das Seitenpanel des Trainers (wie `XLARGE` im Rahmen). */
const PANEL = '(min-width: 1200px)';

let nextId = 0;

/**
 * „Trainer fragen“ bei leerer Suche (#102, FA-EXER-14): schickt dem KI-Trainer die gesuchte Übung und öffnet den
 * Chat, auf dem Desktop im Seitenpanel. Ohne Verbindung oder mit ausgeschaltetem Trainer gesperrt, der Grund steht
 * darunter (docs/04 §6).
 */
@Component({
  selector: 'gp-ask-coach',
  imports: [Button, Icon, TranslatePipe],
  template: `
    <button
      gpButton="secondary"
      type="button"
      class="big"
      data-testid="ask-coach"
      [disabled]="locked() !== null"
      [attr.aria-describedby]="locked() ? hintId : null"
      (click)="ask()"
    >
      <gp-icon name="ai" />
      {{ 'coach.ask.action' | translate }}
    </button>
    @if (locked(); as reason) {
      <p class="hint" [id]="hintId">{{ 'coach.ask.' + reason | translate }}</p>
    }
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-1);
    }

    .hint {
      margin: 0;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AskCoach {
  /** Gesuchter Name der Übung. */
  readonly query = input.required<string>();
  /** Nach dem Senden, z. B. um ein Sheet zu schließen. */
  readonly asked = output<void>();

  private readonly coach = inject(CoachService);
  private readonly online = inject(ConnectivityService).online;
  private readonly aiEnabled = inject(SettingsService).aiEnabled;
  private readonly shell = inject(ShellStateService);
  private readonly breakpoints = inject(BreakpointObserver);
  private readonly router = inject(Router);
  private readonly backStack = inject(BackStackService);
  private readonly translate = inject(TranslateService);

  protected readonly hintId = `gp-ask-coach-${++nextId}`;
  protected readonly locked = computed<'offline' | 'disabled' | null>(() =>
    !this.aiEnabled() ? 'disabled' : !this.online() ? 'offline' : null,
  );

  protected async ask(): Promise<void> {
    const query = this.query().trim();
    if (!query || this.locked()) return;
    const prompt = this.translate.instant('coach.ask.prompt', { query });
    // Zuerst ein offenes Sheet schließen lassen, dann zum Chat
    this.asked.emit();
    if (this.breakpoints.isMatched(PANEL)) this.shell.aiPanelOpen.set(true);
    else {
      await this.backStack.beforeNavigation();
      await this.router.navigateByUrl('/coach');
    }
    await this.coach.send(prompt);
  }
}
