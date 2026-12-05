import { HttpErrorResponse } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  computed,
  inject,
  signal,
} from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { LocaleService } from '../../core/i18n/locale.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { RivalReactionService } from '../../core/rivals/rival-reaction.service';
import { type RivalReactionOptions } from '../../core/rivals/rival-reactions';
import { RivalService } from '../../core/rivals/rival.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

/** Daten des Blatts: die Mitteilung, auf die reagiert wird. */
export interface RivalReactionSheetData {
  readonly eventId: string;
}

type LoadState = 'loading' | 'ready' | 'offline' | 'gone' | 'failed';

/**
 * Reaktionsblatt `Reaktion` (#119, docs/04 §5.24, Benutzerhandbuch 11.14): oben die Mitteilung, darunter „DEINE
 * REAKTION · SO KOMMT SIE BEI SAM AN“ und die Reaktionen des Anlasses als große Schaltflächen mit genau dem Text, der
 * ankommt. Ein Tippen sendet sofort (lokal über die Warteschlange) und schließt das Blatt; der Toast bietet
 * „Rückgängig“, offline „Wird gesendet, sobald du online bist“. Die gewählte ist markiert, „Zurücknehmen“ löscht sie.
 */
@Component({
  selector: 'gp-rival-reaction-sheet',
  imports: [Button, Icon, TranslatePipe],
  template: `
    <h2 class="sr-title">{{ 'rivals.reaction.title' | translate }}</h2>
    @switch (state()) {
      @case ('loading') {
        <p class="hint" role="status">{{ 'rivals.reaction.loading' | translate }}</p>
      }
      @case ('ready') {
        @if (options(); as o) {
          <p class="event" data-testid="rival-reaction-event">
            <gp-icon [name]="o.kind === 'record' ? 'trophy' : 'play'" class="kind" />
            <span>
              <strong>{{ o.recipient }}</strong> {{ o.event }} ·
              <time [attr.datetime]="o.occurredAt">{{ when(o.occurredAt) }}</time>
            </span>
          </p>
          <p class="heading" id="rival-reaction-heading">
            {{ 'rivals.reaction.heading' | translate: { name: o.recipient } }}
          </p>
          @if (!rivals.active()) {
            <p class="hint" role="note">{{ 'rivals.reaction.paused' | translate }}</p>
          }
          <ul class="options" role="list" aria-labelledby="rival-reaction-heading">
            @for (option of o.options; track option.templateId) {
              <li>
                <button
                  type="button"
                  class="option"
                  [class.chosen]="option.templateId === chosen()"
                  [attr.aria-pressed]="option.templateId === chosen()"
                  [disabled]="!rivals.active() || busy()"
                  data-testid="rival-reaction-option"
                  (click)="choose(option.templateId)"
                >
                  @if (option.emoji) {
                    <span class="emoji" aria-hidden="true">{{ option.emoji }}</span>
                  }
                  <span class="text">{{ option.text }}</span>
                  @if (option.templateId === chosen()) {
                    <span class="badge">{{ 'rivals.reaction.chosen' | translate }}</span>
                  }
                </button>
              </li>
            }
          </ul>
          @if (chosen()) {
            <button
              gpButton="text"
              type="button"
              class="withdraw"
              [disabled]="busy()"
              data-testid="rival-reaction-withdraw"
              (click)="withdraw()"
            >
              {{ 'rivals.reaction.withdraw' | translate }}
            </button>
          }
        }
      }
      @default {
        <p class="hint" role="alert" data-testid="rival-reaction-unavailable">
          {{ 'rivals.reaction.' + state() | translate }}
        </p>
      }
    }
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
    }
    .sr-title {
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip-path: inset(50%);
      white-space: nowrap;
    }
    .hint {
      margin: 0;
      color: var(--gp-color-text-secondary);
    }
    .event {
      display: flex;
      gap: var(--gp-space-2);
      align-items: flex-start;
      margin: 0;
      padding: var(--gp-space-3);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface);
      border: 1px solid var(--gp-color-outline);
    }
    .kind {
      color: var(--gp-color-action);
      flex: none;
    }
    .heading {
      margin: var(--gp-space-2) 0 0;
      font: var(--gp-text-label);
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--gp-color-text-secondary);
    }
    .options {
      list-style: none;
      margin: 0;
      padding: 0;
      display: grid;
      gap: var(--gp-space-2);
    }
    .option {
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
      width: 100%;
      min-height: 56px;
      padding: var(--gp-space-2) var(--gp-space-4);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface);
      color: var(--gp-color-text);
      font: var(--gp-text-body);
      text-align: start;
      cursor: pointer;
    }
    .option:disabled {
      cursor: default;
      opacity: 0.6;
    }
    .option.chosen {
      border-color: var(--gp-color-action);
    }
    .emoji {
      font-size: 1.4em;
      line-height: 1;
    }
    .text {
      flex: 1;
    }
    .badge {
      font: var(--gp-text-label);
      color: var(--gp-color-action);
    }
    .withdraw {
      justify-self: center;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RivalReactionSheet implements OnInit {
  private readonly data = inject<RivalReactionSheetData>(SHEET_DATA);
  private readonly dialog = inject(SheetRef);
  private readonly reactions = inject(RivalReactionService);
  private readonly locale = inject(LocaleService);
  private readonly format = inject(FormatService);
  private readonly connectivity = inject(ConnectivityService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);
  protected readonly rivals = inject(RivalService);

  protected readonly state = signal<LoadState>('loading');
  protected readonly options = signal<RivalReactionOptions | null>(null);
  protected readonly busy = signal(false);
  /** Eigene Reaktion: zuerst der lokale Stand (auch offline gewählt), sonst die Angabe des Servers. */
  protected readonly chosen = computed(() => {
    const local = this.reactions.chosen();
    if (local.has(this.data.eventId)) return local.get(this.data.eventId) ?? null;
    return this.options()?.chosen ?? null;
  });

  async ngOnInit(): Promise<void> {
    try {
      this.options.set(await this.reactions.options(this.data.eventId, this.locale.language()));
      this.state.set('ready');
    } catch (error) {
      if (error instanceof HttpErrorResponse && error.status === 404) this.state.set('gone');
      else this.state.set(this.connectivity.online() ? 'failed' : 'offline');
    }
  }

  protected when(at: string): string {
    return this.format.relative(at);
  }

  protected async choose(templateId: string): Promise<void> {
    if (this.busy()) return;
    this.busy.set(true);
    const eventId = this.data.eventId;
    try {
      const previous = await this.reactions.react(eventId, templateId);
      this.dialog.close();
      if (previous === templateId) return;
      if (this.connectivity.online()) {
        this.toasts.show(this.translate.instant('rivals.reaction.sent'), {
          actionLabel: this.translate.instant('rivals.reaction.undo'),
          action: () => void this.reactions.restore(eventId, previous),
        });
      } else {
        this.toasts.show(this.translate.instant('rivals.reaction.queued'));
      }
    } finally {
      this.busy.set(false);
    }
  }

  protected async withdraw(): Promise<void> {
    this.busy.set(true);
    try {
      await this.reactions.withdraw(this.data.eventId);
      this.dialog.close();
      this.toasts.show(this.translate.instant('rivals.reaction.withdrawn'));
    } finally {
      this.busy.set(false);
    }
  }
}
