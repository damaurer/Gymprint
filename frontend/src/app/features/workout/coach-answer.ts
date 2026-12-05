import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';

import { Icon } from '../../shared/icon/icon';
import { MarkdownView } from '../../shared/markdown/markdown-view';
import { Button } from '../../shared/ui/button/button';

/**
 * Antwort des Trainers auf eine Frage aus dem Training (#113, FA-VOICE-08): kurzer, nicht blockierender Hinweis am
 * oberen Rand; die Erfassung läuft weiter. Die ganze Antwort steht im Chat („Im Chat öffnen“). Steht in der Kopfzeile
 * über die ganze Breite.
 */
@Component({
  selector: 'gp-coach-answer',
  imports: [Button, Icon, MarkdownView, RouterLink, TranslatePipe],
  template: `
    <aside
      class="answer"
      data-testid="coach-answer"
      aria-live="polite"
      [attr.aria-label]="'workout.voice.coach.answerTitle' | translate"
    >
      <div class="head">
        <p class="title">
          @if (pending()) {
            {{ 'workout.voice.coach.waiting' | translate }}
          } @else {
            {{ 'workout.voice.coach.answerTitle' | translate }}
          }
        </p>
        <button
          gpButton="icon"
          type="button"
          data-testid="coach-answer-close"
          [attr.aria-label]="'workout.voice.coach.close' | translate"
          (click)="closed.emit()"
        >
          <gp-icon name="close" />
        </button>
      </div>
      @if (text(); as text) {
        <div class="text">
          <gp-markdown [source]="text" [headingLevel]="3" />
        </div>
        <a gpButton="text" routerLink="/coach" data-testid="coach-answer-open">
          {{ 'workout.voice.coach.open' | translate }}
        </a>
      }
    </aside>
  `,
  styles: `
    :host {
      grid-column: 1 / -1;
      display: block;
      min-width: 0;
    }

    .answer {
      display: grid;
      gap: var(--gp-space-1);
      padding: var(--gp-space-3) var(--gp-space-4);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface);
    }

    .head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: var(--gp-space-2);
    }

    .title {
      margin: 0;
      font: var(--gp-text-title-m);
    }

    .text {
      max-height: 9rem;
      overflow-y: auto;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class CoachAnswer {
  /** Antworttext, solange er entsteht leer. */
  readonly text = input<string | null>(null);
  readonly pending = input(false);
  readonly closed = output<void>();
}
