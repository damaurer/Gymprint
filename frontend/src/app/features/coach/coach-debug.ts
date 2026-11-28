import { DOCUMENT } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject, input, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import {
  CoachDebug,
  CoachDebugEntry,
  CoachDebugService,
  debugIterations,
} from '../../core/coach/coach-debug.service';
import { FormatService } from '../../core/format/format.service';
import { Button } from '../../shared/ui/button/button';
import { ToastService } from '../../shared/ui/toast/toast.service';

/**
 * Aufklappbarer Debug-Bereich unter einer Antwort (#103, nur Administratoren bei Freigabe): je Iteration die
 * anonymisierte Anfrage, die rohe Ausgabe, Werkzeugaufrufe und gekürzte Ergebnisse in Monospace, dazu Modus, Tokens,
 * Dauer und Abbruchgrund; „Kopieren“ legt die ganzen Debug-Daten als JSON in die Zwischenablage. Lädt erst beim
 * Aufklappen.
 */
@Component({
  selector: 'gp-coach-debug',
  imports: [Button, TranslatePipe],
  template: `
    <details class="debug" data-testid="coach-debug" (toggle)="onToggle($event)">
      <summary>{{ 'coach.debug.summary' | translate }}</summary>
      @if (state() === 'loading') {
        <p class="meta">{{ 'coach.debug.loading' | translate }}</p>
      } @else if (state() === 'missing') {
        <p class="meta">{{ 'coach.debug.missing' | translate }}</p>
      } @else if (debug(); as debug) {
        <div class="bar">
          <p class="meta">{{ overview() }}</p>
          <button gpButton="secondary" type="button" (click)="copy(debug)">
            {{ 'coach.debug.copy' | translate }}
          </button>
        </div>
        @for (iteration of iterations(); track iteration.index) {
          <section class="iteration">
            <h3 class="title">
              {{
                (iteration.index === 0 ? 'coach.debug.before' : 'coach.debug.iteration')
                  | translate: { n: iteration.index }
              }}
            </h3>
            @for (entry of iteration.entries; track $index) {
              <div class="entry" [class]="'entry kind-' + entry.kind">
                <p class="label">
                  {{ entryLabel(entry) }}
                  @if (entryMeta(entry); as meta) {
                    <span class="meta">· {{ meta }}</span>
                  }
                </p>
                <pre class="content" tabindex="0">{{ entry.content }}</pre>
              </div>
            }
          </section>
        }
      }
    </details>
  `,
  styles: `
    :host {
      display: block;
    }

    .debug {
      padding: var(--gp-space-2) var(--gp-space-3);
      border: 1px dashed var(--gp-color-outline);
      border-radius: var(--gp-radius-m);
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    summary {
      cursor: pointer;
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .bar {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: var(--gp-space-2);
      margin-block: var(--gp-space-2);
    }

    .meta {
      color: var(--gp-color-text-muted);
    }

    .iteration {
      display: grid;
      gap: var(--gp-space-2);
      margin-block-start: var(--gp-space-3);
    }

    .title {
      font: var(--gp-text-body);
      font-weight: 700;
      color: var(--gp-color-text);
    }

    .label {
      font-weight: 600;
    }

    .content {
      max-height: 320px;
      margin: 0;
      padding: var(--gp-space-2);
      overflow: auto;
      border-radius: var(--gp-radius-s);
      background: var(--gp-color-surface-alt);
      color: var(--gp-color-text);
      font: var(--gp-text-body-s);
      font-family: var(--gp-font-mono);
      white-space: pre-wrap;
      overflow-wrap: anywhere;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class CoachDebugView {
  /** Assistentennachricht, deren Lauf gezeigt wird. */
  readonly messageId = input.required<string>();

  private readonly service = inject(CoachDebugService);
  private readonly translate = inject(TranslateService);
  private readonly format = inject(FormatService);
  private readonly toasts = inject(ToastService);
  private readonly view = inject(DOCUMENT).defaultView;

  protected readonly state = signal<'idle' | 'loading' | 'missing' | 'ready'>('idle');
  protected readonly debug = signal<CoachDebug | null>(null);
  protected readonly iterations = computed(() => {
    const debug = this.debug();
    return debug ? debugIterations(debug) : [];
  });

  protected readonly overview = computed(() => {
    const debug = this.debug();
    if (!debug) return '';
    const parts = [
      this.translate.instant('coach.debug.prompt', { version: debug.promptVersion }) as string,
    ];
    if (debug.toolMode)
      parts.push(this.translate.instant('coach.debug.mode', { mode: debug.toolMode }) as string);
    if (debug.stop)
      parts.push(
        this.translate.instant('coach.debug.stop', { stop: debug.ending ?? debug.stop }) as string,
      );
    if (debug.promptTokens !== undefined && debug.completionTokens !== undefined)
      parts.push(
        this.translate.instant('coach.debug.tokens', {
          prompt: this.format.number(debug.promptTokens),
          completion: this.format.number(debug.completionTokens),
        }) as string,
      );
    return parts.join(' · ');
  });

  protected async onToggle(event: Event): Promise<void> {
    const open = (event.target as HTMLDetailsElement).open;
    if (!open || this.state() === 'loading' || this.state() === 'ready') return;
    this.state.set('loading');
    const debug = await this.service.load(this.messageId());
    this.debug.set(debug);
    this.state.set(debug ? 'ready' : 'missing');
  }

  protected entryLabel(entry: CoachDebugEntry): string {
    const key = `coach.debug.kind.${entry.kind}`;
    const text = this.translate.instant(key) as string;
    return text === key ? entry.label : text;
  }

  protected entryMeta(entry: CoachDebugEntry): string {
    const parts: string[] = [];
    if (entry.mode) parts.push(entry.mode);
    if (entry.promptTokens !== undefined && entry.completionTokens !== undefined)
      parts.push(
        this.translate.instant('coach.debug.tokens', {
          prompt: this.format.number(entry.promptTokens),
          completion: this.format.number(entry.completionTokens),
        }) as string,
      );
    if (entry.durationMs !== undefined) parts.push(`${this.format.number(entry.durationMs)} ms`);
    return parts.join(' · ');
  }

  protected async copy(debug: CoachDebug): Promise<void> {
    try {
      await this.view?.navigator.clipboard.writeText(JSON.stringify(debug, null, 2));
      this.toasts.show(this.translate.instant('coach.debug.copied') as string);
    } catch {
      this.toasts.show(this.translate.instant('coach.debug.copyFailed') as string);
    }
  }
}
