import { ChangeDetectionStrategy, Component } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

/** Zeilen der Befehlsübersicht in der Reihenfolge des Handbuchs (docs/03 A5.1b). */
export const VOICE_COMMANDS = [
  'complete',
  'values',
  'value',
  'last',
  'rest',
  'navigate',
  'skip',
  'replace',
  'add',
  'undo',
  'ask',
  'timer',
  'side',
  'cardio',
  'setting',
  'end',
] as const;

/**
 * Befehlsübersicht im Training (FA-VOICE-09, #73): über das Fragezeichen neben der Mikrofonfläche, mit einem Tippen.
 * Was man sagt und was passiert; ausgewertet werden die Befehle ab #74.
 */
@Component({
  selector: 'gp-voice-commands-sheet',
  imports: [TranslatePipe],
  template: `
    <h2 class="title">{{ 'workout.voice.commands.title' | translate }}</h2>
    <p class="lead">{{ 'workout.voice.commands.lead' | translate }}</p>
    <dl class="commands">
      @for (command of commands; track command) {
        <div class="command">
          <dt>{{ 'workout.voice.commands.' + command + '.say' | translate }}</dt>
          <dd>{{ 'workout.voice.commands.' + command + '.does' | translate }}</dd>
        </div>
      }
    </dl>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .lead {
      margin: 0;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .commands {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
    }

    .command {
      display: grid;
      gap: var(--gp-space-1);
      padding-block-end: var(--gp-space-2);
      border-block-end: 1px solid var(--gp-color-outline);
    }

    dt {
      color: var(--gp-color-text-strong);
      font: var(--gp-text-body);
    }

    dd {
      margin: 0;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class VoiceCommandsSheet {
  protected readonly commands = VOICE_COMMANDS;
}
